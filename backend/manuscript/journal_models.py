"""Data Models & Canonical Schemas for Step 8 Journal Retrieval, Formatting & Export."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

VERIFICATION_STATUSES = (
    "Official Source Verified",
    "Official Domain, File Unverified",
    "Source Requires Review",
    "Retrieval Failed",
    "No Official Template Found",
)

READINESS_STATUSES = (
    "Passed",
    "Failed",
    "Needs Researcher Review",
    "Not Applicable",
    "Unable to Verify",
)


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def default_formatting_rules(citation_style: str = "ieee", columns: int = 1) -> dict[str, Any]:
    """Return structured, clearly labeled baseline formatting rule containers."""
    return {
        "manuscript_requirements": {
            "accepted_manuscript_types": ["Original Research Paper", "Review Paper", "Conference Paper", "Short Communication"],
            "required_sections": ["Abstract", "Keywords", "Introduction", "Methodology", "Results", "Discussion", "Conclusion", "References"],
            "optional_sections": ["Limitations", "Future Work", "Appendix"],
            "abstract_word_limit": [150, 250],
            "total_word_limit": None,
            "page_limit": None,
            "keyword_count": [4, 7],
            "title_requirements": "Concise, descriptive title without undefined acronyms.",
            "author_information_requirements": "Full names, institutional affiliations, and corresponding author email.",
        },
        "formatting_requirements": {
            "page_dimensions": "Letter (8.5 x 11 in)" if citation_style == "ieee" else "A4 (210 x 297 mm)",
            "margins_inches": {"top": 0.75, "bottom": 1.0, "left": 0.75, "right": 0.75},
            "font_family": "Times New Roman",
            "font_size_pt": 10 if columns == 2 else 11,
            "line_spacing": 1.15 if columns == 2 else 1.5,
            "paragraph_spacing_pt": 6,
            "column_layout": columns,
            "heading_hierarchy": "Numbered sections with distinct bold hierarchy",
            "section_numbering": "roman" if citation_style == "ieee" else "arabic",
            "text_alignment": "justify",
            "page_numbering": True,
            "header_footer_requirements": "Running title / page number in footer",
        },
        "figures_and_tables": {
            "figure_resolution_dpi": 300,
            "image_formats": ["PNG", "TIFF", "EPS", "PDF"],
            "figure_dimensions": "Fit single or double column width without clipping",
            "caption_placement": {"figure": "below", "table": "above"},
            "table_formatting": "Three-line academic table rules without vertical grids",
            "table_numbering": "Roman or Arabic sequential",
            "figure_numbering": "Arabic sequential (Fig. 1 / Figure 1)",
            "supplementary_material_requirements": "Separate appendix or data repository archive if needed",
        },
        "citation_and_references": {
            "citation_style": citation_style,
            "in_text_citation_rules": "Numeric brackets [1], [2]" if citation_style in ("ieee", "springer_vancouver", "vancouver") else "(Author, Year)",
            "reference_ordering": "order_of_appearance" if citation_style in ("ieee", "springer_vancouver", "vancouver") else "alphabetical",
            "doi_requirements": "Include full DOI when available",
            "bibliography_format": citation_style.upper(),
            "maximum_references": None,
        },
        "declarations": {
            "funding_statement": False,
            "conflict_of_interest": True,
            "ethics_approval": False,
            "consent_statement": False,
            "data_availability": True,
            "code_availability": False,
            "author_contributions": False,
            "acknowledgements": False,
            "ai_use_disclosure": True,
        },
    }


def make_rule_provenance(
    requirement_key: str,
    value: Any,
    source_url: str | None,
    source_document: str,
    supporting_passage: str = "",
    confidence: float = 0.0,
    verification_status: str = "extracted_unconfirmed",
) -> dict[str, Any]:
    """Wrap any extracted requirement with strict source provenance and unconfirmed status."""
    return {
        "requirement_key": requirement_key,
        "value": value,
        "source_url": source_url,
        "source_document": source_document,
        "supporting_passage": supporting_passage[:400],
        "extraction_confidence": round(float(confidence), 2),
        "verification_status": verification_status,  # extracted_unconfirmed | researcher_confirmed | curated_publisher_baseline
        "last_checked": now_iso(),
    }


def build_publisher_profile(
    publisher_id: str,
    name: str,
    official_domains: list[str],
    author_portal_url: str,
    default_citation_style: str = "ieee",
    default_latex_classes: list[str] | None = None,
) -> dict[str, Any]:
    return {
        "publisher_id": publisher_id,
        "name": name,
        "official_domains": official_domains,
        "author_portal_url": author_portal_url,
        "default_citation_style": default_citation_style,
        "default_latex_classes": default_latex_classes or ["article"],
    }


def build_journal_profile(
    journal_id: str,
    publisher_id: str,
    journal_name: str,
    issn: str = "",
    eissn: str = "",
    subject_areas: list[str] | None = None,
    research_scope: str = "",
    official_url: str = "",
    author_guidelines_url: str = "",
    manuscript_types: list[str] | None = None,
    citation_style: str = "ieee",
    latex_class: str = "article",
    formatting_requirements: dict[str, Any] | None = None,
    extracted_rule_provenance: list[dict[str, Any]] | None = None,
    template_ids: list[str] | None = None,
    template_version: str = "",
    verification_status: str = "No Official Template Found",
) -> dict[str, Any]:
    return {
        "journal_id": journal_id,
        "publisher_id": publisher_id,
        "journal_name": journal_name,
        "issn": issn,
        "eissn": eissn,
        "subject_areas": subject_areas or [],
        "research_scope": research_scope,
        "official_url": official_url,
        "author_guidelines_url": author_guidelines_url,
        "manuscript_types": manuscript_types or ["Original Research Paper", "Review Paper"],
        "citation_style": citation_style,
        "latex_class": latex_class,
        "formatting_requirements": formatting_requirements or default_formatting_rules(citation_style),
        "extracted_rule_provenance": extracted_rule_provenance or [],
        "template_ids": template_ids or [],
        "template_version": template_version,
        "verification_status": verification_status,
        "last_verified_at": now_iso(),
    }
