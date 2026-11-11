"""Citation Manager for ResearchMind Manuscript Studio.

Ensures every citation in the academic draft is strictly grounded in a stored,
verifiable source record (from local Qdrant/processed papers or OpenAlex/arXiv).
Prevents hallucinated or fabricated citations.
"""

from __future__ import annotations

import re
from typing import Any

from backend.manuscript.journal_formatter import format_reference_entry


class CitationManager:
    """Manages ground-truth bibliographic sources and in-text citation resolution."""

    def __init__(self, sources: list[dict[str, Any]] | None = None):
        # sources is a list of dicts: {index, document_id, title, authors, year, doi, journal, url, snippet}
        self.sources: list[dict[str, Any]] = []
        self._doc_id_to_index: dict[str, int] = {}
        self._title_to_index: dict[str, int] = {}

        if sources:
            for s in sources:
                self.register_source(s)

    def register_source(self, source: dict[str, Any]) -> int:
        """Register a verified academic source and assign a stable numeric index."""
        doc_id = str(source.get("document_id") or "").strip()
        title = str(source.get("title") or "").strip()
        norm_title = re.sub(r"[^a-z0-9]", "", title.lower())

        # Check if already registered
        if doc_id and doc_id in self._doc_id_to_index:
            return self._doc_id_to_index[doc_id]
        if norm_title and norm_title in self._title_to_index:
            return self._title_to_index[norm_title]

        new_index = len(self.sources) + 1

        record = {
            "index": new_index,
            "document_id": doc_id or f"ref_{new_index}",
            "title": title or f"Reference [{new_index}]",
            "authors": source.get("authors") or [],
            "publication_year": source.get("publication_year") or source.get("year") or "n.d.",
            "doi": source.get("doi") or "",
            "journal": source.get("journal") or source.get("venue") or "",
            "source_url": source.get("source_url") or source.get("url") or "",
            "snippet": (source.get("snippet") or source.get("text") or "")[:800],
        }

        self.sources.append(record)
        if doc_id:
            self._doc_id_to_index[doc_id] = new_index
        if norm_title:
            self._title_to_index[norm_title] = new_index

        return new_index

    def get_by_index(self, index: int) -> dict[str, Any] | None:
        """Get source record by 1-based numeric index."""
        if 1 <= index <= len(self.sources):
            return self.sources[index - 1]
        return None

    def get_all_sources(self) -> list[dict[str, Any]]:
        """Return all registered bibliographic sources."""
        return list(self.sources)

    def extract_cited_indices(self, text: str) -> list[int]:
        """Extract all bracketed numeric citations (e.g. [1], [2], [1-3]) from text."""
        if not text:
            return []

        cited = set()
        # Find single [N]
        for match in re.finditer(r"\[(\d+)\]", text):
            cited.add(int(match.group(1)))

        # Find ranges like [1-3] or [1–3]
        for match in re.finditer(r"\[(\d+)\s*[-–—]\s*(\d+)\]", text):
            start = int(match.group(1))
            end = int(match.group(2))
            if start <= end and end - start < 20:
                for idx in range(start, end + 1):
                    cited.add(idx)

        # Find comma lists like [1, 2, 4]
        for match in re.finditer(r"\[(\d+(?:\s*,\s*\d+)+)\]", text):
            for part in match.group(1).split(","):
                part = part.strip()
                if part.isdigit():
                    cited.add(int(part))

        return sorted(cited)

    def verify_section_citations(self, text: str) -> dict[str, Any]:
        """Verify that every in-text citation in the section corresponds to a registered source."""
        cited_indices = self.extract_cited_indices(text)
        max_registered = len(self.sources)

        valid = []
        invalid = []

        for idx in cited_indices:
            src = self.get_by_index(idx)
            if src:
                valid.append({"index": idx, "title": src["title"], "doi": src.get("doi")})
            else:
                invalid.append(idx)

        is_consistent = len(invalid) == 0

        return {
            "is_consistent": is_consistent,
            "cited_count": len(cited_indices),
            "valid_citations": valid,
            "unregistered_citations": invalid,
            "warning": (
                f"Section references unregistered citations {invalid} that lack supporting paper records."
                if invalid else None
            ),
        }

    def render_references_section(self, style: str = "ieee") -> str:
        """Render the complete References section formatted according to publisher style."""
        if not self.sources:
            return "No bibliographic citations have been registered yet for this manuscript."

        entries = [
            format_reference_entry(src, i, style=style)
            for i, src in enumerate(self.sources, start=1)
        ]
        return "\n\n".join(entries)

    def to_dict_list(self) -> list[dict[str, Any]]:
        """Serialize registered sources for JSON persistence."""
        return list(self.sources)
