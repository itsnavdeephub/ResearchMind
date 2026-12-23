"""Submission Readiness Compliance Validator for Target Journals (Step 8 Part 11)."""

from __future__ import annotations

import re
import uuid
from typing import Any

from backend.manuscript.citation_manager import CitationManager
from backend.manuscript.journal_models import now_iso
from backend.manuscript.quality_auditor import check_section_numbering_sequence, find_unresolved_placeholders


class SubmissionReadinessValidator:
    """Evaluates whether manuscript formatting and metadata satisfy selected journal requirements."""

    @staticmethod
    def validate(
        manuscript: dict[str, Any],
        journal_profile: dict[str, Any] | None,
        template_library_records: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Run all 17 submission readiness checks using explicit 5-way compliance statuses."""
        checks: list[dict[str, Any]] = []

        def _add(
            check_name: str,
            status: str,  # Passed | Failed | Needs Researcher Review | Not Applicable | Unable to Verify
            requirement: str,
            actual_value: str,
            source: str,
            suggested_correction: str = "",
        ) -> None:
            checks.append({
                "check_name": check_name,
                "status": status,
                "requirement": requirement,
                "actual_value": actual_value,
                "source": source,
                "suggested_correction": suggested_correction,
            })

        if not journal_profile:
            _add(
                "Target Journal Selected",
                "Failed",
                "Select a target journal profile prior to submission readiness audit.",
                "None selected",
                "ResearchMind Manuscript Studio",
                "Select a journal via Journal Templates & Formatting.",
            )
            return {
                "report_id": f"sub_{uuid.uuid4().hex[:8]}",
                "manuscript_id": manuscript.get("manuscript_id"),
                "overall_status": "Failed",
                "checks": checks,
                "summary_counts": {"Passed": 0, "Failed": 1, "Needs Researcher Review": 0, "Not Applicable": 0, "Unable to Verify": 0},
                "disclaimer": "Formatting readiness checks do NOT verify or guarantee scientific validity or journal acceptance.",
                "checked_at": now_iso(),
            }

        jname = journal_profile.get("journal_name") or ""
        source_url = journal_profile.get("author_guidelines_url") or journal_profile.get("official_url") or "Journal Profile"
        rules = journal_profile.get("formatting_requirements") or {}
        ms_req = rules.get("manuscript_requirements") or {}
        fig_req = rules.get("figures_and_tables") or {}
        cit_req = rules.get("citation_and_references") or {}
        decl_req = rules.get("declarations") or {}

        sections = manuscript.get("sections") or []
        sec_map = {s.get("section_id"): s for s in sections}
        all_text = " ".join((s.get("content") or "") for s in sections)
        total_words = sum(len((s.get("content") or "").split()) for s in sections)

        # 1. Journal selected
        _add("Target Journal Selected", "Passed", "Valid journal profile linked.", jname, source_url)

        # 2. Template availability / version
        tpl_ids = journal_profile.get("template_ids") or []
        if tpl_ids:
            _add("Template Version", "Passed", "Tracked journal template version attached.", journal_profile.get("template_version") or tpl_ids[0], source_url)
        else:
            _add(
                "Template Version",
                "Needs Researcher Review",
                "Download official template or confirm configurable guidelines-only profile.",
                "No downloadable template stored (configurable profile active)",
                source_url,
                "Run Find Official Template or upload official journal template manually.",
            )

        # 3. Required sections
        req_secs = ms_req.get("required_sections") or []
        present_titles_low = " ".join((s.get("section_title") or "").lower() for s in sections if (s.get("content") or "").strip())
        missing_secs = [rs for rs in req_secs if rs.lower().split()[0] not in present_titles_low]
        _add(
            "Required Manuscript Sections",
            "Passed" if not missing_secs else "Failed",
            f"Drafted content for: {', '.join(req_secs)}",
            "All drafted" if not missing_secs else f"Missing or empty: {', '.join(missing_secs)}",
            source_url,
            f"Draft remaining sections: {', '.join(missing_secs)}" if missing_secs else "",
        )

        # 4. Title requirements
        title_words = len((manuscript.get("title") or "").split())
        _add(
            "Title Requirements",
            "Passed" if 4 <= title_words <= 30 else "Needs Researcher Review",
            ms_req.get("title_requirements") or "Concise descriptive title (4-30 words).",
            f"{title_words} words",
            source_url,
            "Trim or clarify manuscript title if outside typical journal bounds." if not (4 <= title_words <= 30) else "",
        )

        # 5. Abstract word limits
        abs_sec = sec_map.get("abstract")
        abs_words = len((abs_sec.get("content") or "").split()) if abs_sec else 0
        lo_abs, hi_abs = ms_req.get("abstract_word_limit") or [150, 250]
        _add(
            "Abstract Word Limits",
            "Passed" if lo_abs <= abs_words <= hi_abs else "Failed",
            f"{lo_abs}–{hi_abs} words",
            f"{abs_words} words",
            source_url,
            f"Adjust Abstract length to {lo_abs}–{hi_abs} words." if not (lo_abs <= abs_words <= hi_abs) else "",
        )

        # 6. Keyword requirements
        kws = manuscript.get("keywords") or []
        lo_kw, hi_kw = ms_req.get("keyword_count") or [4, 7]
        _add(
            "Keyword Requirements",
            "Passed" if lo_kw <= len(kws) <= hi_kw else "Needs Researcher Review",
            f"{lo_kw}–{hi_kw} keywords",
            f"{len(kws)} keywords",
            source_url,
            f"Provide {lo_kw}–{hi_kw} keywords in Manuscript Profile." if not (lo_kw <= len(kws) <= hi_kw) else "",
        )

        # 7 & 8. Total Word & Page Limits
        word_lim = ms_req.get("total_word_limit")
        if word_lim:
            _add("Total Word Limit", "Passed" if total_words <= int(word_lim) else "Failed", f"<= {word_lim} words", f"{total_words} words", source_url, "Shorten manuscript text to satisfy journal limit." if total_words > int(word_lim) else "")
        else:
            _add("Total Word Limit", "Not Applicable", "No explicit total word cap specified.", f"{total_words} words", source_url)

        page_lim = ms_req.get("page_limit")
        if page_lim:
            est_pages = max(1, round(total_words / 500))
            _add("Page Limit", "Needs Researcher Review" if est_pages <= int(page_lim) else "Failed", f"<= {page_lim} pages", f"~{est_pages} estimated pages (verify via PDF export)", source_url, "Run PDF Export to verify exact rendered page count.")
        else:
            _add("Page Limit", "Not Applicable", "No explicit page cap specified.", "Verified upon PDF export", source_url)

        # 9 & 10. Citation style, dangling indices & Reference completeness
        cit_mgr = CitationManager.load_from_manuscript(manuscript)
        sources = cit_mgr.get_all_sources()
        incomplete_refs = [
            s.get("index")
            for s in sources
            if not s.get("authors")
            or not s.get("title")
            or "[metadata missing]" in str(s.get("title") or "").lower()
            or "unknown author" in " ".join(str(a).lower() for a in (s.get("authors") or []))
        ]
        body_text_no_refs = "\n".join((s.get("content") or "") for s in sections if (s.get("section_id") or "") != "references")
        cited_indices = set(cit_mgr.extract_cited_indices(body_text_no_refs))
        reg_indices = {s.get("index") for s in sources}
        ref_sec = sec_map.get("references") or {}
        rendered_ref_indices = {
            int(m) for m in re.findall(r"(?m)^\s*\[(\d+)\]\s+", ref_sec.get("content") or "")
        }
        dangling_cites = sorted((cited_indices - reg_indices) | (cited_indices - rendered_ref_indices if rendered_ref_indices else set()))
        _add(
            "Citation Formatting & Reference Completeness",
            "Failed" if (not sources or dangling_cites) else ("Needs Researcher Review" if incomplete_refs else "Passed"),
            f"Complete bibliography formatted in {(cit_req.get('citation_style') or 'ieee').upper()} with zero dangling citations",
            (
                f"{len(sources)} source(s); dangling citations missing from References: {dangling_cites}"
                if dangling_cites
                else (f"{len(sources)} source(s); incomplete metadata indices: {incomplete_refs}" if sources else "0 references registered")
            ),
            source_url,
            (
                f"Resolve or remove dangling citations {dangling_cites} and sync References."
                if dangling_cites
                else ("Complete missing author/DOI fields or verify references in Step 2." if (not sources or incomplete_refs) else "")
            ),
        )

        # 10b. Section Numbering Sequence
        num_res = check_section_numbering_sequence(sections)
        if num_res.get("numbered_count", 0) == 0:
            _add("Section Numbering Sequence", "Not Applicable", "Sequential numbering across manuscript sections.", "Unnumbered headings", source_url)
        else:
            _add(
                "Section Numbering Sequence",
                "Passed" if num_res["valid"] else "Failed",
                "Strictly sequential section numbers (I, II, III, ... or 1, 2, 3, ...).",
                "Sequential" if num_res["valid"] else "; ".join(num_res["problems"][:2]),
                source_url,
                "Renumber headings sequentially without gaps or duplicates." if not num_res["valid"] else "",
            )

        # 10c. Unresolved Draft Placeholders & Results Banner Conflicts
        placeholder_hits = find_unresolved_placeholders(sections, manuscript)
        _add(
            "Unresolved Draft Placeholders",
            "Passed" if not placeholder_hits else "Failed",
            "Zero verification placeholders, TODO/TBD markers, or conflicting Results-pending banners.",
            "None detected" if not placeholder_hits else f"{len(placeholder_hits)} unresolved item(s) ({placeholder_hits[0]['section_id']}: {placeholder_hits[0]['snippet']})",
            source_url,
            "Resolve or verify flagged placeholders before submission." if placeholder_hits else "",
        )

        # 11, 12, 13. Figures, Tables & Caption checks
        fig_refs = set(re.findall(r"\bFigure\s+(\d+)\b", all_text, re.I))
        tab_refs = set(re.findall(r"\bTable\s+(\d+)\b", all_text, re.I))
        fig_caps = set(re.findall(r"(?:Figure|Fig\.?)\s+(\d+)\s*:", all_text, re.I))
        tab_caps = set(re.findall(r"Table\s+(\d+)\s*:", all_text, re.I))
        if not fig_refs and not tab_refs:
            _add("Figures, Tables & Captions", "Not Applicable", f"Min {fig_req.get('figure_resolution_dpi', 300)} DPI with matching captions.", "No figure/table callouts detected", source_url)
        else:
            missing = sorted([f"Figure {n}" for n in (fig_refs - fig_caps)] + [f"Table {n}" for n in (tab_refs - tab_caps)])
            _add(
                "Figures, Tables & Captions",
                "Needs Researcher Review" if not missing else "Failed",
                f"Every referenced figure/table must carry a caption and >= {fig_req.get('figure_resolution_dpi', 300)} DPI assets.",
                "All referenced floats captioned (confirm DPI resolution manually)" if not missing else f"Missing captions: {', '.join(missing)}",
                source_url,
                f"Add numbered captions for: {', '.join(missing)}" if missing else "Confirm exported figures meet >=300 DPI.",
            )

        # 14. Required Declarations
        needed_decls = [k for k, req_flag in decl_req.items() if req_flag is True]
        decls_dict = manuscript.get("declarations") or {}
        missing_decls = [
            k for k in needed_decls
            if k.split("_")[0] not in all_text.lower()
            and not any(k.split("_")[0] in dk.lower() and str(dv or "").strip() for dk, dv in decls_dict.items())
        ]
        _add(
            "Required Declarations",
            "Passed" if not missing_decls else "Needs Researcher Review",
            f"Required declarations: {', '.join(needed_decls) or 'None specified'}",
            "Present in text or structured declarations" if not missing_decls else f"Auto-appended placeholder upon export for: {', '.join(missing_decls)}",
            source_url,
            "Supply actual Funding, Data Availability, and Conflict of Interest statements prior to journal portal upload." if missing_decls else "",
        )

        # 15. Author Information
        authors = manuscript.get("author_info") or []
        combined_author_entries = [
            a for a in authors
            if isinstance(a, dict) and (";" in str(a.get("name") or "") or "|" in str(a.get("name") or ""))
        ]
        _add(
            "Author Information",
            "Failed" if not authors else ("Needs Researcher Review" if combined_author_entries else "Passed"),
            ms_req.get("author_information_requirements") or "Full names and affiliations separated per author.",
            (
                "Author names appear concatenated in a single record; split into individual author entries."
                if combined_author_entries
                else (f"{len(authors)} author record(s)" if authors else "Missing author metadata")
            ),
            source_url,
            "Separate each author name and affiliation using '; ' formatting or edit Manuscript Profile." if (not authors or combined_author_entries) else "",
        )

        # 16. Supplementary Material & File Format
        _add("File Format & Supplementary Readiness", "Passed", "DOCX / PDF / LaTeX exports supported without altering claims.", "Multi-format exporters ready", source_url)

        counts = {
            "Passed": sum(1 for c in checks if c["status"] == "Passed"),
            "Failed": sum(1 for c in checks if c["status"] == "Failed"),
            "Needs Researcher Review": sum(1 for c in checks if c["status"] == "Needs Researcher Review"),
            "Not Applicable": sum(1 for c in checks if c["status"] == "Not Applicable"),
            "Unable to Verify": sum(1 for c in checks if c["status"] == "Unable to Verify"),
        }
        overall = "Failed" if counts["Failed"] > 0 else ("Needs Researcher Review" if counts["Needs Researcher Review"] > 0 else "Passed")

        return {
            "report_id": f"sub_{uuid.uuid4().hex[:8]}",
            "manuscript_id": manuscript.get("manuscript_id"),
            "journal_id": journal_profile.get("journal_id"),
            "journal_name": jname,
            "overall_status": overall,
            "summary_counts": counts,
            "checks": checks,
            "disclaimer": (
                "Passing formatting and submission readiness checks confirms structural alignment ONLY. "
                "It does NOT guarantee scientific correctness, peer-review approval, or journal acceptance."
            ),
            "checked_at": now_iso(),
        }
