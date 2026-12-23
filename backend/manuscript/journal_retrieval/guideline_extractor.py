"""Guideline & Template Formatting Rule Extractor (Step 8 Part 2).

Extracts formatting, section, word/page limit, citation, figure/table, and
declaration requirements from HTML author guideline pages, PDF instructions,
DOCX templates, and LaTeX (.tex/.cls) templates while preserving exact source
provenance and marking extracted values as unconfirmed until researcher review.
"""

from __future__ import annotations

import copy
import re
from pathlib import Path
from typing import Any

from bs4 import BeautifulSoup
from docx import Document as DocxDocument
from pypdf import PdfReader

from backend.manuscript.journal_models import default_formatting_rules, make_rule_provenance
from backend.manuscript.journal_retrieval.source_validator import normalize_docx_bytes


def _extract_rules_from_plain_text(
    text: str,
    source_url: str | None,
    source_document: str,
    base_rules: dict[str, Any],
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Parse explicit word limits, page limits, column counts, citation styles, and declarations from text."""
    rules = copy.deepcopy(base_rules)
    provenance: list[dict[str, Any]] = []
    clean = re.sub(r"\s+", " ", text or "").strip()
    if not clean:
        return rules, provenance

    # 1. Abstract word limit (e.g. "Abstract must be 150-250 words" or "not exceed 250 words")
    m_abs_range = re.search(r"abstract[^.]{0,80}?(\d{2,3})\s*(?:to|-|–)\s*(\d{3})\s*words", clean, re.I)
    m_abs_max = re.search(r"abstract[^.]{0,80}?(?:not exceed|maximum|up to|limit(?:ed)? to|max\.?)\s*(\d{2,3})\s*words", clean, re.I)
    if m_abs_range:
        lo, hi = int(m_abs_range.group(1)), int(m_abs_range.group(2))
        rules["manuscript_requirements"]["abstract_word_limit"] = [lo, hi]
        provenance.append(make_rule_provenance(
            "manuscript_requirements.abstract_word_limit", [lo, hi],
            source_url, source_document, m_abs_range.group(0), 0.9,
        ))
    elif m_abs_max:
        hi = int(m_abs_max.group(1))
        rules["manuscript_requirements"]["abstract_word_limit"] = [min(100, hi // 2), hi]
        provenance.append(make_rule_provenance(
            "manuscript_requirements.abstract_word_limit", rules["manuscript_requirements"]["abstract_word_limit"],
            source_url, source_document, m_abs_max.group(0), 0.85,
        ))

    # 2. Total word limit or Page limit
    m_words = re.search(r"(?:manuscript|main text|article|paper)[^.]{0,60}?(?:word limit|maximum|not exceed|up to)\s*(?:of\s*)?(\d{4,5})\s*words", clean, re.I)
    if m_words:
        wlim = int(m_words.group(1))
        rules["manuscript_requirements"]["total_word_limit"] = wlim
        provenance.append(make_rule_provenance(
            "manuscript_requirements.total_word_limit", wlim,
            source_url, source_document, m_words.group(0), 0.85,
        ))

    m_pages = re.search(r"(?:page limit|maximum|up to|not exceed)\s*(?:of\s*)?(\d{1,2})\s*pages", clean, re.I)
    if m_pages:
        plim = int(m_pages.group(1))
        rules["manuscript_requirements"]["page_limit"] = plim
        provenance.append(make_rule_provenance(
            "manuscript_requirements.page_limit", plim,
            source_url, source_document, m_pages.group(0), 0.85,
        ))

    # 3. Column layout & font size
    if re.search(r"\b(?:two-column|double-column|2-column|twocolumn)\b", clean, re.I):
        rules["formatting_requirements"]["column_layout"] = 2
        provenance.append(make_rule_provenance(
            "formatting_requirements.column_layout", 2,
            source_url, source_document, "Detected double-column layout requirement.", 0.9,
        ))
    elif re.search(r"\b(?:single-column|one-column|1-column|single column)\b", clean, re.I):
        rules["formatting_requirements"]["column_layout"] = 1
        provenance.append(make_rule_provenance(
            "formatting_requirements.column_layout", 1,
            source_url, source_document, "Detected single-column layout requirement.", 0.85,
        ))

    m_dpi = re.search(r"(\d{3,4})\s*dpi", clean, re.I)
    if m_dpi:
        dpi = int(m_dpi.group(1))
        rules["figures_and_tables"]["figure_resolution_dpi"] = dpi
        provenance.append(make_rule_provenance(
            "figures_and_tables.figure_resolution_dpi", dpi,
            source_url, source_document, m_dpi.group(0), 0.9,
        ))

    # 4. Citation style clues
    if re.search(r"\bAPA\s*(?:7th|7|style)\b", clean, re.I):
        rules["citation_and_references"]["citation_style"] = "apa"
        provenance.append(make_rule_provenance("citation_and_references.citation_style", "apa", source_url, source_document, "APA style detected.", 0.85))
    elif re.search(r"\bVancouver\b", clean, re.I):
        rules["citation_and_references"]["citation_style"] = "vancouver"
        provenance.append(make_rule_provenance("citation_and_references.citation_style", "vancouver", source_url, source_document, "Vancouver style detected.", 0.85))
    elif re.search(r"\bHarvard\b", clean, re.I):
        rules["citation_and_references"]["citation_style"] = "harvard"
        provenance.append(make_rule_provenance("citation_and_references.citation_style", "harvard", source_url, source_document, "Harvard style detected.", 0.85))
    elif re.search(r"\bChicago\b", clean, re.I):
        rules["citation_and_references"]["citation_style"] = "chicago"
        provenance.append(make_rule_provenance("citation_and_references.citation_style", "chicago", source_url, source_document, "Chicago style detected.", 0.85))

    # 5. Declarations
    decl_map = {
        "data availability": "data_availability",
        "competing interest": "conflict_of_interest",
        "conflict of interest": "conflict_of_interest",
        "funding": "funding_statement",
        "ethics approval": "ethics_approval",
        "author contributions": "author_contributions",
        "code availability": "code_availability",
        "ai-use": "ai_use_disclosure",
        "artificial intelligence": "ai_use_disclosure",
    }
    for phrase, field in decl_map.items():
        if phrase in clean.lower():
            rules["declarations"][field] = True
            provenance.append(make_rule_provenance(
                f"declarations.{field}", True,
                source_url, source_document, f"Mentioned '{phrase}' in guidelines.", 0.75,
            ))

    return rules, provenance


class GuidelineExtractor:
    """Extracts structured formatting rules from HTML, PDF, DOCX, and LaTeX files."""

    @staticmethod
    def extract_from_html(
        html: str,
        source_url: str,
        base_rules: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        soup = BeautifulSoup(html or "", "html.parser")
        for tag in soup(["script", "style", "noscript"]):
            tag.decompose()
        text = soup.get_text(" ", strip=True)
        rules, prov = _extract_rules_from_plain_text(
            text, source_url, f"HTML Author Guidelines ({source_url})", base_rules or default_formatting_rules()
        )
        return {"formatting_requirements": rules, "provenance": prov, "extracted_text_length": len(text)}

    @staticmethod
    def extract_from_pdf(
        pdf_path: Path,
        source_url: str | None = None,
        base_rules: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        reader = PdfReader(str(pdf_path))
        pages_text = []
        for page in reader.pages[:15]:
            pages_text.append(page.extract_text() or "")
        text = "\n".join(pages_text)
        rules, prov = _extract_rules_from_plain_text(
            text, source_url, pdf_path.name, base_rules or default_formatting_rules()
        )
        return {"formatting_requirements": rules, "provenance": prov, "extracted_text_length": len(text)}

    @staticmethod
    def extract_from_docx(
        docx_path: Path,
        source_url: str | None = None,
        base_rules: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        try:
            doc = DocxDocument(str(docx_path))
        except Exception:
            raw_b = docx_path.read_bytes()
            norm_b = normalize_docx_bytes(raw_b)
            if norm_b != raw_b:
                try:
                    docx_path.write_bytes(norm_b)
                except Exception:
                    pass
            import io
            doc = DocxDocument(io.BytesIO(norm_b))

        rules = copy.deepcopy(base_rules or default_formatting_rules())
        prov: list[dict[str, Any]] = []

        if doc.sections:
            sec = doc.sections[0]
            try:
                w_in = round(sec.page_width.inches, 2)
                h_in = round(sec.page_height.inches, 2)
                rules["formatting_requirements"]["page_dimensions"] = f"{w_in} x {h_in} in"
                rules["formatting_requirements"]["margins_inches"] = {
                    "top": round(sec.top_margin.inches, 2),
                    "bottom": round(sec.bottom_margin.inches, 2),
                    "left": round(sec.left_margin.inches, 2),
                    "right": round(sec.right_margin.inches, 2),
                }
                prov.append(make_rule_provenance(
                    "formatting_requirements.page_dimensions",
                    rules["formatting_requirements"]["page_dimensions"],
                    source_url, docx_path.name,
                    f"Measured DOCX section page size {w_in}x{h_in} in and margins.",
                    0.95,
                ))
            except Exception:
                pass

        # Inspect section multi-column properties
        for sec in doc.sections:
            try:
                cols_elem = sec._sectPr.xpath("./w:cols")
                if cols_elem:
                    val = cols_elem[0].get("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}num") or cols_elem[0].get("w:num")
                    if val and val.isdigit() and int(val) in (1, 2):
                        c_num = int(val)
                        if c_num == 2:
                            rules["formatting_requirements"]["column_layout"] = 2
                            prov.append(make_rule_provenance(
                                "formatting_requirements.column_layout", 2,
                                source_url, docx_path.name,
                                "Detected two-column section layout in DOCX template.", 0.95,
                            ))
                            break
            except Exception:
                pass

        try:
            normal_style = doc.styles["Normal"]
            if normal_style.font.name:
                rules["formatting_requirements"]["font_family"] = normal_style.font.name
                prov.append(make_rule_provenance(
                    "formatting_requirements.font_family", normal_style.font.name,
                    source_url, docx_path.name, f"Normal style font name: {normal_style.font.name}", 0.9,
                ))
            if normal_style.font.size:
                pt = round(normal_style.font.size.pt, 1)
                rules["formatting_requirements"]["font_size_pt"] = pt
                prov.append(make_rule_provenance(
                    "formatting_requirements.font_size_pt", pt,
                    source_url, docx_path.name, f"Normal style font size: {pt} pt", 0.9,
                ))
        except Exception:
            pass

        body_text = "\n".join(p.text for p in doc.paragraphs if p.text.strip())
        style_names = {s.name.lower() for s in doc.styles}
        if "paper title" in style_names or "ieee" in docx_path.name.lower() or "ieee" in body_text[:1200].lower():
            rules["formatting_requirements"]["column_layout"] = 2
            rules["formatting_requirements"]["section_numbering"] = "roman"
            rules["citation_and_references"]["citation_style"] = "ieee"
            rules["citation_and_references"]["reference_ordering"] = "order_of_appearance"
            prov.append(make_rule_provenance(
                "formatting_requirements.column_layout", 2,
                source_url, docx_path.name,
                "Identified IEEE Transactions/Conference template characteristics.", 0.95,
            ))

        rules, text_prov = _extract_rules_from_plain_text(body_text, source_url, docx_path.name, rules)
        prov.extend(text_prov)
        return {"formatting_requirements": rules, "provenance": prov, "extracted_text_length": len(body_text)}

    @staticmethod
    def extract_from_latex(
        tex_path: Path,
        source_url: str | None = None,
        base_rules: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        raw = tex_path.read_text(encoding="utf-8", errors="ignore")
        rules = copy.deepcopy(base_rules or default_formatting_rules())
        prov: list[dict[str, Any]] = []

        m_cls = re.search(r"\\documentclass(?:\[([^\]]*)\])?\{([^}]+)\}", raw)
        if m_cls:
            opts = (m_cls.group(1) or "").lower()
            cls_name = m_cls.group(2).strip()
            rules["formatting_requirements"]["latex_class"] = cls_name
            prov.append(make_rule_provenance(
                "formatting_requirements.latex_class", cls_name,
                source_url, tex_path.name, m_cls.group(0), 0.95,
            ))
            if "twocolumn" in opts or "conference" in opts or "journal" in opts and "ieee" in cls_name.lower():
                rules["formatting_requirements"]["column_layout"] = 2
                prov.append(make_rule_provenance(
                    "formatting_requirements.column_layout", 2,
                    source_url, tex_path.name, f"LaTeX class options: {opts}", 0.9,
                ))
            m_pt = re.search(r"\b(10|11|12)pt\b", opts)
            if m_pt:
                rules["formatting_requirements"]["font_size_pt"] = int(m_pt.group(1))
                prov.append(make_rule_provenance(
                    "formatting_requirements.font_size_pt", int(m_pt.group(1)),
                    source_url, tex_path.name, m_pt.group(0), 0.95,
                ))

        m_bib = re.search(r"\\bibliographystyle\{([^}]+)\}", raw)
        if m_bib:
            bst = m_bib.group(1).strip()
            rules["citation_and_references"]["bibliography_format"] = bst
            if "ieee" in bst.lower():
                rules["citation_and_references"]["citation_style"] = "ieee"
            elif "apa" in bst.lower():
                rules["citation_and_references"]["citation_style"] = "apa"
            prov.append(make_rule_provenance(
                "citation_and_references.bibliography_format", bst,
                source_url, tex_path.name, m_bib.group(0), 0.9,
            ))

        rules, text_prov = _extract_rules_from_plain_text(raw, source_url, tex_path.name, rules)
        prov.extend(text_prov)
        return {"formatting_requirements": rules, "provenance": prov, "extracted_text_length": len(raw)}
