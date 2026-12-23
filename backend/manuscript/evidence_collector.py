"""Evidence Collector for ResearchMind Manuscript Studio.

Retrieves grounded literature evidence from the existing ResearchMind RAG pipeline
(Qdrant, BGE-M3, BM25, RRF, BGE Reranker) and local processed library papers.
Connects retrieved evidence to CitationManager to guarantee traceable, verified citations.
"""

from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from backend.agents.verifier import VerifierAgent
from backend.manuscript.citation_manager import CitationManager
from backend.retrieval.evidence_builder import EvidenceBuilder

PROJECT_ROOT = Path(__file__).resolve().parents[2]
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
EXTRACTIONS_DIR = PROJECT_ROOT / "data" / "extractions"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class EvidenceCollector:
    """Collects and organizes academic evidence for section drafting and verifies claims."""

    _shared_retriever = None
    _processed_papers_cache: list[dict[str, Any]] | None = None

    def __init__(self, verifier: VerifierAgent | None = None):
        self.verifier = verifier or VerifierAgent()
        self.evidence_builder = EvidenceBuilder()

    @classmethod
    def _get_processed_papers(cls) -> list[dict[str, Any]]:
        """Cache processed library papers in memory to avoid repeated disk reads."""
        if cls._processed_papers_cache is None:
            papers = []
            if PROCESSED_DIR.exists():
                for p_file in PROCESSED_DIR.glob("*.json"):
                    try:
                        p_data = json.loads(p_file.read_text(encoding="utf-8"))
                        p_data["_stem"] = p_file.stem
                        papers.append(p_data)
                    except Exception:
                        continue
            cls._processed_papers_cache = papers
        return cls._processed_papers_cache

    @classmethod
    def _get_retriever(cls):
        """Lazy-initialize a shared retriever once per process to avoid loading BGE-M3 repeatedly."""
        if cls._shared_retriever is None:
            try:
                from backend.retrieval.rag_retriever import ResearchRetriever
                cls._shared_retriever = ResearchRetriever()
            except Exception as exc:
                print(f"[EvidenceCollector] Shared retriever init notice: {exc}", file=sys.stderr)
        return cls._shared_retriever

    LITERATURE_DEPENDENT_SECTIONS = {
        "introduction",
        "related work",
        "literature review",
        "research gap",
        "discussion",
        "literature classification",
        "thematic analysis",
        "comparative analysis",
        "results and synthesis",
        "background",
        "state of the art"
    }

    @classmethod
    def is_literature_dependent(cls, section_title: str) -> bool:
        """Check if a section requires grounded literature citations."""
        clean = section_title.lower().strip()
        clean = re.sub(r"^\d+[\.\s]+", "", clean)
        clean = re.sub(r"^[ivx]+[\.\s]+", "", clean)
        return any(term in clean for term in cls.LITERATURE_DEPENDENT_SECTIONS)

    @classmethod
    def build_section_query(cls, profile: dict[str, Any], section_title: str) -> str:
        """Formulate a targeted retrieval query for this specific section."""
        topic = profile.get("topic") or profile.get("title") or ""
        domain = profile.get("domain") or ""
        keywords = profile.get("keywords") or []
        kw_str = " ".join(keywords[:4]) if isinstance(keywords, list) else str(keywords)
        problem = (profile.get("problem_statement") or "")[:150]

        clean_title = re.sub(r"^\d+[\.\s]+", "", section_title).strip()

        if "related work" in clean_title.lower() or "literature" in clean_title.lower():
            return f"{topic} {domain} existing methods baseline architectures {kw_str}".strip()
        elif "gap" in clean_title.lower():
            return f"{topic} limitations open challenges drawbacks bottlenecks {problem}".strip()
        elif "discussion" in clean_title.lower():
            return f"{topic} comparative results trade-offs practical limitations {domain}".strip()
        elif "methodology" in clean_title.lower() or "architecture" in clean_title.lower():
            method = profile.get("proposed_methodology") or ""
            return f"{topic} {method} architecture pipeline dataset {kw_str}".strip()
        else:
            return f"{topic} {clean_title} {domain} {problem}".strip()

    def collect_for_section_with_status(
        self,
        profile: dict[str, Any],
        section_title: str,
        citation_manager: CitationManager,
        final_k: int = 4,
    ) -> dict[str, Any]:
        """Retrieve evidence chunks with explicit retrieval failure status and evidence provenance."""
        query = self.build_section_query(profile, section_title)
        raw_chunks: list[dict[str, Any]] = []
        retrieval_error: str | None = None
        retriever_attempted = False

        # 1. Try hybrid retrieval via shared ResearchRetriever
        try:
            retriever = self._get_retriever()
            if retriever:
                retriever_attempted = True
                raw_chunks = retriever.search(query=query, candidate_k=20, final_k=final_k)
        except Exception as exc:
            retrieval_error = str(exc)
            print(f"[EvidenceCollector] ResearchRetriever warning ({exc}). Checking local corpus.", file=sys.stderr)

        # 2. Fallback / supplement from in-memory processed papers
        if len(raw_chunks) < 2:
            topic_terms = [
                w.lower() for w in re.findall(r"[a-zA-Z0-9_-]+", query)
                if len(w) > 3 and w.lower() not in {"papers", "paper", "method", "using", "approach"}
            ]
            for p_data in self._get_processed_papers()[:40]:
                try:
                    p_title = p_data.get("title") or ""
                    p_abstract = p_data.get("abstract") or ""
                    matches = sum(1 for term in topic_terms if term in p_title.lower() or term in p_abstract.lower())
                    if matches >= 2:
                        raw_chunks.append({
                            "title": p_title,
                            "document_id": p_data.get("document_id") or p_data.get("_stem"),
                            "chunk_id": f"{p_data.get('document_id') or p_data.get('_stem')}_chunk_0",
                            "section": "Abstract",
                            "text": p_abstract or (p_data.get("chunks", [{}])[0].get("text", "") if p_data.get("chunks") else ""),
                            "doi": p_data.get("doi"),
                            "publication_year": p_data.get("publication_year"),
                            "journal": p_data.get("journal") or p_data.get("source"),
                        })
                    if len(raw_chunks) >= final_k:
                        break
                except Exception:
                    continue
                    p_abstract = p_data.get("abstract") or ""
                    matches = sum(1 for term in topic_terms if term in p_title.lower() or term in p_abstract.lower())
                    if matches >= 2:
                        raw_chunks.append({
                            "title": p_title,
                            "document_id": p_data.get("document_id") or p_file.stem,
                            "chunk_id": f"{p_data.get('document_id') or p_file.stem}_chunk_0",
                            "section": "Abstract",
                            "text": p_abstract or (p_data.get("chunks", [{}])[0].get("text", "")),
                            "doi": p_data.get("doi"),
                            "publication_year": p_data.get("publication_year"),
                            "journal": p_data.get("journal") or p_data.get("source"),
                        })
                    if len(raw_chunks) >= final_k:
                        break
                except Exception:
                    continue

        # Also pull already verified literature from manuscript citations / Step 3 report if retriever failed or sparse
        if not raw_chunks and not retrieval_error:
            return {
                "retrieval_status": "empty",
                "retrieval_error": None,
                "evidence_items": [],
                "evidence_prompt_text": "",
            }

        if not raw_chunks and retrieval_error:
            return {
                "retrieval_status": "failed",
                "retrieval_error": retrieval_error,
                "evidence_items": [],
                "evidence_prompt_text": "",
            }

        # 3. Deduplicate by title & register each source in CitationManager with rich provenance
        evidence_items = []
        seen_titles = set()

        for chunk in raw_chunks:
            title = chunk.get("title") or chunk.get("filename") or "Academic Source"
            norm_title = re.sub(r"[^a-z0-9]", "", title.lower())
            if not norm_title or norm_title in seen_titles:
                continue
            seen_titles.add(norm_title)

            index = citation_manager.register_source(chunk)
            registered_src = citation_manager.get_by_index(index)
            doc_id = (registered_src.get("document_id") if registered_src else None) or chunk.get("document_id") or f"doc_{index}"
            ev_id = str(chunk.get("chunk_id") or f"{doc_id}_ev_{index}")

            snippet = str(chunk.get("text") or chunk.get("snippet") or "").strip()
            clean_snippet = re.sub(r"\s+", " ", snippet)[:600]

            item = {
                "citation_index": index,
                "evidence_id": ev_id,
                "source_paper_id": doc_id,
                "document_id": doc_id,
                "title": title,
                "authors": registered_src.get("authors") if registered_src else chunk.get("authors", []),
                "publication_year": registered_src.get("publication_year") if registered_src else chunk.get("publication_year", "n.d."),
                "doi": registered_src.get("doi") if registered_src else chunk.get("doi"),
                "page_or_section": chunk.get("section") or chunk.get("page") or "Unknown section",
                "supporting_passage": clean_snippet,
                "snippet": clean_snippet,
            }
            evidence_items.append(item)

        prompt_lines = [
            "GROUNDED LITERATURE EVIDENCE (Use these exact numeric citations [N] where relevant in this section):"
        ]
        for it in evidence_items:
            authors_repr = ""
            if it["authors"]:
                authors_repr = f" by {', '.join(it['authors'][:2])}" + (" et al." if len(it["authors"]) > 2 else "")
            year_repr = f", {it['publication_year']}" if it['publication_year'] else ""
            doi_repr = f" (DOI: {it['doi']})" if it.get("doi") else ""

            prompt_lines.append(
                f"[{it['citation_index']}] \"{it['title']}\"{authors_repr}{year_repr}{doi_repr} [Section: {it['page_or_section']}]\n"
                f"Key Evidence / Findings ({it['evidence_id']}): {it['snippet']}"
            )

        return {
            "retrieval_status": "degraded_local_fallback" if (retrieval_error and retriever_attempted) else "success",
            "retrieval_error": retrieval_error,
            "evidence_items": evidence_items,
            "evidence_prompt_text": "\n\n".join(prompt_lines),
        }

    def collect_for_section(
        self,
        profile: dict[str, Any],
        section_title: str,
        citation_manager: CitationManager,
        final_k: int = 4,
    ) -> tuple[list[dict[str, Any]], str]:
        """Backward-compatible wrapper returning (evidence_items, evidence_prompt_text)."""
        res = self.collect_for_section_with_status(
            profile=profile,
            section_title=section_title,
            citation_manager=citation_manager,
            final_k=final_k,
        )
        return res["evidence_items"], res["evidence_prompt_text"]

    def collect_evidence_for_claim(
        self,
        claim_text: str,
        candidate_k: int = 20,
        final_k: int = 4,
        target_doc_ids: list[str] | None = None,
        target_titles: list[str] | None = None,
    ) -> list[dict[str, Any]]:
        """Retrieve grounded literature evidence specifically for an individual claim.

        Pipeline: BGE-M3 + BM25 -> RRF -> BGE Reranker -> EvidenceBuilder.
        """
        claim_clean = (claim_text or "").strip()
        if not claim_clean:
            return []

        raw_chunks: list[dict[str, Any]] = []

        # Filter by target documents if specified
        target_doc_set = set(target_doc_ids or [])
        target_title_norm = [re.sub(r"[^a-z0-9]", "", t.lower()) for t in (target_titles or []) if t]

        # 1. Search in-memory processed library papers directly (instantaneous)
        processed_papers = self._get_processed_papers()
        if target_doc_set or target_title_norm:
            for p_data in processed_papers:
                p_doc_id = p_data.get("document_id") or p_data.get("_stem")
                p_title = p_data.get("title") or ""
                p_title_clean = re.sub(r"[^a-z0-9]", "", p_title.lower())

                is_match = (p_doc_id in target_doc_set) or any(
                    t in p_title_clean or p_title_clean in t for t in target_title_norm if len(t) > 6
                )
                if is_match:
                    p_abstract = p_data.get("abstract") or ""
                    raw_chunks.append({
                        "chunk_id": f"{p_doc_id}_chunk_0",
                        "document_id": p_doc_id,
                        "title": p_title,
                        "doi": p_data.get("doi"),
                        "publication_year": p_data.get("publication_year"),
                        "section": "Abstract",
                        "text": p_abstract[:1000] if p_abstract else (p_data.get("chunks", [{}])[0].get("text", "") if p_data.get("chunks") else ""),
                        "score": 1.0,
                    })
                    if len(raw_chunks) >= final_k:
                        break

        # 2. Hybrid retrieval via shared retriever if chunks still empty
        if not raw_chunks:
            try:
                retriever = self._get_retriever()
                if retriever:
                    raw_chunks = retriever.search(
                        query=claim_clean,
                        candidate_k=candidate_k,
                        final_k=final_k * 2,
                    )
            except Exception as exc:
                print(f"[EvidenceCollector] Retriever notice ({exc}). Searching local cache.", file=sys.stderr)

        # 3. In-memory term matching fallback if chunks still empty
        if len(raw_chunks) < 1 and processed_papers:
            terms = [
                w.lower() for w in re.findall(r"[a-zA-Z0-9_-]+", claim_clean)
                if len(w) > 3 and w.lower() not in {"this", "that", "with", "from", "using", "paper", "study", "approach"}
            ]

            for p_data in processed_papers[:40]:
                p_title = p_data.get("title") or ""
                p_doc_id = p_data.get("document_id") or p_data.get("_stem")
                p_doi = p_data.get("doi")
                p_year = p_data.get("publication_year")

                # Check abstract
                p_abstract = p_data.get("abstract") or ""
                score = sum(1 for t in terms if t in p_abstract.lower() or t in p_title.lower())

                best_sec_text = ""
                best_sec_name = "Abstract"
                best_sec_score = score

                for sec in p_data.get("sections", []):
                    sec_content = sec.get("content") or ""
                    sec_matches = sum(1 for t in terms if t in sec_content.lower())
                    if sec_matches > best_sec_score:
                        best_sec_score = sec_matches
                        best_sec_text = sec_content[:1000]
                        best_sec_name = sec.get("title") or "Section"

                if best_sec_score >= 1 or (target_doc_set and p_doc_id in target_doc_set):
                    raw_chunks.append({
                        "chunk_id": f"{p_doc_id}_chunk_1",
                        "document_id": p_doc_id,
                        "title": p_title,
                        "doi": p_doi,
                        "publication_year": p_year,
                        "section": best_sec_name,
                        "text": best_sec_text or p_abstract,
                        "score": float(best_sec_score),
                    })

                if len(raw_chunks) >= final_k:
                    break

        if not raw_chunks:
            return []

        # 3. Format structured evidence items using EvidenceBuilder standard schema
        evidence_items: list[dict[str, Any]] = []
        for rank, chunk in enumerate(raw_chunks[:final_k], start=1):
            built = self.evidence_builder.build_item(chunk, rank=rank)
            # Flatten paper metadata for VerifierAgent compatibility
            paper_meta = built.get("paper", {})
            evidence_items.append({
                "rank": rank,
                "chunk_id": built.get("chunk_id") or chunk.get("chunk_id") or f"chk_{rank}",
                "document_id": chunk.get("document_id") or paper_meta.get("doi") or f"doc_{rank}",
                "title": paper_meta.get("title") or chunk.get("title") or "Literature Source",
                "doi": paper_meta.get("doi") or chunk.get("doi"),
                "publication_year": paper_meta.get("year") or chunk.get("publication_year"),
                "section": built.get("section") or chunk.get("section") or "Body",
                "text": built.get("text") or chunk.get("text") or "",
                "score": chunk.get("score") or chunk.get("reranker_score") or 1.0,
            })

        return evidence_items

    def verify_manuscript_claim(
        self,
        claim: dict[str, Any],
        citation_manager: CitationManager | None = None,
        allow_heuristic_fallback: bool = False,
    ) -> dict[str, Any]:
        """Verify an individual manuscript claim against retrieved literature evidence.

        Returns a structured verification record containing:
        - claim_id
        - manuscript_id
        - section_id
        - claim_text
        - verdict (SUPPORTED | CONTRADICTED | PARTIALLY_SUPPORTED | UNRESOLVED)
        - confidence (0.0 to 1.0)
        - explanation
        - source_paper_ids
        - chunk_ids
        - excerpts
        - timestamp
        """
        claim_id = claim.get("claim_id") or f"claim_{uuid.uuid4().hex[:8]}"
        manuscript_id = claim.get("manuscript_id") or ""
        section_id = claim.get("section_id") or ""
        claim_text = (claim.get("claim_text") or "").strip()
        claim_type = claim.get("claim_type") or "empirical_claim"
        requires_citation = bool(claim.get("requires_citation", True))
        cited_indices = claim.get("cited_indices") or []

        now = _now_iso()

        # If claim text is empty
        if not claim_text:
            return {
                "claim_id": claim_id,
                "manuscript_id": manuscript_id,
                "section_id": section_id,
                "claim_text": "",
                "claim_type": claim_type,
                "requires_citation": requires_citation,
                "verdict": "UNRESOLVED",
                "confidence": 0.0,
                "explanation": "Claim text is empty; verification cannot proceed.",
                "summary": "No claim provided.",
                "source_paper_ids": [],
                "chunk_ids": [],
                "excerpts": [],
                "cited_indices": [],
                "primary_source": None,
                "timestamp": now,
            }

        # Resolve target papers if cited indices are present
        target_doc_ids: list[str] = []
        target_titles: list[str] = []
        if citation_manager and cited_indices:
            for idx in cited_indices:
                src = citation_manager.get_by_index(idx)
                if src:
                    if src.get("document_id"):
                        target_doc_ids.append(src["document_id"])
                    if src.get("title"):
                        target_titles.append(src["title"])

        # Retrieve evidence specifically for this claim
        evidence = self.collect_evidence_for_claim(
            claim_text=claim_text,
            target_doc_ids=target_doc_ids if target_doc_ids else None,
            target_titles=target_titles if target_titles else None,
            candidate_k=20,
            final_k=4,
        )

        # UNRESOLVED if no evidence found
        if not evidence:
            return {
                "claim_id": claim_id,
                "manuscript_id": manuscript_id,
                "section_id": section_id,
                "claim_text": claim_text,
                "claim_type": claim_type,
                "requires_citation": requires_citation,
                "verdict": "UNRESOLVED",
                "confidence": 0.0,
                "explanation": "No relevant literature evidence was found in the indexed corpus for this claim.",
                "summary": "No corroborating or refuting evidence retrieved from indexed literature.",
                "source_paper_ids": [],
                "chunk_ids": [],
                "excerpts": [],
                "cited_indices": cited_indices,
                "primary_source": None,
                "timestamp": now,
            }

        # Execute rigorous verification using VerifierAgent
        verif_res = self.verifier.verify_claim(
            claim=claim_text,
            evidence=evidence,
            allow_heuristic_fallback=allow_heuristic_fallback,
        )

        verdict = verif_res.get("verdict") or "UNRESOLVED"
        confidence = float(verif_res.get("confidence", 0.0))
        explanation = verif_res.get("rationale") or verif_res.get("summary") or ""
        summary = verif_res.get("summary") or f"Claim evaluated as {verdict}."

        source_paper_ids = list({
            str(e.get("document_id") or e.get("title") or "")
            for e in evidence if (e.get("document_id") or e.get("title"))
        })
        chunk_ids = [str(e.get("chunk_id")) for e in evidence if e.get("chunk_id")]
        excerpts = [(e.get("text") or "")[:400] for e in evidence[:3] if e.get("text")]

        return {
            "claim_id": claim_id,
            "manuscript_id": manuscript_id,
            "section_id": section_id,
            "claim_text": claim_text,
            "claim_type": claim_type,
            "requires_citation": requires_citation,
            "verdict": verdict,
            "confidence": confidence,
            "explanation": explanation,
            "summary": summary,
            "source_paper_ids": source_paper_ids,
            "chunk_ids": chunk_ids,
            "excerpts": excerpts,
            "cited_indices": cited_indices,
            "primary_source": verif_res.get("primary_source"),
            "citation_fidelity": verif_res.get("citation_fidelity"),
            "checks": verif_res.get("checks", []),
            "timestamp": now,
        }

    def verify_claims_for_section(
        self,
        claims: list[dict[str, Any]],
        citation_manager: CitationManager | None = None,
        allow_heuristic_fallback: bool = False,
    ) -> list[dict[str, Any]]:
        """Verify all extracted claims from a section and return list of verification records."""
        records = []
        for claim in claims:
            rec = self.verify_manuscript_claim(
                claim=claim,
                citation_manager=citation_manager,
                allow_heuristic_fallback=allow_heuristic_fallback,
            )
            # Update claim verification status in place
            v = rec.get("verdict", "UNRESOLVED").lower()
            claim["verification_status"] = v
            records.append(rec)
        return records

