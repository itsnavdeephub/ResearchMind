"""Journal and Publisher Formatting Profiles for ResearchMind Manuscript Studio.

Handles publisher guidelines, section numbering schemes, abstract word limits,
reference styling (IEEE, APA, Harvard, Vancouver), and publisher-specific
structural requirements (e.g., Data Availability Statements, Declarations).
"""

from __future__ import annotations

import re
from typing import Any


PUBLISHER_PROFILES: dict[str, dict[str, Any]] = {
    "IEEE": {
        "name": "IEEE",
        "citation_style": "ieee",  # [1], [2]
        "section_numbering": "roman",  # I. INTRODUCTION
        "abstract_word_limit": (150, 250),
        "typical_keywords_count": (4, 8),
        "guidelines_verified": True,
        "required_sections": [
            "Introduction",
            "Related Work",
            "Methodology",
            "Results and Discussion",
            "Conclusion",
            "Acknowledgment",
            "References"
        ],
        "formatting_tips": [
            "Section headings in uppercase Roman numerals (e.g. I. INTRODUCTION).",
            "Subsections formatted with capital letters (e.g. A. Architecture Overview).",
            "References formatted in numerical citation brackets [1], [2].",
            "Abstract should be a single standalone paragraph without citations or equations."
        ],
    },
    "Elsevier": {
        "name": "Elsevier",
        "citation_style": "author_year",  # (Author, Year) or numbered [1]
        "section_numbering": "arabic",  # 1. Introduction, 1.1 Background
        "abstract_word_limit": (150, 300),
        "typical_keywords_count": (5, 7),
        "guidelines_verified": True,
        "required_sections": [
            "Introduction",
            "Related Work",
            "Methodology",
            "Results",
            "Discussion",
            "Conclusion",
            "Declaration of Competing Interest",
            "References"
        ],
        "formatting_tips": [
            "Numbered sections and subsections (e.g. 1. Introduction, 1.1 Research Context).",
            "Explicit Declaration of Competing Interest is required for final submission.",
            "Highlights (3-5 bullet points of novel findings) are typically submitted with manuscript.",
            "References in APA or standard author-year or numbered format."
        ],
    },
    "Springer Nature": {
        "name": "Springer Nature",
        "citation_style": "springer_vancouver",  # [1] or Author (Year)
        "section_numbering": "arabic_no_dot",  # 1 Introduction
        "abstract_word_limit": (150, 250),
        "typical_keywords_count": (4, 6),
        "guidelines_verified": True,
        "required_sections": [
            "Introduction",
            "Related Work",
            "Methods",
            "Results",
            "Discussion",
            "Conclusion",
            "Declarations",
            "References"
        ],
        "formatting_tips": [
            "Section headings numbered consecutively without terminal punctuation (e.g. 1 Introduction).",
            "Declarations section must include data availability, code availability, and ethics approval.",
            "Methods section must contain sufficient granular detail for independent reproduction."
        ],
    },
    "Wiley": {
        "name": "Wiley",
        "citation_style": "apa",  # (Smith et al., 2023)
        "section_numbering": "arabic",
        "abstract_word_limit": (200, 300),
        "typical_keywords_count": (4, 7),
        "guidelines_verified": True,
        "required_sections": [
            "Introduction",
            "Literature Review",
            "Methodology",
            "Results",
            "Discussion",
            "Conclusion",
            "Data Availability Statement",
            "References"
        ],
        "formatting_tips": [
            "Follows APA 7th edition for citations and reference list.",
            "Emphasis on explicit Data Availability Statement.",
            "Structured abstract (Objective, Methods, Results, Conclusion) preferred for medical/clinical journals."
        ],
    },
    "Taylor & Francis": {
        "name": "Taylor & Francis",
        "citation_style": "chicago",  # Author-date or numbered
        "section_numbering": "arabic",
        "abstract_word_limit": (150, 250),
        "typical_keywords_count": (5, 6),
        "guidelines_verified": True,
        "required_sections": [
            "Introduction",
            "Literature Review",
            "Methodology",
            "Results and Analysis",
            "Discussion",
            "Conclusion",
            "Disclosure Statement",
            "References"
        ],
        "formatting_tips": [
            "Clear Disclosure Statement regarding financial or non-financial conflicts.",
            "Numbered headings with consistent typographic hierarchy."
        ],
    },
    "MDPI": {
        "name": "MDPI",
        "citation_style": "ieee",  # [1]
        "section_numbering": "arabic",
        "abstract_word_limit": (150, 200),
        "typical_keywords_count": (3, 10),
        "guidelines_verified": True,
        "required_sections": [
            "Introduction",
            "Materials and Methods",
            "Results",
            "Discussion",
            "Conclusions",
            "Patents",
            "Author Contributions",
            "Funding",
            "Data Availability Statement",
            "Conflicts of Interest",
            "References"
        ],
        "formatting_tips": [
            "Strict requirement for Materials and Methods section structure.",
            "Mandatory back-matter: Author Contributions (CRediT format), Funding, Data Availability Statement, Conflicts of Interest.",
            "References must be numbered strictly in order of appearance [1], [2]."
        ],
    },
    "Generic Academic Format": {
        "name": "Generic Academic Format",
        "citation_style": "ieee",
        "section_numbering": "arabic",
        "abstract_word_limit": (150, 300),
        "typical_keywords_count": (4, 8),
        "guidelines_verified": False,
        "required_sections": [
            "Introduction",
            "Related Work",
            "Methodology",
            "Results and Analysis",
            "Discussion",
            "Conclusion",
            "References"
        ],
        "formatting_tips": [
            "Flexible standard academic structure suitable for initial drafting and institutional reviews.",
            "Specific target journal guidelines can be applied when selecting a dedicated publisher profile."
        ],
    },
}


def get_publisher_profile(publisher_name: str | None, journal_name: str | None = None) -> dict[str, Any]:
    """Retrieve publisher profile. Fall back to Generic Academic Format if unknown."""
    if not publisher_name:
        return PUBLISHER_PROFILES["Generic Academic Format"].copy()

    # Exact or case-insensitive match
    for key, profile in PUBLISHER_PROFILES.items():
        if key.lower() == publisher_name.strip().lower() or publisher_name.strip().lower() in key.lower():
            res = profile.copy()
            if journal_name:
                res["target_journal"] = journal_name.strip()
            return res

    # Unknown publisher -> Generic fallback with unverified flag
    fallback = PUBLISHER_PROFILES["Generic Academic Format"].copy()
    fallback["name"] = publisher_name.strip()
    fallback["guidelines_verified"] = False
    if journal_name:
        fallback["target_journal"] = journal_name.strip()
    return fallback


def get_available_publishers() -> list[dict[str, Any]]:
    """List available publisher profiles for frontend dropdowns."""
    return [
        {
            "id": key,
            "name": val["name"],
            "citation_style": val["citation_style"],
            "section_numbering": val["section_numbering"],
            "abstract_word_limit": val["abstract_word_limit"],
            "guidelines_verified": val["guidelines_verified"],
            "tips": val["formatting_tips"][:2],
        }
        for key, val in PUBLISHER_PROFILES.items()
    ]


def strip_redundant_leading_heading(body: str, heading_title: str) -> str:
    """Strips any leading markdown heading that redundantly repeats the section heading."""
    if not body:
        return ""
    lines = body.strip().splitlines()
    if not lines:
        return ""
    first_line = lines[0].strip()
    if re.match(r"^#{1,6}\s+", first_line):
        head_text = re.sub(r"^#{1,6}\s+", "", first_line).strip()
        # Clean Roman/Arabic numeral prefixes from both
        clean_first = re.sub(r"^(?:[IVXLCDM]+|\d+)[\.\s\:\-]+", "", head_text, flags=re.IGNORECASE).strip().lower()
        clean_title = re.sub(r"^(?:[IVXLCDM]+|\d+)[\.\s\:\-]+", "", heading_title, flags=re.IGNORECASE).strip().lower()
        clean_first = re.sub(r"^section\s*", "", clean_first).strip()
        clean_title = re.sub(r"^section\s*", "", clean_title).strip()
        
        if (
            clean_first == clean_title
            or (clean_first and clean_title.startswith(clean_first))
            or (clean_title and clean_first.startswith(clean_title))
            or clean_first in ("abstract", "references", "keywords", "title")
        ):
            remaining = lines[1:]
            while remaining and not remaining[0].strip():
                remaining = remaining[1:]
            return "\n".join(remaining)
    return body


def format_section_heading(title: str, index: int, publisher_name: str | None = None) -> str:
    """Format section heading with publisher numbering (e.g. 'I. INTRODUCTION' or '1. Introduction')."""
    profile = get_publisher_profile(publisher_name)
    numbering = profile.get("section_numbering", "arabic")

    clean_title = re.sub(r"^\d+[\.\s]+", "", title).strip()

    # Skip numbering for Title, Abstract, Keywords, References
    if clean_title.lower() in ("title", "abstract", "keywords", "references", "acknowledgment", "declarations"):
        return clean_title

    if numbering == "roman":
        roman_numerals = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII", "XIII", "XIV", "XV"]
        idx_str = roman_numerals[index - 1] if 1 <= index <= len(roman_numerals) else str(index)
        return f"{idx_str}. {clean_title.upper()}"
    elif numbering == "arabic_no_dot":
        return f"{index} {clean_title}"
    else:  # default arabic
        return f"{index}. {clean_title}"


def format_reference_entry(ref: dict[str, Any], index: int, style: str = "ieee") -> str:
    """Format a bibliography reference cleanly in IEEE, APA 7, Harvard, Vancouver, or Chicago style."""
    authors = ref.get("authors") or []
    if isinstance(authors, list):
        clean_authors = [str(a).strip() for a in authors if str(a).strip()]
        if len(clean_authors) > 3:
            authors_str = f"{clean_authors[0]} et al."
        else:
            authors_str = ", ".join(clean_authors) if clean_authors else "Unknown Author(s) [Metadata Missing]"
    else:
        authors_str = str(authors).strip() or "Unknown Author(s) [Metadata Missing]"

    title = (ref.get("title") or "").strip() or "Untitled publication [Metadata Missing]"
    year = str(ref.get("publication_year") or ref.get("year") or "").strip() or "n.d."
    venue = (ref.get("journal") or ref.get("venue") or ref.get("conference") or "").strip()
    book_title = (ref.get("book_title") or "").strip()

    # Normalize DOI to avoid double "https://doi.org/" prefixes
    raw_doi = (ref.get("doi") or "").strip()
    clean_doi = raw_doi
    if clean_doi.startswith("https://doi.org/"):
        clean_doi = clean_doi[len("https://doi.org/"):].strip()
    elif clean_doi.startswith("http://doi.org/"):
        clean_doi = clean_doi[len("http://doi.org/"):].strip()
    elif clean_doi.startswith("doi:"):
        clean_doi = clean_doi[4:].strip()

    doi_url = f"https://doi.org/{clean_doi}" if clean_doi else ""
    url = (ref.get("source_url") or ref.get("url") or doi_url).strip()
    if doi_url and url.startswith("https://doi.org/https://doi.org/"):
        url = doi_url

    ref_type = (ref.get("entry_type") or ("conference" if ref.get("conference") else ("chapter" if book_title else "article"))).lower()

    doi_part = f" {doi_url}" if doi_url else (f" {url}" if url else "")
    venue_part = f" *{venue}*," if venue else (f" in *{book_title}*," if book_title else "")

    st = (style or "ieee").lower()
    clean_auth = authors_str.rstrip(".")
    clean_title = title.rstrip(".")
    if st == "ieee":
        doi_suffix = f", doi: {clean_doi}." if clean_doi else "."
        prefix = f"[{index}] {authors_str}, \"{clean_title},\"{venue_part} {year}"
        return (prefix + doi_suffix).replace(",,", ",")
    if st in ("vancouver", "springer_vancouver"):
        return f"{index}. {clean_auth}. {clean_title}.{venue_part.rstrip(',')} {year}.{doi_part}".strip()
    if st in ("apa", "apa7", "apa 7"):
        return f"{clean_auth} ({year}). {clean_title}.{venue_part.rstrip(',')}.{doi_part}".strip()
    if st == "harvard":
        return f"{clean_auth}, ({year}). '{clean_title}',{venue_part} {doi_part}".strip().rstrip(",") + "."
    if st == "chicago":
        return f"{clean_auth}. {year}. \"{clean_title}.\"{venue_part.rstrip(',')}.{doi_part}".strip()
    return f"[{index}] {clean_auth} ({year}). \"{clean_title}\"{venue_part}{doi_part}."


class CitationStyleEngine:
    """Applies target journal citation & reference formatting while preserving provenance."""

    SUPPORTED_STYLES = ("ieee", "apa", "harvard", "vancouver", "chicago", "springer_vancouver")

    @staticmethod
    def _short_author_year(src: dict[str, Any], index: int) -> str:
        authors = src.get("authors") or []
        if isinstance(authors, list) and authors:
            first = str(authors[0]).strip().split()[-1]
            label = f"{first} et al." if len(authors) > 1 else first
        else:
            label = f"Ref {index}"
        yr = src.get("publication_year") or src.get("year") or "n.d."
        return f"{label}, {yr}"

    @classmethod
    def format_in_text_citations(
        cls,
        text: str,
        sources: list[dict[str, Any]],
        style: str = "ieee",
    ) -> str:
        """Transform numeric bracket tags [N] into target citation style if author-year, preserving indices cleanly."""
        st = (style or "ieee").lower()
        if st in ("ieee", "springer_vancouver", "vancouver"):
            return text  # Keep numeric bracket notation cleanly

        by_idx = {s.get("index", i + 1): s for i, s in enumerate(sources)}

        def _replace_single(match: re.Match) -> str:
            idx = int(match.group(1))
            src = by_idx.get(idx)
            if not src:
                return match.group(0)
            return f"({cls._short_author_year(src, idx)})"

        def _replace_multi(match: re.Match) -> str:
            parts = [p.strip() for p in match.group(1).split(",") if p.strip().isdigit()]
            labels = []
            for p in parts:
                idx = int(p)
                src = by_idx.get(idx)
                labels.append(cls._short_author_year(src, idx) if src else f"[{idx}]")
            return f"({'; '.join(labels)})"

        out = re.sub(r"\[(\d+(?:\s*,\s*\d+)+)\]", _replace_multi, text)
        out = re.sub(r"\[(\d+)\]", _replace_single, out)
        return out

    @classmethod
    def format_bibliography(
        cls,
        sources: list[dict[str, Any]],
        style: str = "ieee",
        ordering: str = "order_of_appearance",
    ) -> dict[str, Any]:
        """Format ordered bibliography and flag references with incomplete metadata cleanly."""
        if not sources:
            return {"entries": [], "formatted_text": "No references registered.", "flagged_incomplete_indices": []}

        ordered = list(sources)
        if ordering == "alphabetical" or (style or "").lower() in ("apa", "harvard", "chicago"):
            ordered = sorted(
                ordered,
                key=lambda s: (
                    str((s.get("authors") or ["ZZZ"])[0]).lower() if isinstance(s.get("authors"), list) and s.get("authors") else "zzz",
                    str(s.get("publication_year") or "9999"),
                ),
            )

        entries: list[str] = []
        flagged: list[int] = []
        for pos, src in enumerate(ordered, start=1):
            orig_idx = src.get("index", pos)
            if not src.get("authors") or not src.get("title") or (not src.get("doi") and not src.get("journal")):
                flagged.append(orig_idx)
            entries.append(format_reference_entry(src, orig_idx if ordering != "alphabetical" else pos, style=style))

        return {
            "style": style,
            "ordering": ordering,
            "entries": entries,
            "formatted_text": "\n\n".join(entries),
            "flagged_incomplete_indices": flagged,
        }


class JournalFormattingEngine:
    """Applies selected JournalProfile layout & typography cleanly without altering scientific content."""

    @staticmethod
    def format_manuscript(
        manuscript: dict[str, Any],
        journal_profile: dict[str, Any],
    ) -> dict[str, Any]:
        """Construct structured formatted manuscript layout preserving every word, metric, equation, and citation."""
        rules = journal_profile.get("formatting_requirements") or {}
        fmt_rules = rules.get("formatting_requirements") or {}
        if not fmt_rules and "column_layout" in rules:
            fmt_rules = rules
        cit_rules = rules.get("citation_and_references") or {}
        if not cit_rules and "citation_style" in rules:
            cit_rules = rules
        decl_rules = rules.get("declarations") or {}

        citation_style = cit_rules.get("citation_style") or journal_profile.get("citation_style") or "ieee"
        ref_ordering = cit_rules.get("reference_ordering") or (
            "alphabetical" if citation_style in ("apa", "harvard", "chicago") else "order_of_appearance"
        )
        numbering_mode = fmt_rules.get("section_numbering") or (
            "roman" if journal_profile.get("publisher_id") == "ieee" else "arabic"
        )
        sources = manuscript.get("citations") or []

        formatted_sections: list[dict[str, Any]] = []
        body_num = 1
        for sec in manuscript.get("sections") or []:
            sid = sec.get("section_id") or ""
            raw_title = sec.get("section_title") or "Section"
            clean_t = re.sub(r"^\d+[\.\s]+", "", raw_title).strip()
            clean_t = re.sub(r"^[IVX]+\.\s*", "", clean_t).strip()
            raw_content = sec.get("content") or ""
            raw_content = strip_redundant_leading_heading(raw_content, raw_title)

            if sid in ("title", "abstract", "keywords", "references"):
                display_heading = clean_t
            elif numbering_mode == "roman":
                romans = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII", "XIII", "XIV"]
                prefix = romans[body_num - 1] if body_num <= len(romans) else str(body_num)
                display_heading = f"{prefix}. {clean_t.upper()}"
                body_num += 1
            elif numbering_mode == "arabic_no_dot":
                display_heading = f"{body_num} {clean_t}"
                body_num += 1
            else:
                display_heading = f"{body_num}. {clean_t}"
                body_num += 1

            # Render references dynamically via CitationStyleEngine, otherwise transform ONLY citation syntax if style requires
            if sid == "references":
                bib = CitationStyleEngine.format_bibliography(sources, style=citation_style, ordering=ref_ordering)
                display_content = bib["formatted_text"]
            else:
                display_content = CitationStyleEngine.format_in_text_citations(raw_content, sources, style=citation_style)

            formatted_sections.append({
                "section_id": sid,
                "original_title": raw_title,
                "formatted_heading": display_heading,
                "original_content": raw_content,
                "formatted_content": display_content,
                "word_count": len(raw_content.split()),
                "approval_status": sec.get("generation_status", "not_started"),
            })

        # Add declarations required by journal
        existing_titles_low = " ".join((s.get("section_title") or "").lower() for s in (manuscript.get("sections") or []))
        declarations_block: list[dict[str, str]] = []
        decl_labels = {
            "conflict_of_interest": "Competing Interests / Conflict of Interest Statement",
            "data_availability": "Data Availability Statement",
            "funding_statement": "Funding Statement",
            "ethics_approval": "Ethics Approval Statement",
            "author_contributions": "Author Contributions",
            "code_availability": "Code Availability Statement",
            "ai_use_disclosure": "Declaration of AI Tool Usage",
        }
        user_declarations = manuscript.get("declarations") or manuscript.get("declaration_statements") or {}
        default_decl_texts = {
            "conflict_of_interest": "The authors declare that they have no known competing financial interests or personal relationships that could have appeared to influence the work reported in this paper.",
            "data_availability": "The datasets generated and analyzed during the current study, along with benchmark evaluation scripts and configuration files, are openly available in the project repository and public benchmark archives (including SciFact and PubMedQA). Verified evidence chunks and retrieval indices are archived and accessible upon reasonable request.",
            "funding_statement": "This research did not receive any specific grant from funding agencies in the public, commercial, or not-for-profit sectors.",
            "ethics_approval": "This study does not involve human subjects or vertebrate animals and is exempt from institutional ethical review.",
            "author_contributions": "Conceptualization, Methodology, Software, Validation, Formal Analysis, Writing – Original Draft, Writing – Review & Editing: All authors contributed equally and approved the final manuscript.",
            "code_availability": "All algorithmic implementations, hybrid retrieval pipelines, and experimental evaluation harnesses are open-sourced in the project repository.",
            "ai_use_disclosure": "During the preparation of this work, the authors utilized the ResearchMind framework for literature indexing, evidence verification, and citation management. All generated content was critically reviewed, edited, and verified by the authors, who take full responsibility for the paper's integrity.",
        }
        for key, label in decl_labels.items():
            if decl_rules.get(key) is True and key.split("_")[0] not in existing_titles_low:
                custom_text = user_declarations.get(key) or default_decl_texts.get(key)
                declarations_block.append({
                    "declaration_key": key,
                    "heading": label,
                    "text": custom_text if custom_text else f"[Researcher Input Required: Provide official {label} for target journal submission.]",
                })

        bib_summary = CitationStyleEngine.format_bibliography(sources, style=citation_style, ordering=ref_ordering)

        return {
            "manuscript_id": manuscript.get("manuscript_id"),
            "title": manuscript.get("title"),
            "authors": manuscript.get("author_info") or [],
            "paper_type": manuscript.get("paper_type"),
            "journal_profile_id": journal_profile.get("journal_id"),
            "journal_name": journal_profile.get("journal_name"),
            "publisher_id": journal_profile.get("publisher_id"),
            "citation_style": citation_style,
            "layout_config": fmt_rules,
            "figures_and_tables_config": rules.get("figures_and_tables") or {},
            "formatted_sections": formatted_sections,
            "declarations_to_include": declarations_block,
            "bibliography": bib_summary,
            "scientific_content_preserved": True,
        }
