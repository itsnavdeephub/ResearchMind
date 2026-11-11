"""Evidence Collector for ResearchMind Manuscript Studio.

Retrieves grounded literature evidence from the existing ResearchMind RAG pipeline
(Qdrant, BGE-M3, BM25, RRF, BGE Reranker) and local processed library papers.
Connects retrieved evidence to CitationManager to guarantee traceable, verified citations.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

from backend.manuscript.citation_manager import CitationManager

PROJECT_ROOT = Path(__file__).resolve().parents[2]
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
EXTRACTIONS_DIR = PROJECT_ROOT / "data" / "extractions"


class EvidenceCollector:
    """Collects and organizes academic evidence for section drafting."""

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

    def collect_for_section(
        self,
        profile: dict[str, Any],
        section_title: str,
        citation_manager: CitationManager,
        final_k: int = 4,
    ) -> tuple[list[dict[str, Any]], str]:
        """Retrieve evidence chunks for the section and register sources in CitationManager."""
        query = self.build_section_query(profile, section_title)
        raw_chunks: list[dict[str, Any]] = []

        # 1. Try hybrid retrieval via ResearchRetriever
        try:
            from backend.retrieval.rag_retriever import ResearchRetriever
            retriever = ResearchRetriever()
            try:
                raw_chunks = retriever.search(query=query, candidate_k=20, final_k=final_k)
            finally:
                try:
                    retriever.close()
                except Exception:
                    pass
        except Exception as exc:
            print(f"[EvidenceCollector] ResearchRetriever warning ({exc}). Checking local corpus.", file=sys.stderr)

        # 2. Fallback / supplement from processed papers if needed
        if len(raw_chunks) < 2 and PROCESSED_DIR.exists():
            topic_terms = [
                w.lower() for w in re.findall(r"[a-zA-Z0-9_-]+", query)
                if len(w) > 3 and w.lower() not in {"papers", "paper", "method", "using", "approach"}
            ]
            for p_file in list(PROCESSED_DIR.glob("*.json"))[:40]:
                try:
                    p_data = json.loads(p_file.read_text(encoding="utf-8"))
                    p_title = p_data.get("title") or ""
                    p_abstract = p_data.get("abstract") or ""
                    matches = sum(1 for term in topic_terms if term in p_title.lower() or term in p_abstract.lower())
                    if matches >= 2:
                        raw_chunks.append({
                            "title": p_title,
                            "document_id": p_data.get("document_id") or p_file.stem,
                            "text": p_abstract or (p_data.get("chunks", [{}])[0].get("text", "")),
                            "doi": p_data.get("doi"),
                            "publication_year": p_data.get("publication_year"),
                            "journal": p_data.get("journal") or p_data.get("source"),
                        })
                    if len(raw_chunks) >= final_k:
                        break
                except Exception:
                    continue

        if not raw_chunks:
            return [], ""

        # 3. Deduplicate by title & register each source in CitationManager
        evidence_items = []
        seen_titles = set()

        for chunk in raw_chunks:
            title = chunk.get("title") or chunk.get("filename") or "Academic Source"
            norm_title = re.sub(r"[^a-z0-9]", "", title.lower())
            if not norm_title or norm_title in seen_titles:
                continue
            seen_titles.add(norm_title)

            # Register in citation manager
            index = citation_manager.register_source(chunk)
            registered_src = citation_manager.get_by_index(index)

            snippet = str(chunk.get("text") or chunk.get("snippet") or "").strip()
            clean_snippet = re.sub(r"\s+", " ", snippet)[:600]

            item = {
                "citation_index": index,
                "document_id": registered_src.get("document_id") if registered_src else chunk.get("document_id"),
                "title": title,
                "authors": registered_src.get("authors") if registered_src else chunk.get("authors", []),
                "publication_year": registered_src.get("publication_year") if registered_src else chunk.get("publication_year", "n.d."),
                "doi": registered_src.get("doi") if registered_src else chunk.get("doi"),
                "snippet": clean_snippet,
            }
            evidence_items.append(item)

        # 4. Format prompt block for LLM context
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
                f"[{it['citation_index']}] \"{it['title']}\"{authors_repr}{year_repr}{doi_repr}\n"
                f"Key Evidence / Findings: {it['snippet']}"
            )

        evidence_prompt_text = "\n\n".join(prompt_lines)
        return evidence_items, evidence_prompt_text
