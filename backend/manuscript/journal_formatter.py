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
    """Format a bibliography reference according to citation style."""
    authors = ref.get("authors") or []
    if isinstance(authors, list):
        if len(authors) > 3:
            authors_str = f"{authors[0]} et al."
        else:
            authors_str = ", ".join(authors) if authors else "Unknown Authors"
    else:
        authors_str = str(authors)

    title = ref.get("title") or "Untitled publication"
    year = ref.get("publication_year") or ref.get("year") or "n.d."
    venue = ref.get("journal") or ref.get("venue") or ref.get("conference") or ""
    doi = ref.get("doi") or ""
    url = ref.get("source_url") or ref.get("url") or (f"https://doi.org/{doi}" if doi else "")

    doi_part = f", doi: {doi}" if doi else ""
    venue_part = f", *{venue}*" if venue else ""

    if style in ("ieee", "springer_vancouver"):
        return f"[{index}] {authors_str}, \"{title},\"{venue_part}, {year}{doi_part}."
    elif style == "apa":
        return f"{authors_str} ({year}). {title}.{venue_part}{doi_part}."
    elif style == "harvard":
        return f"{authors_str}, {year}. {title}.{venue_part}{doi_part}."
    else:
        return f"[{index}] {authors_str} ({year}). \"{title}\"{venue_part}{doi_part}."
