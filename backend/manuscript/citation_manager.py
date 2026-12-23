"""Citation Manager for ResearchMind Manuscript Studio.

Ensures every citation in the academic draft is strictly grounded in a stored,
verifiable source record (from local Qdrant/processed papers or OpenAlex/arXiv).
Prevents hallucinated or fabricated citations.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

from backend.manuscript.journal_formatter import format_reference_entry


class CitationManager:
    """Manages ground-truth bibliographic sources and in-text citation resolution."""

    def __init__(self, sources: list[dict[str, Any]] | dict[str, Any] | None = None):
        self.sources: list[dict[str, Any]] = []
        self._doc_id_to_index: dict[str, int] = {}
        self._title_to_index: dict[str, int] = {}

        # Traceability & Verification linkages
        self.claim_citations: dict[str, list[int]] = {}
        self.verification_reports: dict[str, dict[str, Any]] = {}
        self.reference_verifications: dict[int, dict[str, Any]] = {}
        self.approvals: dict[int, dict[str, Any]] = {}

        if isinstance(sources, dict):
            src_list = sources.get("sources", [])
            for s in src_list:
                self.register_source(s)
            self.claim_citations = sources.get("claim_citations", {})
            self.verification_reports = sources.get("verification_reports", {})
            raw_ref_verif = sources.get("reference_verifications", {})
            self.reference_verifications = {int(k): v for k, v in raw_ref_verif.items()}
            raw_approvals = sources.get("approvals", {})
            self.approvals = {int(k): v for k, v in raw_approvals.items()}
        elif isinstance(sources, list):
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

    def link_claim_citations(self, claim_id: str, citation_indices: list[int]) -> None:
        """Associate a manuscript claim with one or more citation indices."""
        valid_indices = [idx for idx in citation_indices if self.get_by_index(idx) is not None]
        self.claim_citations[claim_id] = sorted(list(set(valid_indices)))

    def attach_claim_verification(self, claim_id: str, report: dict[str, Any]) -> None:
        """Store verification record for a claim and record citation linkages."""
        self.verification_reports[claim_id] = report
        cited_indices = report.get("cited_indices", [])
        if cited_indices:
            self.link_claim_citations(claim_id, cited_indices)

    def get_claim_verification(self, claim_id: str) -> dict[str, Any] | None:
        """Retrieve verification record for a claim."""
        return self.verification_reports.get(claim_id)

    def attach_reference_verification(self, citation_index: int, authenticity_report: dict[str, Any]) -> None:
        """Store authenticity verification record for a bibliographic reference."""
        self.reference_verifications[int(citation_index)] = authenticity_report

    def get_reference_verification(self, citation_index: int) -> dict[str, Any] | None:
        """Get authenticity report for a bibliographic reference index."""
        return self.reference_verifications.get(int(citation_index))

    def approve_citation(
        self,
        citation_index: int,
        approved_by: str = "researcher",
        note: str = "",
    ) -> dict[str, Any]:
        """Record explicit researcher approval for a citation."""
        idx = int(citation_index)
        src = self.get_by_index(idx)
        if not src:
            raise ValueError(f"Citation index [{idx}] does not exist.")

        approval_rec = {
            "index": idx,
            "approved": True,
            "approved_by": approved_by,
            "approved_at": datetime.now(timezone.utc).isoformat(),
            "note": note,
        }
        self.approvals[idx] = approval_rec
        return approval_rec

    def is_citation_approved(self, citation_index: int) -> bool:
        """Check whether a citation has received explicit researcher approval."""
        idx = int(citation_index)
        return self.approvals.get(idx, {}).get("approved", False) is True

    def get_citation_audit(self, citation_index: int) -> dict[str, Any] | None:
        """Retrieve full audit trace for a citation index."""
        idx = int(citation_index)
        src = self.get_by_index(idx)
        if not src:
            return None

        # Find all claims citing this index
        linked_claims = [
            cid for cid, c_indices in self.claim_citations.items()
            if idx in c_indices
        ]
        claim_verdicts = [
            {
                "claim_id": cid,
                "verdict": self.verification_reports.get(cid, {}).get("verdict", "UNVERIFIED"),
                "confidence": self.verification_reports.get(cid, {}).get("confidence", 0.0),
                "claim_text": self.verification_reports.get(cid, {}).get("claim_text", ""),
            }
            for cid in linked_claims
        ]

        return {
            "index": idx,
            "source": src,
            "authenticity": self.get_reference_verification(idx),
            "approved": self.is_citation_approved(idx),
            "approval_details": self.approvals.get(idx),
            "linked_claims": linked_claims,
            "claim_verdicts": claim_verdicts,
        }

    def get_full_verification_report(self) -> dict[str, Any]:
        """Generate comprehensive verification and audit report across citations and claims."""
        sources_audit = [self.get_citation_audit(s["index"]) for s in self.sources]
        total_sources = len(self.sources)
        authentic_count = sum(
            1 for s in sources_audit
            if s and s.get("authenticity", {}).get("authentic") is True
        )
        approved_count = sum(1 for s in sources_audit if s and s.get("approved") is True)

        verdict_counts: dict[str, int] = {}
        for rep in self.verification_reports.values():
            v = str(rep.get("verdict", "UNRESOLVED")).upper()
            verdict_counts[v] = verdict_counts.get(v, 0) + 1

        return {
            "total_citations": total_sources,
            "authentic_references": authentic_count,
            "unverified_references": total_sources - authentic_count,
            "approved_citations": approved_count,
            "pending_approvals": total_sources - approved_count,
            "total_claims_verified": len(self.verification_reports),
            "verdict_breakdown": verdict_counts,
            "citations_audit": sources_audit,
            "claims_verification": list(self.verification_reports.values()),
        }

    def to_dict(self) -> dict[str, Any]:
        """Serialize complete state including linkages and verification records."""
        return {
            "sources": list(self.sources),
            "claim_citations": dict(self.claim_citations),
            "verification_reports": dict(self.verification_reports),
            "reference_verifications": {str(k): v for k, v in self.reference_verifications.items()},
            "approvals": {str(k): v for k, v in self.approvals.items()},
        }

    @classmethod
    def load_from_manuscript(cls, manuscript: dict[str, Any]) -> CitationManager:
        """Construct CitationManager from manuscript dictionary, restoring all verification states."""
        raw_cits = manuscript.get("citations") or []
        mgr = cls(raw_cits)

        if "claim_citations" in manuscript and isinstance(manuscript["claim_citations"], dict):
            mgr.claim_citations.update(manuscript["claim_citations"])
        if "verification_reports" in manuscript and isinstance(manuscript["verification_reports"], dict):
            mgr.verification_reports.update(manuscript["verification_reports"])
        if "reference_verifications" in manuscript and isinstance(manuscript["reference_verifications"], dict):
            for k, v in manuscript["reference_verifications"].items():
                try:
                    mgr.reference_verifications[int(k)] = v
                except (ValueError, TypeError):
                    pass
        if "citation_approvals" in manuscript and isinstance(manuscript["citation_approvals"], dict):
            for k, v in manuscript["citation_approvals"].items():
                try:
                    mgr.approvals[int(k)] = v
                except (ValueError, TypeError):
                    pass

        return mgr

    def save_to_manuscript(self, manuscript: dict[str, Any]) -> None:
        """Persist sources and extended verification maps into manuscript dictionary."""
        manuscript["citations"] = self.to_dict_list()
        manuscript["claim_citations"] = dict(self.claim_citations)
        manuscript["verification_reports"] = dict(self.verification_reports)
        manuscript["reference_verifications"] = {str(k): v for k, v in self.reference_verifications.items()}
        manuscript["citation_approvals"] = {str(k): v for k, v in self.approvals.items()}

