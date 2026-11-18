"""Research Gap Analysis Service for ResearchMind Manuscript Studio (Step 3).

Combines hybrid GraphRAG retrieval (BGE-M3 + BM25 -> RRF -> BGE Reranker -> Neo4j -> EvidenceBuilder),
ComparisonAgent extractions, GapAnalyzer capabilities, Step 2 verified claims/citations,
and Neo4j citation relationships to identify *potential* research gaps without fabrication.
"""

from __future__ import annotations

import json
import re
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

import requests

from backend.agents.comparison import ComparisonAgent
from backend.agents.gap_analyzer import GapAnalyzer
from backend.external.paper_identity import normalize_doi, normalize_title
from backend.manuscript.citation_manager import CitationManager

QWEN_URL = "http://127.0.0.1:8100/v1/chat/completions"
QWEN_MODEL = "qwen-research"
TIMEOUT_SECONDS = 120
MAX_OUTPUT_TOKENS = 3500

GAP_CATEGORIES = [
    "Methodological Gap",
    "Dataset Gap",
    "Evaluation Gap",
    "Performance Gap",
    "Generalization Gap",
    "Reproducibility Gap",
    "Application-Domain Gap",
    "Conflicting or Insufficient Findings",
]

ABSENCE_CLAIM_PATTERNS = [
    r"\bno (?:prior|previous|existing) (?:studies|work|papers|research)\b",
    r"\bnever been (?:studied|explored|investigated|attempted|evaluated)\b",
    r"\bcompletely unexplored\b",
    r"\bzero studies\b",
]


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def check_paper_metadata_completeness(paper: dict[str, Any]) -> list[str]:
    """Identify missing bibliographic metadata fields without fabricating values."""
    missing = []
    if not (paper.get("title") or "").strip():
        missing.append("title")
    if not normalize_doi(paper.get("doi")) and not (paper.get("arxiv_id") or "").strip():
        missing.append("doi_or_arxiv")
    if not paper.get("publication_year") or str(paper.get("publication_year")).strip().lower() in ("", "n.d.", "none"):
        missing.append("publication_year")
    authors = paper.get("authors")
    if not authors or (isinstance(authors, list) and len(authors) == 0):
        missing.append("authors")
    return missing


def normalize_gap_category(raw_category: str) -> str:
    """Map an arbitrary category string into the 8 canonical gap categories."""
    low = (raw_category or "").strip().lower()
    mapping = {
        "method": "Methodological Gap",
        "dataset": "Dataset Gap",
        "data": "Dataset Gap",
        "evaluat": "Evaluation Gap",
        "metric": "Evaluation Gap",
        "benchmark": "Evaluation Gap",
        "perform": "Performance Gap",
        "latency": "Performance Gap",
        "generaliz": "Generalization Gap",
        "domain shift": "Generalization Gap",
        "reproduc": "Reproducibility Gap",
        "open source": "Reproducibility Gap",
        "application": "Application-Domain Gap",
        "clinical": "Application-Domain Gap",
        "conflict": "Conflicting or Insufficient Findings",
        "insufficient": "Conflicting or Insufficient Findings",
        "inconsisten": "Conflicting or Insufficient Findings",
    }
    for cat in GAP_CATEGORIES:
        if low == cat.lower():
            return cat
    for key, canonical in mapping.items():
        if key in low:
            return canonical
    return "Methodological Gap"


def _has_absence_only_claim(text: str) -> bool:
    """Detect unsupported claims asserting total absence of prior work."""
    return any(re.search(pat, text or "", flags=re.IGNORECASE) for pat in ABSENCE_CLAIM_PATTERNS)


class ManuscriptLiteratureContext:
    """Aggregates grounded papers, evidence passages, extractions, and citation links for Step 3."""

    def __init__(
        self,
        retriever_factory: Callable[[], Any] | None = None,
        comparison_agent: ComparisonAgent | None = None,
        gap_analyzer: GapAnalyzer | None = None,
    ):
        self._retriever_factory = retriever_factory
        self.comparison_agent = comparison_agent or ComparisonAgent()
        self.gap_analyzer = gap_analyzer or GapAnalyzer()

    def _default_retriever(self) -> Any:
        from backend.retrieval.research_retriever import ResearchEvidenceRetriever
        return ResearchEvidenceRetriever()

    @staticmethod
    def build_analysis_query(manuscript: dict[str, Any]) -> str:
        """Formulate a multi-aspect query from manuscript profile fields."""
        parts = [
            str(manuscript.get("topic") or manuscript.get("title") or "").strip(),
            str(manuscript.get("domain") or "").strip(),
            str(manuscript.get("proposed_methodology") or "")[:160].strip(),
            str(manuscript.get("dataset_info") or "")[:100].strip(),
        ]
        kws = manuscript.get("keywords") or []
        if isinstance(kws, list) and kws:
            parts.append(" ".join(str(k) for k in kws[:5]))
        query = " ".join(p for p in parts if p)
        return query[:400] if query else "academic research methodology datasets limitations"

    @staticmethod
    def _fetch_neo4j_citations(doc_ids: list[str]) -> list[dict[str, Any]]:
        """Query Neo4j for existing CITES relationships among retrieved paper IDs."""
        clean_ids = [d for d in doc_ids if d and not str(d).startswith("ref_")]
        if not clean_ids:
            return []
        try:
            from backend.database.neo4j_db import Neo4jDatabase
            db = Neo4jDatabase()
            try:
                query = """
                MATCH (p:Paper)-[rel:CITES]->(r:Paper)
                WHERE p.id IN $doc_ids OR r.id IN $doc_ids
                RETURN
                    p.id AS source_id,
                    p.title AS source_title,
                    r.id AS target_id,
                    r.title AS target_title,
                    r.doi AS target_doi,
                    rel.reference_number AS reference_number
                LIMIT 30
                """
                with db.driver.session(database=db.database) as session:
                    res = session.run(query, doc_ids=clean_ids)
                    return [dict(record) for record in res]
            finally:
                if hasattr(db, "close"):
                    db.close()
        except Exception as exc:
            print(f"[ManuscriptLiteratureContext] Neo4j citation lookup skipped: {exc}", file=sys.stderr)
            return []

    def gather(
        self,
        manuscript: dict[str, Any],
        citation_manager: CitationManager | None = None,
        candidate_k: int = 24,
        final_k: int = 8,
    ) -> dict[str, Any]:
        """Collect grounded evidence, structured paper profiles, Step 2 verifications, and citations.

        Explicitly separates retrieval errors from empty corpora and preserves all identifiers.
        """
        query = self.build_analysis_query(manuscript)
        cit_mgr = citation_manager or CitationManager.load_from_manuscript(manuscript)

        retrieval_status = "success"
        retrieval_error = None
        retrieved_evidence: list[dict[str, Any]] = []

        # 1. Execute GraphRAG / Hybrid Retrieval (BGE-M3 + BM25 -> RRF -> BGE Reranker -> Neo4j -> EvidenceBuilder)
        retriever = None
        try:
            retriever = self._retriever_factory() if self._retriever_factory else self._default_retriever()
            package = retriever.retrieve(query=query, candidate_k=candidate_k, final_k=final_k)
            if isinstance(package, dict):
                retrieved_evidence = package.get("evidence", []) or []
            elif isinstance(package, list):
                retrieved_evidence = package
        except Exception as exc:
            retrieval_status = "failed"
            retrieval_error = str(exc)
            print(f"[ManuscriptLiteratureContext] Primary retrieval failed: {exc}", file=sys.stderr)
        finally:
            if retriever is not None and hasattr(retriever, "close"):
                try:
                    retriever.close()
                except Exception:
                    pass

        # If primary retrieval failed cleanly, DO NOT silently invent papers or claim adequate coverage
        if retrieval_status == "failed":
            return {
                "query": query,
                "retrieval_status": "failed",
                "retrieval_error": retrieval_error,
                "papers": [],
                "evidence_passages": [],
                "citation_relationships": [],
                "verified_claims": [],
                "metadata_warnings": ["Retrieval pipeline failed; literature context unavailable."],
                "evidence_coverage": "insufficient",
            }

        # 2. Load extractions & processed metadata via ComparisonAgent / GapAnalyzer
        doc_ids_from_chunks = []
        evidence_passages: list[dict[str, Any]] = []
        papers_by_key: dict[str, dict[str, Any]] = {}

        def _register_paper(raw_paper: dict[str, Any]) -> dict[str, Any]:
            title = (raw_paper.get("title") or raw_paper.get("paper", {}).get("title") or "").strip()
            doc_id = (raw_paper.get("document_id") or "").strip()
            doi = normalize_doi(raw_paper.get("doi") or raw_paper.get("paper", {}).get("doi"))
            key = doc_id or doi or normalize_title(title) or f"anon_{len(papers_by_key) + 1}"

            if key not in papers_by_key:
                year = raw_paper.get("publication_year") or raw_paper.get("year") or raw_paper.get("paper", {}).get("year")
                rec = {
                    "document_id": doc_id or None,
                    "title": title or "Untitled Paper",
                    "doi": doi,
                    "arxiv_id": raw_paper.get("arxiv_id"),
                    "publication_year": year,
                    "authors": raw_paper.get("authors") or [],
                    "journal": raw_paper.get("journal") or raw_paper.get("venue") or "",
                    "methods": [],
                    "datasets": [],
                    "metrics_and_results": [],
                    "limitations": [],
                    "chunk_ids": [],
                    "passages": [],
                }
                papers_by_key[key] = rec
            return papers_by_key[key]

        for idx, item in enumerate(retrieved_evidence, start=1):
            paper_meta = item.get("paper") if isinstance(item.get("paper"), dict) else {}
            chunk_id = item.get("chunk_id") or f"chunk_{idx}"
            doc_id = item.get("document_id") or (chunk_id.split("_chunk_")[0] if "_chunk_" in str(chunk_id) else None)
            title = paper_meta.get("title") or item.get("title") or "Untitled Paper"
            doi = normalize_doi(paper_meta.get("doi") or item.get("doi"))
            year = paper_meta.get("year") or item.get("publication_year")
            section = item.get("section") or "Body"
            text = (item.get("text") or "").strip()

            if doc_id:
                doc_ids_from_chunks.append(doc_id)

            p_rec = _register_paper({
                "document_id": doc_id,
                "title": title,
                "doi": doi,
                "publication_year": year,
                "authors": item.get("authors") or [],
                "journal": item.get("journal") or "",
            })
            if chunk_id and chunk_id not in p_rec["chunk_ids"]:
                p_rec["chunk_ids"].append(chunk_id)
            if text:
                p_rec["passages"].append({"chunk_id": chunk_id, "section": section, "text": text[:600]})

                # Include graph related chunks if any
                graph_rel = item.get("graph", {}).get("related_chunks", []) if isinstance(item.get("graph"), dict) else []
                evidence_passages.append({
                    "chunk_id": chunk_id,
                    "document_id": doc_id,
                    "title": title,
                    "doi": doi,
                    "section": section,
                    "excerpt": text[:600],
                    "related_chunks_count": len(graph_rel),
                })

        # 3. Enrich with registered citations from Manuscript Studio (Steps 1 & 2)
        for src in cit_mgr.get_all_sources():
            p_rec = _register_paper(src)
            src_doc_id = src.get("document_id")
            if src_doc_id and not str(src_doc_id).startswith("ref_"):
                doc_ids_from_chunks.append(src_doc_id)
            snippet = (src.get("snippet") or "").strip()
            if snippet and not p_rec["passages"]:
                chunk_id = f"{src_doc_id or 'cit'}_snippet"
                p_rec["chunk_ids"].append(chunk_id)
                p_rec["passages"].append({"chunk_id": chunk_id, "section": "Citation Excerpt", "text": snippet[:600]})
                evidence_passages.append({
                    "chunk_id": chunk_id,
                    "document_id": src_doc_id,
                    "title": p_rec["title"],
                    "doi": p_rec["doi"],
                    "section": "Registered Citation",
                    "excerpt": snippet[:600],
                })

        # 4. Attach structured extractions (methods, datasets, findings, explicit limitations)
        unique_doc_ids = sorted(set(d for d in doc_ids_from_chunks if d))
        extractions = self.gap_analyzer.load_local_extractions(unique_doc_ids) if unique_doc_ids else []
        ext_by_doc = {e.get("document_id"): e for e in extractions if e.get("document_id")}
        ext_by_title = {normalize_title(e.get("title")): e for e in extractions if e.get("title")}

        for p_rec in papers_by_key.values():
            ext_record = ext_by_doc.get(p_rec.get("document_id")) or ext_by_title.get(normalize_title(p_rec.get("title")))
            if ext_record and isinstance(ext_record.get("extraction"), dict):
                ed = ext_record["extraction"]
                for m in ed.get("methods", []):
                    if isinstance(m, dict) and m.get("name"):
                        details = f": {m['details']}" if m.get("details") else ""
                        p_rec["methods"].append(f"{m['name']}{details}")
                for d in ed.get("datasets", []):
                    if isinstance(d, dict) and d.get("name"):
                        p_rec["datasets"].append(str(d["name"]))
                for f in ed.get("findings", []):
                    if isinstance(f, dict):
                        claim = f.get("claim") or ""
                        vals = ", ".join(str(v) for v in (f.get("values") or []) if v)
                        if claim or vals:
                            p_rec["metrics_and_results"].append(f"{claim} ({vals})".strip(" ()"))
                for l in ed.get("explicit_limitations", []):
                    if isinstance(l, dict) and l.get("description"):
                        p_rec["limitations"].append(str(l["description"]))
                for fl in ed.get("observed_failure_cases", []):
                    if isinstance(fl, dict) and fl.get("description"):
                        p_rec["limitations"].append(str(fl["description"]))

            # Extract heuristic limitation sentences from passages if extraction lacks limitations
            if not p_rec["limitations"]:
                for psg in p_rec["passages"]:
                    sec_low = (psg.get("section") or "").lower()
                    txt = psg.get("text") or ""
                    if any(k in sec_low for k in ("limitation", "future", "discussion", "conclusion")) or re.search(
                        r"\b(limitation|drawback|future work|remains challenging|fails to|constrained by|small sample)\b",
                        txt,
                        re.IGNORECASE,
                    ):
                        p_rec["limitations"].append(txt[:280])

            # Compute metadata warnings cleanly without inventing missing metadata
            missing = check_paper_metadata_completeness(p_rec)
            p_rec["missing_metadata_fields"] = missing
            p_rec["metadata_complete"] = len(missing) == 0

        # 5. Neo4j citation graph edges
        citation_relationships = self._fetch_neo4j_citations(unique_doc_ids)

        # 6. Step 2 verified claims & evidence records from manuscript sections
        verified_claims = []
        for sec in manuscript.get("sections", []):
            for claim in sec.get("claims", []):
                cid = claim.get("claim_id")
                verif = cit_mgr.get_claim_verification(cid) if cid else None
                verified_claims.append({
                    "claim_id": cid,
                    "section_id": sec.get("section_id"),
                    "claim_text": claim.get("claim_text"),
                    "claim_type": claim.get("claim_type"),
                    "verification_status": claim.get("verification_status"),
                    "verdict": verif.get("verdict") if verif else None,
                    "explanation": verif.get("explanation") if verif else None,
                })

        papers_list = list(papers_by_key.values())
        metadata_warnings = [
            f"Paper '{p['title'][:60]}' is missing metadata fields: {', '.join(p['missing_metadata_fields'])}"
            for p in papers_list
            if p.get("missing_metadata_fields")
        ]

        # Determine evidence coverage honestly
        usable_papers = [p for p in papers_list if p.get("passages") or p.get("limitations") or p.get("methods")]
        if len(usable_papers) == 0 or len(evidence_passages) == 0:
            coverage = "insufficient"
            retrieval_status = "empty"
        elif len(usable_papers) < 2 or len(evidence_passages) < 2:
            coverage = "partial"
        else:
            coverage = "adequate"

        return {
            "query": query,
            "retrieval_status": retrieval_status,
            "retrieval_error": retrieval_error,
            "papers": papers_list,
            "evidence_passages": evidence_passages,
            "citation_relationships": citation_relationships,
            "verified_claims": verified_claims,
            "metadata_warnings": metadata_warnings,
            "evidence_coverage": coverage,
        }


class GapAnalysisService:
    """Identifies *potential* research gaps grounded strictly in retrieved evidence and limitations."""

    def __init__(
        self,
        api_url: str = QWEN_URL,
        model: str = QWEN_MODEL,
        literature_context: ManuscriptLiteratureContext | None = None,
        gap_analyzer: GapAnalyzer | None = None,
    ):
        self.api_url = api_url
        self.model = model
        self.gap_analyzer = gap_analyzer or GapAnalyzer(api_url=api_url, model=model)
        self.literature_context = literature_context or ManuscriptLiteratureContext(gap_analyzer=self.gap_analyzer)

    def _call_llm(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        """Execute LLM JSON completion strictly catching all failures."""
        resp = requests.post(
            self.api_url,
            json={
                "model": self.model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                "temperature": 0.15,
                "max_tokens": MAX_OUTPUT_TOKENS,
            },
            timeout=TIMEOUT_SECONDS,
        )
        resp.raise_for_status()
        payload = resp.json()
        raw = payload["choices"][0]["message"]["content"]
        parsed = self.gap_analyzer._parse_json(raw)
        if not isinstance(parsed, dict) or parsed.get("summary") == "Parsing error occurred while processing model output.":
            raise ValueError("LLM returned invalid or unparseable JSON for gap analysis.")
        return parsed

    def analyze_gaps(
        self,
        manuscript: dict[str, Any],
        citation_manager: CitationManager | None = None,
        context_override: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Run grounded potential research gap identification for a manuscript.

        Never fabricates papers/DOIs/passages, never claims absence proves a gap,
        and never auto-approves gaps on LLM or retrieval failure.
        """
        manuscript_id = manuscript.get("manuscript_id") or ""
        ctx = context_override or self.literature_context.gather(manuscript, citation_manager=citation_manager)
        now = _now_iso()

        retrieval_status = ctx.get("retrieval_status", "empty")
        coverage = ctx.get("evidence_coverage", "insufficient")
        papers = ctx.get("papers", [])
        passages = ctx.get("evidence_passages", [])
        citations_graph = ctx.get("citation_relationships", [])
        verified_claims = ctx.get("verified_claims", [])

        # Fail-safe 1: Retrieval Failure
        if retrieval_status == "failed":
            return {
                "status": "retrieval_failed",
                "manuscript_id": manuscript_id,
                "retrieval_status": "failed",
                "llm_status": "not_run",
                "evidence_coverage": "insufficient",
                "summary": f"Literature retrieval failed ({ctx.get('retrieval_error')}). Potential research gaps cannot be identified safely.",
                "incomplete_retrieval_warning": "Literature retrieval failed. Do not treat lack of retrieved evidence as proof of any research gap.",
                "metadata_warnings": ctx.get("metadata_warnings", []),
                "supporting_literature": [],
                "evidence_passages": [],
                "citation_relationships": [],
                "gaps": [],
                "generated_at": now,
            }

        # Fail-safe 2: Empty or severely insufficient retrieval (< 1 usable paper / passage)
        if retrieval_status == "empty" or len(papers) == 0 or len(passages) == 0:
            return {
                "status": "insufficient_evidence",
                "manuscript_id": manuscript_id,
                "retrieval_status": retrieval_status,
                "llm_status": "not_run",
                "evidence_coverage": "insufficient",
                "summary": "Insufficient literature evidence was retrieved to perform a reliable research gap analysis.",
                "incomplete_retrieval_warning": (
                    "Too few papers or passages were retrieved. Absence of a topic in retrieved papers "
                    "does NOT demonstrate a genuine research gap."
                ),
                "metadata_warnings": ctx.get("metadata_warnings", []),
                "supporting_literature": papers,
                "evidence_passages": passages,
                "citation_relationships": citations_graph,
                "gaps": [],
                "generated_at": now,
            }

        # Prepare incomplete-retrieval caveat if only 1 paper was retrieved
        incomplete_warning = None
        if coverage != "adequate" or len(papers) < 2:
            incomplete_warning = (
                f"Incomplete retrieval notice: Only {len(papers)} paper(s) retrieved (coverage: '{coverage}'). "
                "Any identified potential gaps must be treated cautiously; missing coverage here may reflect incomplete retrieval rather than an open gap in the field."
            )

        # Build indexed paper reference block for LLM prompt
        paper_blocks = []
        for idx, p in enumerate(papers[:12], start=1):
            lim_str = "; ".join(p.get("limitations", [])[:4]) or "None explicitly extracted"
            meth_str = "; ".join(p.get("methods", [])[:4]) or "Not extracted"
            ds_str = ", ".join(p.get("datasets", [])[:4]) or "Not extracted"
            res_str = "; ".join(p.get("metrics_and_results", [])[:3]) or "Not extracted"
            psg_str = " | ".join((ps.get("excerpt") or ps.get("text") or "")[:260] for ps in p.get("passages", [])[:2])
            paper_blocks.append(
                f"[{idx}] Title: {p['title']} | DocID: {p.get('document_id') or 'N/A'} | Year: {p.get('publication_year') or 'Unknown'} | DOI: {p.get('doi') or 'Missing'}\n"
                f"  Methods: {meth_str}\n"
                f"  Datasets: {ds_str}\n"
                f"  Metrics/Results: {res_str}\n"
                f"  Explicit Limitations & Failures: {lim_str}\n"
                f"  Passages: {psg_str}"
            )

        verif_str = ""
        if verified_claims:
            verif_str = "\nVERIFIED MANUSCRIPT CLAIMS FROM STEP 2:\n" + "\n".join(
                f"- [{c.get('verdict') or c.get('verification_status')}] {c.get('claim_text')}"
                for c in verified_claims[:10]
            )

        graph_str = ""
        if citations_graph:
            graph_str = "\nCITATION GRAPH LINKS:\n" + "\n".join(
                f"- {g.get('source_title') or g.get('source_id')} -> cites -> {g.get('target_title') or g.get('target_id')}"
                for g in citations_graph[:8]
            )

        system_prompt = (
            "You are an objective Academic Research Gap Analyst for ResearchMind. "
            "Identify ONLY potential research gaps strictly grounded in the provided papers, "
            "methodologies, datasets, metrics, and explicit limitations. NEVER fabricate DOIs, "
            "papers, or metrics. NEVER claim a gap is proven solely because retrieved papers do not mention it. "
            "Return valid JSON only."
        )

        user_prompt = f"""MANUSCRIPT PROFILE:
- Title: {manuscript.get('title')}
- Topic: {manuscript.get('topic')}
- Domain: {manuscript.get('domain')}
- Problem Statement: {manuscript.get('problem_statement')}
- Research Objectives: {manuscript.get('research_objectives')}
- Research Questions: {manuscript.get('research_questions')}
- Proposed Methodology: {manuscript.get('proposed_methodology')}
- Dataset Info: {manuscript.get('dataset_info')}
{verif_str}
{graph_str}

RETRIEVED LITERATURE CORPUS ({len(paper_blocks)} papers, coverage={coverage}):
{chr(10).join(paper_blocks)}

TASK:
Identify potential research gaps across these allowed categories:
{json.dumps(GAP_CATEGORIES)}

Return ONLY valid JSON:
{{
  "summary": "Balanced overview of literature patterns and potential gaps without overclaiming.",
  "gaps": [
    {{
      "title": "Concise gap title framed cautiously as a potential gap",
      "category": "One of the 8 allowed categories",
      "explanation": "Detailed evidence-based explanation referencing paper indices [1], [2], etc.",
      "supporting_paper_indices": [1, 2],
      "supporting_evidence_passages": ["Direct excerpt or finding from the corpus"],
      "relevant_paper_limitations": ["Explicit limitation noted in retrieved papers"],
      "confidence_level": "high" | "medium" | "low",
      "potential_research_opportunity": "Potential research direction to investigate this gap"
    }}
  ]
}}"""

        try:
            llm_res = self._call_llm(system_prompt, user_prompt)
            raw_gaps = llm_res.get("gaps", [])
            if not isinstance(raw_gaps, list):
                raw_gaps = []
        except Exception as exc:
            # Fail-safe 3: LLM failure -> return explicit error status, ZERO auto-approved or fabricated gaps
            return {
                "status": "llm_failed",
                "manuscript_id": manuscript_id,
                "retrieval_status": retrieval_status,
                "llm_status": "failed",
                "llm_error": str(exc),
                "evidence_coverage": coverage,
                "summary": f"Potential gap synthesis failed because the LLM service encountered an error: {exc}",
                "incomplete_retrieval_warning": incomplete_warning,
                "metadata_warnings": ctx.get("metadata_warnings", []),
                "supporting_literature": papers,
                "evidence_passages": passages,
                "citation_relationships": citations_graph,
                "gaps": [],
                "generated_at": now,
            }

        normalized_gaps: list[dict[str, Any]] = []
        for idx, g in enumerate(raw_gaps, start=1):
            if not isinstance(g, dict):
                continue
            title = (g.get("title") or "").strip()
            explanation = (g.get("explanation") or "").strip()
            if not title or not explanation:
                continue

            # Resolve supporting papers strictly against retrieved papers (1-based indices)
            sup_indices = g.get("supporting_paper_indices") or []
            supporting_papers: list[dict[str, Any]] = []
            supporting_passages: list[dict[str, Any]] = []

            for p_idx in sup_indices:
                try:
                    pi = int(p_idx)
                    if 1 <= pi <= len(papers):
                        p_obj = papers[pi - 1]
                        supporting_papers.append({
                            "document_id": p_obj.get("document_id"),
                            "title": p_obj.get("title"),
                            "doi": p_obj.get("doi"),
                            "publication_year": p_obj.get("publication_year"),
                            "missing_metadata_fields": p_obj.get("missing_metadata_fields", []),
                        })
                        for psg in p_obj.get("passages", [])[:2]:
                            supporting_passages.append({
                                "chunk_id": psg.get("chunk_id"),
                                "document_id": p_obj.get("document_id"),
                                "title": p_obj.get("title"),
                                "section": psg.get("section"),
                                "excerpt": psg.get("text"),
                            })
                except (TypeError, ValueError):
                    continue

            # Match cited [N] in explanation if supporting_paper_indices omitted
            if not supporting_papers:
                for m in re.finditer(r"\[(\d+)\]", explanation):
                    pi = int(m.group(1))
                    if 1 <= pi <= len(papers):
                        p_obj = papers[pi - 1]
                        if not any(sp.get("title") == p_obj.get("title") for sp in supporting_papers):
                            supporting_papers.append({
                                "document_id": p_obj.get("document_id"),
                                "title": p_obj.get("title"),
                                "doi": p_obj.get("doi"),
                                "publication_year": p_obj.get("publication_year"),
                                "missing_metadata_fields": p_obj.get("missing_metadata_fields", []),
                            })
                            for psg in p_obj.get("passages", [])[:1]:
                                supporting_passages.append({
                                    "chunk_id": psg.get("chunk_id"),
                                    "document_id": p_obj.get("document_id"),
                                    "title": p_obj.get("title"),
                                    "section": psg.get("section"),
                                    "excerpt": psg.get("text"),
                                })

            # Include LLM-cited excerpts only if we match or ground them; keep retrieved passages as canonical provenance
            llm_quotes = [str(q).strip() for q in (g.get("supporting_evidence_passages") or []) if q]
            for lq in llm_quotes[:2]:
                if not any(lq[:40].lower() in (sp.get("excerpt") or "").lower() for sp in supporting_passages):
                    # Verify quote actually appears in retrieved corpus passages to prevent fabrication
                    for corpus_psg in passages:
                        if lq[:35].lower() in (corpus_psg.get("excerpt") or "").lower():
                            supporting_passages.append(corpus_psg)
                            break

            relevant_limits = [str(l).strip() for l in (g.get("relevant_paper_limitations") or []) if l]

            # False-gap safeguard:
            # 1) Reject or downgrade if gap relies purely on an "absence of prior studies" claim without evidence/limitations
            # 2) Downgrade confidence and coverage if incomplete retrieval (<2 papers or 0 supporting papers)
            has_absence = _has_absence_only_claim(explanation + " " + title)
            gap_coverage = "adequate"
            conf = str(g.get("confidence_level") or "medium").lower()
            if conf not in ("high", "medium", "low"):
                conf = "medium"

            warning_note = ""
            if len(supporting_papers) == 0 or (len(supporting_passages) == 0 and len(relevant_limits) == 0):
                gap_coverage = "insufficient"
                conf = "low"
                warning_note = "Insufficient retrieved evidence passages supporting this potential gap."
            elif coverage != "adequate" or len(papers) < 2 or len(supporting_papers) < 2:
                gap_coverage = "partial"
                if conf == "high":
                    conf = "medium"
                if has_absence:
                    gap_coverage = "insufficient"
                    conf = "low"
                    warning_note = (
                        "Potential false gap risk: Absence of mention in partial retrieval does not establish a true gap in literature."
                    )
            elif has_absence and len(relevant_limits) == 0:
                gap_coverage = "insufficient"
                conf = "low"
                warning_note = "Claim relies on absence in retrieved subset rather than documented paper limitations."

            gap_id = f"gap_{uuid.uuid4().hex[:8]}"
            normalized_gaps.append({
                "gap_id": gap_id,
                "title": title,
                "explanation": explanation,
                "category": normalize_gap_category(g.get("category", "")),
                "supporting_papers": supporting_papers,
                "supporting_evidence_passages": supporting_passages,
                "relevant_paper_limitations": relevant_limits,
                "evidence_coverage": gap_coverage,
                "confidence_level": conf,
                "potential_research_opportunity": (g.get("potential_research_opportunity") or "").strip(),
                "status_label": "Unverified Potential Gap" if gap_coverage == "insufficient" else "Potential Research Gap",
                "is_potential_only": True,
                "warning": warning_note or None,
                "decision": "pending",  # Requires explicit researcher decision
                "decision_note": "",
                "decided_at": None,
                "decided_by": None,
            })

        return {
            "status": "success" if not incomplete_warning else "partial_coverage",
            "manuscript_id": manuscript_id,
            "retrieval_status": retrieval_status,
            "llm_status": "success",
            "evidence_coverage": coverage,
            "summary": str(llm_res.get("summary") or "Potential research gaps synthesized from retrieved literature."),
            "incomplete_retrieval_warning": incomplete_warning,
            "metadata_warnings": ctx.get("metadata_warnings", []),
            "supporting_literature": papers,
            "supporting_paper_ids": [p.get("document_id") or p.get("title") for p in papers],
            "supporting_evidence_ids": [ep.get("chunk_id") for ep in passages if ep.get("chunk_id")],
            "evidence_passages": passages,
            "citation_relationships": citations_graph,
            "gaps": normalized_gaps,
            "generated_at": now,
        }
