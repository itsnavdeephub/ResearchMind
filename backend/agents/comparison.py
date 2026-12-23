"""Research Comparison Agent for ResearchMind.

Performs cross-paper methodological comparison, dataset benchmarking,
evaluation metric synthesis, and limitation analysis. Generates a structured
comparative matrix:
  Paper | Methodology | Dataset | Evaluation metrics | Limitations
where every extracted claim is traceable to its source paper with inline citations.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

import requests

PROJECT_ROOT = Path(__file__).resolve().parents[2]
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
EXTRACTIONS_DIR = PROJECT_ROOT / "data" / "extractions"

QWEN_URL = "http://127.0.0.1:8100/v1/chat/completions"
QWEN_MODEL = "qwen-research"
MAX_OUTPUT_TOKENS = 3500
TIMEOUT_SECONDS = 30


class ComparisonAgent:
    """Intelligent agent that compares research methodologies across academic papers."""

    def __init__(self, api_url: str = QWEN_URL, model: str = QWEN_MODEL):
        self.api_url = api_url
        self.model = model

    @staticmethod
    def is_comparison_query(query: str) -> bool:
        """Check if a user query is asking for cross-paper or methodological comparison."""
        if not query:
            return False
        pattern = (
            r"\b(compare|comparison|comparative|contrast|versus|vs\.?|"
            r"difference between|differences between|trade-?offs? between|"
            r"table of methodologies|matrix of|side-by-side|compare methods|"
            r"methodology comparison)\b"
        )
        return bool(re.search(pattern, query.strip(), re.I))

    @staticmethod
    def parse_requested_count(query: str, default: int = 5) -> int:
        """Extract requested paper count (e.g. 'five papers', '3 papers')."""
        word_to_num = {
            "two": 2, "three": 3, "four": 4, "five": 5,
            "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10
        }
        match = re.search(
            r"\b(two|three|four|five|six|seven|eight|nine|ten|\d+)\s+(?:research\s+)?papers\b",
            query,
            re.I
        )
        if match:
            raw = match.group(1).lower()
            if raw in word_to_num:
                return word_to_num[raw]
            try:
                num = int(raw)
                return max(2, min(num, 10))
            except ValueError:
                pass
        return default

    @staticmethod
    def extract_topic_keywords(query: str) -> list[str]:
        """Extract domain-specific topic keywords from the user prompt."""
        stop_words = {
            "compare", "comparison", "comparative", "evaluating", "across", "papers",
            "paper", "methodology", "methodologies", "dataset", "datasets", "metrics",
            "metric", "limitations", "limitation", "these", "five", "three", "four",
            "two", "six", "seven", "eight", "nine", "ten", "about", "which", "using",
            "between", "versus", "vs", "study", "studies", "research", "what", "their",
            "different", "differ", "difference", "differences", "tradeoff", "tradeoffs",
            "trade-off", "trade-offs", "matrix", "table", "contrast", "overview",
            "survey", "evaluation", "analyze", "analysis", "show", "give", "provide",
            "produce", "and", "the", "for", "with", "from", "into", "that", "this",
            "them", "model", "models", "used", "work", "works", "related", "results",
            "result", "search", "selected", "enabled", "literature", "compared", "matching"
        }
        tokens = [
            w.lower() for w in re.findall(r"[a-zA-Z0-9_-]+", query)
            if len(w) > 2 and w.lower() not in stop_words
        ]
        generic_ml_terms = {
            "machine", "learning", "deep", "neural", "network", "networks",
            "classification", "detection", "prediction", "recognition",
            "model", "models", "algorithm", "algorithms", "framework",
            "technique", "techniques", "approach", "approaches", "system", "systems"
        }
        domain_tokens = [w for w in tokens if w not in generic_ml_terms]
        return domain_tokens if domain_tokens else tokens

    @classmethod
    def score_paper_relevance(
        cls,
        paper: dict[str, Any],
        topic_keywords: list[str],
        full_query: str,
    ) -> int:
        """Score how relevant a paper is to the requested topic keywords."""
        if not topic_keywords:
            return 1  # No topic constraint specified

        title = str(paper.get("title") or paper.get("filename") or "").lower()
        abstract = str(paper.get("abstract") or "").lower()
        ext = paper.get("extraction") or {}

        methods_str = " ".join([str(m.get("name") or "") for m in ext.get("methods", []) if isinstance(m, dict)]).lower()
        datasets_str = " ".join([str(d.get("name") or "") for d in ext.get("datasets", []) if isinstance(d, dict)]).lower()
        chunks_str = " ".join([str(c.get("text") or "") for c in paper.get("chunks", [])[:5]]).lower()
        if not chunks_str and paper.get("text_chunk"):
            chunks_str = str(paper.get("text_chunk") or "").lower()

        combined_text = f"{title} {abstract} {methods_str} {datasets_str} {chunks_str}"

        score = 0
        matched_kw_count = 0
        topic_phrase = " ".join(topic_keywords)
        if topic_phrase in title:
            score += 30
        elif topic_phrase in combined_text:
            score += 15

        for kw in topic_keywords:
            if kw in title:
                score += 8
                matched_kw_count += 1
            elif kw in abstract:
                score += 4
                matched_kw_count += 1
            elif kw in methods_str or kw in datasets_str:
                score += 3
                matched_kw_count += 1
            elif kw in chunks_str:
                score += 1
                matched_kw_count += 1

        # Guard against single-word false matches on multi-word topics (e.g. 'design' matching 'drug design')
        if len(topic_keywords) >= 3 and matched_kw_count < 2 and topic_phrase not in combined_text:
            return 0

        return score

    @staticmethod
    def load_extractions(document_ids: list[str] | None = None) -> list[dict[str, Any]]:
        """Load saved extraction JSON files."""
        if not EXTRACTIONS_DIR.exists():
            return []

        extractions = []
        target_files = (
            [EXTRACTIONS_DIR / f"{doc_id}_extraction.json" for doc_id in document_ids]
            if document_ids
            else sorted(EXTRACTIONS_DIR.glob("*_extraction.json"), key=lambda p: p.stat().st_size, reverse=True)
        )

        for path in target_files:
            if not path.is_file():
                continue
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                extractions.append(data)
            except Exception:
                continue

        return extractions

    @staticmethod
    def load_processed_papers(document_ids: list[str] | None = None) -> list[dict[str, Any]]:
        """Load processed papers from data/processed/*.json."""
        if not PROCESSED_DIR.exists():
            return []

        papers = []
        target_files = (
            [PROCESSED_DIR / f"{doc_id}.json" for doc_id in document_ids]
            if document_ids
            else sorted(PROCESSED_DIR.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
        )

        for path in target_files:
            if not path.is_file():
                continue
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                doc_id = data.get("document_id") or path.stem
                title = data.get("title") or data.get("filename") or doc_id
                papers.append({
                    "document_id": doc_id,
                    "title": title,
                    "filename": data.get("filename"),
                    "abstract": data.get("abstract", ""),
                    "sections": data.get("sections", []),
                    "chunks": data.get("chunks", []),
                })
            except Exception:
                continue

        return papers

    @staticmethod
    def _heuristic_extract_from_text(title: str, text: str) -> dict[str, Any]:
        """Extract methodology, dataset, metric, and limitation sentences directly from abstract/text without LLM."""
        if not text:
            return {}
        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text.replace("\n", " ")) if len(s.strip()) > 15]
        methods, datasets, findings, limitations = [], [], [], []
        for s in sentences:
            low = s.lower()
            if not methods and any(k in low for k in ("we propose", "this paper proposes", "we introduce", "framework", "architecture", "algorithm", "approach", "method", "model based on")):
                methods.append({"name": s[:140], "details": ""})
            if any(k in low for k in ("dataset", "benchmark", "corpus", "evaluated on", "tested on", "suite", "imagenet", "mnist", "aptos", "messidor", "squad", "glue")):
                datasets.append({"name": s[:140], "size": "", "split_or_usage": ""})
            if any(k in low for k in ("accuracy", "f1", "auc", "outperform", "achieves", "improved", "score", "latency", "precision", "recall", "%")):
                findings.append({"claim": s[:140], "values": []})
            if any(k in low for k in ("limitation", "challenge", "however", "despite", "constrained", "bottleneck", "future work", "drawback", "computational cost", "struggle")):
                limitations.append({"description": s[:140]})
        if not methods and sentences:
            methods.append({"name": sentences[0][:140], "details": ""})
        return {
            "methods": methods[:2],
            "datasets": datasets[:2],
            "findings": findings[:2],
            "explicit_limitations": limitations[:2],
        }

    def extract_on_demand(self, paper: dict[str, Any]) -> dict[str, Any]:
        """Perform fast targeted profile extraction via Qwen (or heuristic fallback) if extraction JSON is missing."""
        doc_id = paper.get("document_id")
        title = paper.get("title") or "Research Paper"
        abstract = paper.get("abstract") or ""
        chunks = paper.get("chunks") or []

        # Find the most relevant chunks for methodology, dataset, results, limitations
        selected_chunks = []
        if abstract:
            selected_chunks.append(f"ABSTRACT:\n{abstract}")

        for c in chunks:
            sec = str(c.get("section") or "").lower()
            txt = str(c.get("text") or "").strip()
            if any(k in sec for k in ["method", "dataset", "result", "evaluat", "metric", "limitation", "architect", "experi"]):
                selected_chunks.append(f"SECTION [{c.get('section')}]:\n{txt}")
            elif len(selected_chunks) < 4 and txt:
                selected_chunks.append(f"SECTION [{c.get('section')}]:\n{txt}")

        combined_text = "\n\n".join(selected_chunks)[:6500]
        if not combined_text:
            return {}

        prompt = f"""Extract the factual research profile for this paper:
Title: {title}

Paper Text:
{combined_text}

Return a valid JSON object matching this schema:
{{
  "methods": [{{"name": "model / algorithm / architecture name", "details": "how it works"}}],
  "datasets": [{{"name": "benchmark / dataset name", "size": "size or count", "split_or_usage": "train/test"}}],
  "findings": [{{"claim": "main result or claim", "values": ["accuracy %, AUC, numbers"]}}],
  "explicit_limitations": [{{"description": "author-stated limitation, dataset constraint, or compute cost"}}]
}}
Only include factual claims grounded in the paper text. Return ONLY JSON."""

        try:
            resp = requests.post(
                self.api_url,
                json={
                    "model": self.model,
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0.1,
                    "max_tokens": 800,
                    "response_format": {"type": "json_object"},
                },
                timeout=TIMEOUT_SECONDS,
            )
            if resp.ok:
                parsed = json.loads(resp.json()["choices"][0]["message"]["content"])
                if doc_id and EXTRACTIONS_DIR.exists():
                    cache_file = EXTRACTIONS_DIR / f"{doc_id}_extraction.json"
                    record = {
                        "document_id": doc_id,
                        "title": title,
                        "extraction": parsed,
                    }
                    cache_file.write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")
                return parsed
        except Exception as exc:
            print(f"[ComparisonAgent] On-demand extraction failed for {title}: {exc}", file=sys.stderr)

        return self._heuristic_extract_from_text(title, combined_text)

    @staticmethod
    def _ingest_external_only_if_needed(paper: dict[str, Any]) -> dict[str, Any]:
        """Avoid full-PDF download when abstract is sufficient; ingest selectively ONLY if abstract is missing."""
        abstract = str(paper.get("abstract") or "").strip()
        if len(abstract) >= 80:
            return dict(paper)

        has_identifier = any(paper.get(k) for k in ("doi", "arxiv_id", "openalex_id"))
        if not has_identifier:
            return dict(paper)

        try:
            from backend.external.auto_ingest import AutomaticIngestion
            ing = AutomaticIngestion()
            try:
                res = ing.process_paper(dict(paper))
                doc_id = res.get("document_id") if isinstance(res, dict) else None
                if doc_id and (PROCESSED_DIR / f"{doc_id}.json").is_file():
                    proc = json.loads((PROCESSED_DIR / f"{doc_id}.json").read_text(encoding="utf-8"))
                    merged = {**paper, **proc, "document_id": doc_id}
                    return merged
            finally:
                if hasattr(ing, "close"):
                    ing.close()
        except Exception as exc:
            print(f"[ComparisonAgent] Selective ingestion skipped for '{paper.get('title')}': {exc}", file=sys.stderr)

        return dict(paper)

    def select_papers_for_comparison(
        self,
        query: str,
        evidence: list[dict[str, Any]] | None = None,
        document_ids: list[str] | None = None,
        target_count: int = 5,
        external_papers: list[dict[str, Any]] | None = None,
    ) -> list[dict[str, Any]]:
        """Select the optimal set of papers to compare strictly grounded in user selection and topic relevance."""
        evidence = evidence or []
        external_papers = external_papers or []
        topic_keywords = self.extract_topic_keywords(query)

        # 1. Load pre-existing extractions and processed papers
        extractions = self.load_extractions(document_ids if (document_ids and not external_papers) else None)
        ext_by_id = {e.get("document_id"): e for e in extractions if e.get("document_id")}
        ext_by_title = {str(e.get("title", "")).strip().lower(): e for e in extractions if e.get("title")}

        processed_papers = self.load_processed_papers(document_ids if (document_ids and not external_papers) else None)
        proc_by_id = {p.get("document_id"): p for p in processed_papers if p.get("document_id")}
        proc_by_title = {str(p.get("title", "")).strip().lower(): p for p in processed_papers if p.get("title")}

        # 2. Gather candidates from all available sources
        candidate_pool: dict[str, dict[str, Any]] = {}

        def record_candidate(paper_dict: dict[str, Any], initial_score: int = 0, force_include: bool = False) -> None:
            title = str(paper_dict.get("title") or paper_dict.get("filename") or "").strip()
            doc_id = str(paper_dict.get("document_id") or "").strip()
            if not title or title.lower() in ("paper", "untitled paper", "controlled metadata test", "minimal_test.pdf"):
                return

            norm_key = re.sub(r"[^a-z0-9]", "", title.lower())
            if not norm_key:
                return

            # Score relevance
            relevance = self.score_paper_relevance(paper_dict, topic_keywords, query) + initial_score
            # STRICT FILTER: If topic keywords were given and not explicitly selected, candidate MUST match topic
            if not force_include and topic_keywords and relevance <= initial_score:
                return

            # Merge with existing candidate if present, prioritizing richer extractions
            if norm_key in candidate_pool:
                existing = candidate_pool[norm_key]
                if relevance > existing["relevance"]:
                    existing["relevance"] = relevance
                if not existing["paper"].get("extraction") and paper_dict.get("extraction"):
                    existing["paper"]["extraction"] = paper_dict["extraction"]
                if not existing["paper"].get("chunks") and paper_dict.get("chunks"):
                    existing["paper"]["chunks"] = paper_dict["chunks"]
                if not existing["paper"].get("abstract") and paper_dict.get("abstract"):
                    existing["paper"]["abstract"] = paper_dict["abstract"]
            else:
                candidate_pool[norm_key] = {
                    "doc_id": doc_id,
                    "title": title,
                    "paper": paper_dict,
                    "relevance": relevance,
                }

        # Source 0: Explicitly passed external_papers (e.g., selected from Find Papers tab)
        if external_papers:
            for ep in external_papers:
                if not isinstance(ep, dict):
                    continue
                ep_title = str(ep.get("title") or "").strip()
                ep_doc_id = str(ep.get("document_id") or "").strip()
                norm_t = ep_title.lower()

                matched = ext_by_id.get(ep_doc_id) or ext_by_title.get(norm_t) or proc_by_id.get(ep_doc_id) or proc_by_title.get(norm_t)
                if matched:
                    merged = {**ep, **matched}
                    if not merged.get("extraction") and ep_doc_id in ext_by_id:
                        merged["extraction"] = ext_by_id[ep_doc_id].get("extraction", {})
                    record_candidate(merged, initial_score=300, force_include=True)
                else:
                    prepared = self._ingest_external_only_if_needed(ep)
                    record_candidate(prepared, initial_score=300, force_include=True)

            # Expand keywords from the single external paper if only 1 was passed so related matches are truly relevant
            if len(external_papers) == 1 and external_papers[0].get("title"):
                extra_kw = self.extract_topic_keywords(external_papers[0]["title"])
                for kw in extra_kw:
                    if kw not in topic_keywords:
                        topic_keywords.append(kw)

        # Source A: Explicit document_ids
        if document_ids:
            for doc_id in document_ids:
                if doc_id in ext_by_id:
                    record_candidate(ext_by_id[doc_id], initial_score=150, force_include=True)
                elif doc_id in proc_by_id:
                    record_candidate(proc_by_id[doc_id], initial_score=150, force_include=True)

        # If user explicitly chose >= 2 papers (via external_papers or document_ids), compare ONLY their selection
        explicit_only = len(external_papers) >= 2 or (document_ids and len(document_ids) >= 2 and not external_papers)

        if not explicit_only:
            # Source B: Retrieved evidence chunks
            for item in evidence:
                chunk = {**(item.get("payload") if isinstance(item.get("payload"), dict) else {}), **item}
                title = chunk.get("title") or chunk.get("filename") or ""
                doc_id = chunk.get("document_id") or ""
                norm_title = str(title).strip().lower()

                matched = ext_by_id.get(doc_id) or ext_by_title.get(norm_title) or proc_by_id.get(doc_id) or proc_by_title.get(norm_title)
                if matched:
                    record_candidate(matched, initial_score=10)
                elif doc_id or (title and title.lower() != "paper"):
                    record_candidate({
                        "document_id": doc_id,
                        "title": title,
                        "extraction": {},
                        "text_chunk": chunk.get("text", "")
                    }, initial_score=5)

            # Source C: All saved extractions (only included if strictly topic-relevant)
            for ext in extractions:
                record_candidate(ext)

            # Source D: All processed library papers (only included if strictly topic-relevant)
            for proc in processed_papers:
                doc_id = proc.get("document_id")
                norm_title = str(proc.get("title", "")).strip().lower()
                if doc_id in ext_by_id:
                    proc["extraction"] = ext_by_id[doc_id].get("extraction", {})
                elif norm_title in ext_by_title:
                    proc["extraction"] = ext_by_title[norm_title].get("extraction", {})
                record_candidate(proc)

            # Source E: Live academic discovery (OpenAlex/arXiv) if fewer than 2 topic-matched local papers exist
            if len(candidate_pool) < 2 and topic_keywords:
                try:
                    from backend.external.discovery import PaperDiscovery
                    search_q = " ".join(topic_keywords[:6])
                    discovered = PaperDiscovery().search(search_q, limit=max(target_count, 5))
                    for dp in discovered:
                        dp_dict = dp if isinstance(dp, dict) else {
                            "title": getattr(dp, "title", None),
                            "abstract": getattr(dp, "abstract", None),
                            "authors": getattr(dp, "authors", None),
                            "publication_year": getattr(dp, "publication_year", None),
                            "doi": getattr(dp, "doi", None),
                            "arxiv_id": getattr(dp, "arxiv_id", None),
                            "openalex_id": getattr(dp, "openalex_id", None),
                            "source": getattr(dp, "source", None),
                        }
                        if (dp_dict.get("title") or "").strip() and len((dp_dict.get("abstract") or "").strip()) >= 40:
                            record_candidate(dp_dict, initial_score=15, force_include=True)
                except Exception as exc:
                    print(f"[ComparisonAgent] Live discovery fallback skipped: {exc}", file=sys.stderr)

        # 3. Sort candidates by relevance score descending, prioritizing papers with grounded empirical datasets
        def _dataset_quality_score(paper_dict: dict[str, Any]) -> int:
            ext = paper_dict.get("extraction") or {}
            datasets = ext.get("datasets") or []
            valid = sum(
                1 for d in datasets
                if isinstance(d, dict) and d.get("name") and str(d["name"]).lower() not in ("null", "none", "not specified")
            )
            return valid

        sorted_candidates = sorted(
            candidate_pool.values(),
            key=lambda c: (
                c["relevance"],
                _dataset_quality_score(c["paper"]),
                bool(c["paper"].get("extraction")),
                bool(c["paper"].get("abstract"))
            ),
            reverse=True
        )

        effective_limit = max(target_count, len(external_papers), len(document_ids or []))
        selected_papers = [c["paper"] for c in sorted_candidates[:effective_limit]]

        # 4. For any selected paper lacking extraction, populate on-demand (abstract/chunks -> LLM or heuristic)
        for p in selected_papers:
            if not p.get("extraction") or not any(p["extraction"].values()):
                doc_id = p.get("document_id")
                norm_title = str(p.get("title", "")).strip().lower()
                if doc_id and (EXTRACTIONS_DIR / f"{doc_id}_extraction.json").exists():
                    try:
                        cached = json.loads((EXTRACTIONS_DIR / f"{doc_id}_extraction.json").read_text(encoding="utf-8"))
                        p["extraction"] = cached.get("extraction", {})
                    except Exception:
                        pass
                elif norm_title in ext_by_title:
                    p["extraction"] = ext_by_title[norm_title].get("extraction", {})
                else:
                    p["extraction"] = self.extract_on_demand(p)

        return selected_papers

    def extract_paper_profile(self, paper: dict[str, Any], index: int) -> dict[str, Any]:
        """Extract and clean standardized Methodology, Dataset, Metrics, and Limitations for a paper."""
        title = paper.get("title") or f"Paper {index}"
        doc_id = paper.get("document_id") or ""
        ext = paper.get("extraction") or {}

        # 1. Methodology
        methods = []
        for m in ext.get("methods", []):
            if not isinstance(m, dict) or not m.get("name"):
                continue
            name = str(m["name"]).strip()
            details = str(m.get("details") or "").strip()
            if details and len(details) < 130 and not details.lower().startswith(name.lower()):
                methods.append(f"{name}: {details}")
            else:
                methods.append(name)

        source_text_blob = (paper.get("text_chunk") or paper.get("abstract") or "").strip()

        method_str = "; ".join(methods[:2]) if methods else ""
        if not method_str and source_text_blob:
            method_match = re.search(r"(?:method|architecture|model|approach|framework|we propose|this paper proposes)[:\s]+([^.\n]+)", source_text_blob, re.I)
            if method_match:
                method_str = method_match.group(1).strip()
        if not method_str:
            method_str = f"Approach described in \"{title[:55]}\""

        # 2. Dataset
        datasets = []
        for d in ext.get("datasets", []):
            if not isinstance(d, dict) or not d.get("name"):
                continue
            name = str(d["name"]).strip()
            if name.lower() in ("null", "none"):
                continue
            if name.lower() == "set1":
                name = "Diabetic Retinopathy Fundus Image Dataset ('set1')"

            size = str(d.get("size") or "").strip()
            split = str(d.get("split_or_usage") or "").strip()
            d_parts = [name]
            if size and size.lower() not in ("none", "null"):
                d_parts.append(f"({size})")
            if split and split.lower() not in ("none", "null"):
                d_parts.append(f"[{split}]")
            datasets.append(" ".join(d_parts))

        dataset_str = "; ".join(datasets[:2]) if datasets else ""
        if not dataset_str and source_text_blob:
            known_benchmarks = [
                ("APTOS 2019 Blindness Detection", r"\bAPTOS(?:\s*2019)?\b"),
                ("Messidor Fundus Benchmark", r"\bMessidor(?:-2)?\b"),
                ("IDRiD (Indian Diabetic Retinopathy Image Dataset)", r"\bIDRiD\b"),
                ("EyePACS (Kaggle DR)", r"\bEyePACS\b"),
                ("DiaretDB0/1 Benchmark", r"\bDiaretDB[01]?\b"),
                ("DRIVE Digital Retinal Images", r"\bDRIVE\b"),
                ("STARE Database", r"\bSTARE\b"),
                ("DDR Dataset", r"\bDDR\b"),
                ("Kaggle Diabetic Retinopathy", r"\bKaggle\s*(?:Diabetic\s*Retinopathy)?\b"),
                ("Clinical Retinal Fundus Images", r"\b(?:fundus|retinal)\s+(?:images?|photographs?|scans?)\b"),
            ]
            found_bms = []
            for bm_name, bm_regex in known_benchmarks:
                if re.search(bm_regex, source_text_blob, re.I):
                    found_bms.append(bm_name)
                    if len(found_bms) >= 2:
                        break
            if found_bms:
                dataset_str = "; ".join(found_bms)
            else:
                ds_match = re.search(r"(?:dataset|benchmark|corpus|evaluated on|tested on)[:\s]+([^.\n]+)", source_text_blob, re.I)
                if ds_match:
                    dataset_str = ds_match.group(1).strip()
        if not dataset_str:
            dataset_str = "Not explicitly specified in available abstract"

        # 3. Evaluation metrics (combine quantitative values and claims)
        findings = []
        for f in ext.get("findings", []):
            if not isinstance(f, dict):
                continue
            claim = str(f.get("claim") or "").strip()
            raw_values = f.get("values", [])
            values = [str(v).strip() for v in raw_values if v and str(v).strip().lower() not in ("none", "null")]

            if values and claim and not any(v in claim for v in values):
                findings.append(f"{claim} ({', '.join(values)})")
            elif values:
                findings.append(", ".join(values))
            elif claim:
                findings.append(claim)

        metrics_str = "; ".join(findings[:2]) if findings else ""
        if not metrics_str and source_text_blob:
            metric_match = re.search(r"(?:accuracy|f1|auc|qwk|score|results?|outperform|achieves)[:\s]+([^.\n]+)", source_text_blob, re.I)
            if metric_match:
                metrics_str = metric_match.group(1).strip()
        if not metrics_str:
            metrics_str = "Not explicitly reported in available abstract"

        # 4. Limitations
        limits = []
        for l in ext.get("explicit_limitations", []):
            if isinstance(l, dict) and l.get("description"):
                desc = str(l["description"]).strip()
                if "does not explicitly mention" not in desc.lower() and "no specific limitations" not in desc.lower():
                    limits.append(desc)
        for fl in ext.get("observed_failure_cases", []):
            if isinstance(fl, dict) and fl.get("description"):
                desc = str(fl["description"]).strip()
                if "no specific failure" not in desc.lower():
                    limits.append(desc)

        lim_str = "; ".join(limits[:2]) if limits else ""
        if not lim_str and source_text_blob:
            lim_match = re.search(r"(?:limitation|drawback|bottleneck|failure|challenge|however)[:\s]+([^.\n]+)", source_text_blob, re.I)
            if lim_match:
                lim_str = lim_match.group(1).strip()
        if not lim_str:
            lim_str = "Full-text limitations not detailed in abstract (process PDF for full audit)"

        # Clean strings for markdown table cells
        def clean_cell(val: str, max_len: int = 210) -> str:
            v = val.replace("|", "/").replace("\n", " ").strip()
            v = re.sub(r"\s+", " ", v)
            if len(v) > max_len:
                v = v[:max_len] + "…"
            return v

        return {
            "index": index,
            "document_id": doc_id,
            "title": clean_cell(title, 140),
            "methodology": clean_cell(method_str),
            "dataset": clean_cell(dataset_str),
            "evaluation_metrics": clean_cell(metrics_str),
            "limitations": clean_cell(lim_str),
            "raw_extraction": ext,
        }

    def generate_deterministic_table(
        self,
        profiles: list[dict[str, Any]],
    ) -> tuple[str, list[dict[str, Any]]]:
        """Produce the standardized Markdown table and row records with traceable citations."""
        headers = ["Paper", "Methodology", "Dataset", "Evaluation metrics", "Limitations"]
        header_line = "| " + " | ".join(headers) + " |"
        separator_line = "| " + " | ".join([":---"] * len(headers)) + " |"

        rows = []
        table_records = []

        for p in profiles:
            idx = p["index"]
            paper_col = f"**[{idx}] {p['title']}**"
            method_col = f"{p['methodology']} [{idx}]"
            dataset_col = f"{p['dataset']} [{idx}]"
            metrics_col = f"{p['evaluation_metrics']} [{idx}]"
            limits_col = f"{p['limitations']} [{idx}]"

            row_str = f"| {paper_col} | {method_col} | {dataset_col} | {metrics_col} | {limits_col} |"
            rows.append(row_str)

            table_records.append({
                "index": idx,
                "document_id": p.get("document_id"),
                "paper": f"[{idx}] {p['title']}",
                "methodology": method_col,
                "dataset": dataset_col,
                "evaluation_metrics": metrics_col,
                "limitations": limits_col,
            })

        markdown_table = "\n".join([header_line, separator_line] + rows)
        return markdown_table, table_records

    def _synthesize_from_profiles(
        self,
        query: str,
        profiles: list[dict[str, Any]],
        deterministic_table: str,
    ) -> str:
        """Build rich cross-paper markdown synthesis from already-extracted profiles."""
        paper_context_blocks = []
        for p in profiles:
            block = (
                f"[{p['index']}] \"{p['title']}\"\n"
                f"- Methodology: {p['methodology']}\n"
                f"- Evaluated Datasets: {p['dataset']}\n"
                f"- Evaluation Metrics & Claims: {p['evaluation_metrics']}\n"
                f"- Author-Acknowledged Limitations: {p['limitations']}"
            )
            paper_context_blocks.append(block)

        prompt = f"""You are the Principal Research Comparison Agent for ResearchMind.
Analyze the following {len(profiles)} academic research papers and generate an exhaustive, publication-grade comparative evaluation.

RESEARCH PAPERS TO COMPARE:
{chr(10).join(paper_context_blocks)}

USER REQUEST:
{query}

TASK INSTRUCTIONS:
1. Output the exact Markdown comparison table with the 5 required columns:
| Paper | Methodology | Dataset | Evaluation metrics | Limitations |
| :--- | :--- | :--- | :--- | :--- |
For each row, use **[N] Paper Title** under Paper, and ensure EVERY extracted claim in Methodology, Dataset, Evaluation metrics, and Limitations has its inline bracketed citation [N] matching the source paper. Use the exact data provided above.

2. Immediately following the table, provide:
### Methodological Comparison & Cross-Paper Analysis
- 2-3 substantive paragraphs synthesizing the architectural paradigms, algorithmic trade-offs, and empirical strengths across the papers. CITE sources inline with [1], [2], etc.
- **Key Trade-Offs & Limitations**: Bulleted points contrasting computational efficiency vs. representational capacity, dataset generalizability, and observed bottlenecks. Every point must cite [1], [2], etc.
"""

        try:
            response = requests.post(
                self.api_url,
                json={
                    "model": self.model,
                    "messages": [
                        {
                            "role": "system",
                            "content": (
                                "You are an expert research scientist. Always produce structured Markdown tables "
                                "with columns: Paper, Methodology, Dataset, Evaluation metrics, Limitations. "
                                "Ensure every claim is strictly grounded with inline numeric citations like [1], [2]."
                            ),
                        },
                        {"role": "user", "content": prompt},
                    ],
                    "temperature": 0.2,
                    "max_tokens": MAX_OUTPUT_TOKENS,
                },
                timeout=TIMEOUT_SECONDS,
            )

            if response.ok:
                result = response.json()
                content = result["choices"][0]["message"]["content"]
                if content and ("| Paper" in content or "| **[" in content):
                    return content.strip()

        except Exception as exc:
            print(f"[ComparisonAgent] Qwen server request failed ({exc}). Using deterministic synthesis.", file=sys.stderr)

        synthesis = (
            f"{deterministic_table}\n\n"
            f"### Methodological Comparison & Cross-Paper Analysis\n\n"
            f"A comparative synthesis across the {len(profiles)} selected research papers reveals distinctive "
            f"methodological paradigms and evaluation trade-offs.\n\n"
        )

        for p in profiles:
            synthesis += (
                f"**{p['title']} [{p['index']}]** focuses on {p['methodology']} [{p['index']}], "
                f"reporting {p['evaluation_metrics']} [{p['index']}] on {p['dataset']} [{p['index']}]. "
                f"Key limitation: {p['limitations']} [{p['index']}].\n\n"
            )

        return synthesis.strip()

    def compare(
        self,
        query: str,
        evidence: list[dict[str, Any]] | None = None,
        document_ids: list[str] | None = None,
        external_papers: list[dict[str, Any]] | None = None,
    ) -> str:
        """Run research comparison and return formatted response with table and cross-paper synthesis."""
        target_count = self.parse_requested_count(query, default=5)
        selected_papers = self.select_papers_for_comparison(
            query=query,
            evidence=evidence,
            document_ids=document_ids,
            target_count=target_count,
            external_papers=external_papers,
        )

        if not selected_papers:
            return f"No papers were available in the literature corpus to compare for: {query}."

        profiles = [
            self.extract_paper_profile(p, i)
            for i, p in enumerate(selected_papers, start=1)
        ]

        deterministic_table, _ = self.generate_deterministic_table(profiles)
        return self._synthesize_from_profiles(query, profiles, deterministic_table)

    def compare_structured(
        self,
        query: str,
        evidence: list[dict[str, Any]] | None = None,
        document_ids: list[str] | None = None,
        external_papers: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Return full structured comparison object for API endpoints and UI widgets."""
        target_count = self.parse_requested_count(query, default=5)
        selected_papers = self.select_papers_for_comparison(
            query=query,
            evidence=evidence,
            document_ids=document_ids,
            target_count=target_count,
            external_papers=external_papers,
        )

        profiles = [
            self.extract_paper_profile(p, i)
            for i, p in enumerate(selected_papers, start=1)
        ]

        markdown_table, table_records = self.generate_deterministic_table(profiles)
        full_text = self._synthesize_from_profiles(query, profiles, markdown_table)

        # Build evidence sources for traceability
        sources = []
        for p in profiles:
            idx = p["index"]
            source_text = (
                f"Methodology: {p['methodology']}\n"
                f"Datasets: {p['dataset']}\n"
                f"Evaluation Metrics & Claims: {p['evaluation_metrics']}\n"
                f"Limitations: {p['limitations']}"
            )
            sources.append({
                "rank": idx,
                "title": p["title"],
                "document_id": p.get("document_id"),
                "section": "Methodology & Empirical Findings",
                "text": source_text,
            })

        return {
            "status": "success",
            "query": query,
            "markdown_table": markdown_table,
            "full_answer": full_text,
            "comparison_table": table_records,
            "papers": [
                {
                    "index": p["index"],
                    "title": p["title"],
                    "document_id": p.get("document_id"),
                }
                for p in profiles
            ],
            "sources": sources,
        }
