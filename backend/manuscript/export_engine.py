"""Multi-Format Academic Export Engine: DOCX, PDF & LaTeX Project (Step 8 Parts 8, 9 & 10)."""

from __future__ import annotations

import re
import shutil
import subprocess
import uuid
import zipfile
import io
from pathlib import Path
from typing import Any

from docx import Document as DocxDocument
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt
from pypdf import PdfReader
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4, letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    FrameBreak,
    NextPageTemplate,
    PageTemplate,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from backend.manuscript.journal_formatter import JournalFormattingEngine, strip_redundant_leading_heading
from backend.manuscript.journal_models import now_iso
from backend.manuscript.journal_retrieval.source_validator import (
    normalize_docx_bytes,
    validate_zip_archive,
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
EXPORTS_DIR = PROJECT_ROOT / "data" / "manuscripts" / "exports"


class ExportEngine:
    """Generates verified DOCX, PDF, and LaTeX project packages preserving all scientific content."""

    def __init__(self, export_dir: Path = EXPORTS_DIR):
        self.export_dir = Path(export_dir)
        self.export_dir.mkdir(parents=True, exist_ok=True)

    def _ms_export_dir(self, manuscript_id: str) -> Path:
        d = self.export_dir / manuscript_id
        d.mkdir(parents=True, exist_ok=True)
        return d

    @staticmethod
    def _stash_math_spans(text: str, normalize_display_tex: bool = False) -> tuple[str, list[str]]:
        """Replace LaTeX math spans with placeholders so inline markdown rules handle emphasis spanning math."""
        math_spans: list[str] = []

        def _stash(m: re.Match[str]) -> str:
            val = m.group(0)
            if normalize_display_tex and val.startswith("$$") and val.endswith("$$"):
                val = f"\\[\n{val[2:-2].strip()}\n\\]"
            idx_m = len(math_spans)
            math_spans.append(val)
            return f"\x00MATHSPAN{idx_m}\x00"

        stashed = re.sub(r"\$\$[\s\S]*?\$\$|\$[^$\n]+\$", _stash, text or "")
        return stashed, math_spans

    @staticmethod
    def _clean_markdown_heading_only(text: str) -> str:
        t = re.sub(r"^#{1,6}\s+", "", (text or "").strip())
        t = re.sub(r"`([^`\n]+)`", r"\1", t)
        return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", t)

    @classmethod
    def _clean_markdown_line(cls, text: str) -> str:
        """Strip simple markdown heading/bold/italic/code markers cleanly for DOCX/PDF rendering without altering math or numbers."""
        t = re.sub(r"^#{1,6}\s+", "", (text or "").strip())
        stashed, math_spans = cls._stash_math_spans(t)
        s = re.sub(r"`([^`\n]+)`", r"\1", stashed)
        s = s.replace("**", "")
        s = re.sub(r"(?<!\*)\*([^*\n]+?)\*(?!\*)", r"\1", s)
        for idx_m, m_val in enumerate(math_spans):
            s = s.replace(f"\x00MATHSPAN{idx_m}\x00", m_val)
        return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", s)

    @staticmethod
    def _html_escape(text: str) -> str:
        t = (text or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", t)

    @classmethod
    def _md_to_html_inline(cls, text: str) -> str:
        """Escape HTML special chars and convert markdown bold/italic/code outside math spans for ReportLab paragraphs."""
        escaped = cls._html_escape(text or "")
        stashed, math_spans = cls._stash_math_spans(escaped)
        s = re.sub(r"`([^`\n]+)`", lambda m: f'<font name="Courier">{m.group(1)}</font>', stashed)
        s = re.sub(r"\*\*(.+?)\*\*", lambda m: f"<b>{m.group(1)}</b>", s)
        s = re.sub(r"(?<!\*)\*([^*\n]+?)\*(?!\*)", lambda m: f"<i>{m.group(1)}</i>", s)
        for idx_m, m_val in enumerate(math_spans):
            s = s.replace(f"\x00MATHSPAN{idx_m}\x00", m_val)
        return s

    @staticmethod
    def _is_markdown_table(block: str) -> bool:
        lines = [line.strip() for line in (block or "").splitlines() if line.strip()]
        if len(lines) >= 3 and all(l.startswith("|") and l.endswith("|") for l in lines):
            if re.match(r"^\|[\s\-:]+(\|[\s\-:]+)+\|$", lines[1]):
                return True
        return False

    @staticmethod
    def _parse_markdown_table(block: str) -> list[list[str]]:
        lines = [line.strip() for line in (block or "").splitlines() if line.strip()]
        rows: list[list[str]] = []
        for l in lines:
            if re.match(r"^\|[\s\-:]+(\|[\s\-:]+)+\|$", l):
                continue
            cells = [c.strip() for c in l.strip("|").split("|")]
            rows.append(cells)
        return rows

    @staticmethod
    def _format_author_lines(authors: list[dict[str, Any]]) -> list[str]:
        if not authors:
            return []
        has_affils = any(a.get("affiliation") for a in authors if isinstance(a, dict))
        if not has_affils:
            names = [a.get("name", "").strip() for a in authors if isinstance(a, dict) and a.get("name")]
            return [", ".join(names)] if names else []

        affil_map: dict[str, int] = {}
        author_names: list[str] = []
        for a in authors:
            if not isinstance(a, dict):
                continue
            name = a.get("name", "").strip()
            aff = a.get("affiliation", "").strip()
            if aff and aff not in affil_map:
                affil_map[aff] = len(affil_map) + 1
            idx = affil_map.get(aff)
            is_corr = bool(a.get("corresponding"))
            marker = f"{idx}" if idx and len(affil_map) > 1 else ""
            if is_corr:
                marker = f"{marker}*"
            tag = f"<sup>{marker}</sup>" if marker else ""
            author_names.append(f"{name}{tag}")

        lines = [", ".join(author_names)]
        for aff, idx in affil_map.items():
            prefix = f"<sup>{idx}</sup> " if len(affil_map) > 1 else ""
            lines.append(f"{prefix}{aff}")
        corresp = [a for a in authors if isinstance(a, dict) and a.get("corresponding") and a.get("email")]
        if corresp:
            lines.append(f"*Corresponding author: {corresp[0].get('email')}")
        return lines

    def export_docx(
        self,
        manuscript: dict[str, Any],
        journal_profile: dict[str, Any],
        template_docx_path: Path | None = None,
    ) -> dict[str, Any]:
        """Generate an editable DOCX applying journal layout/template and verify readability."""
        formatted = JournalFormattingEngine.format_manuscript(manuscript, journal_profile)
        ms_id = manuscript.get("manuscript_id") or "manuscript"
        export_id = f"exp_docx_{uuid.uuid4().hex[:8]}"
        out_path = self._ms_export_dir(ms_id) / f"{ms_id}_{export_id}.docx"

        layout = formatted.get("layout_config") or {}
        if isinstance(layout, dict) and "formatting_requirements" in layout:
            layout = layout["formatting_requirements"]
        margins = layout.get("margins_inches") or {}
        page_dim = str(layout.get("page_dimensions") or "Letter").lower()
        is_two_col = (int(layout.get("column_layout") or 1) == 2 or journal_profile.get("publisher_id") == "ieee")

        # Load base official DOCX template if provided and valid; otherwise build clean styled DOCX
        if template_docx_path and template_docx_path.is_file():
            try:
                raw_b = template_docx_path.read_bytes()
                norm_b = normalize_docx_bytes(raw_b)
                doc = DocxDocument(io.BytesIO(norm_b))
            except Exception:
                doc = DocxDocument(str(template_docx_path))

            # Remove placeholder paragraphs and dummy tables while preserving styles and section properties
            body_el = doc._element.body
            for el in list(body_el):
                if el.tag.endswith("p") or el.tag.endswith("tbl"):
                    body_el.remove(el)
        else:
            doc = DocxDocument()

        # Helper to find existing paragraph style in template or return None
        def _find_style(candidates: list[str]) -> str | None:
            for sname in candidates:
                if sname in doc.styles:
                    return sname
            return None

        style_title = _find_style(["paper title", "Title", "Heading 1"])
        style_author = _find_style(["Author", "Affiliation", "Normal"])
        style_h1 = _find_style(["Heading 1", "Heading 1 Char"])
        style_h2 = _find_style(["Heading 2", "Heading 2 Char"])
        style_h3 = _find_style(["Heading 3", "Heading 3 Char"])
        style_abs = _find_style(["Abstract", "Normal"])
        style_kw = _find_style(["Keywords", "Normal"])
        style_body = _find_style(["Body Text", "Normal"])

        # Configure Section 0 (Title & Author Block)
        sec0 = doc.sections[0]
        if "a4" in page_dim:
            sec0.page_width = Inches(8.27)
            sec0.page_height = Inches(11.69)
        else:
            sec0.page_width = Inches(8.5)
            sec0.page_height = Inches(11.0)
        sec0.top_margin = Inches(float(margins.get("top", 0.75)))
        sec0.bottom_margin = Inches(float(margins.get("bottom", 1.0)))
        sec0.left_margin = Inches(float(margins.get("left", 0.75)))
        sec0.right_margin = Inches(float(margins.get("right", 0.75)))

        normal_style = doc.styles["Normal"]
        normal_style.font.name = str(layout.get("font_family") or "Times New Roman")
        normal_style.font.size = Pt(float(layout.get("font_size_pt") or (10 if is_two_col else 11)))
        alignment_str = str(layout.get("text_alignment") or "justify").lower()
        docx_body_align = WD_ALIGN_PARAGRAPH.JUSTIFY if "justify" in alignment_str else WD_ALIGN_PARAGRAPH.LEFT
        normal_style.paragraph_format.alignment = docx_body_align

        # Add Title & Author Block to Section 0 (Centered)
        title_text = formatted.get("title") or "Research Manuscript"
        if style_title:
            p_title = doc.add_paragraph(title_text, style=style_title)
        else:
            p_title = doc.add_paragraph()
            r = p_title.add_run(title_text)
            r.bold = True
            r.font.size = Pt(18 if is_two_col else 16)
        p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER

        authors = formatted.get("authors") or []
        if authors:
            for line_idx, aline in enumerate(self._format_author_lines(authors)):
                clean_aline = re.sub(r"</?sup>", "", aline)
                if style_author:
                    p = doc.add_paragraph(clean_aline, style=style_author)
                else:
                    p = doc.add_paragraph()
                    r = p.add_run(clean_aline)
                    if line_idx > 0:
                        r.italic = True
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER

        # If two-column layout is specified (IEEE or journal profile), add Section 1
        if is_two_col:
            sec_body = doc.add_section()
            sec_body.top_margin = sec0.top_margin
            sec_body.bottom_margin = sec0.bottom_margin
            sec_body.left_margin = sec0.left_margin
            sec_body.right_margin = sec0.right_margin
            sectPr = sec_body._sectPr
            cols = sectPr.xpath("./w:cols")
            if cols:
                cols[0].set(qn("w:num"), "2")
                cols[0].set(qn("w:space"), "360")
            else:
                col_elem = OxmlElement("w:cols")
                col_elem.set(qn("w:num"), "2")
                col_elem.set(qn("w:space"), "360")
                sectPr.append(col_elem)

        # Helper to add headings cleanly
        def _add_heading(text: str, level: int):
            target_style = style_h1 if level == 1 else (style_h2 if level == 2 else style_h3)
            if target_style:
                h = doc.add_paragraph(text, style=target_style)
            else:
                h = doc.add_paragraph()
                r = h.add_run(text)
                r.bold = True
                if level == 1:
                    r.font.size = Pt(10 if is_two_col else 12)
                elif level == 2:
                    r.font.size = Pt(9.5 if is_two_col else 11)
                    r.italic = True
                else:
                    r.font.size = Pt(9 if is_two_col else 10)
            if is_two_col and level == 1:
                h.alignment = WD_ALIGN_PARAGRAPH.CENTER
            return h

        # Helper to add body paragraph
        def _add_body_para(text: str, p_style: str | None = None, is_italic_prefix: str | None = None):
            st = p_style or style_body
            p = doc.add_paragraph(style=st)
            if is_italic_prefix:
                r_pre = p.add_run(is_italic_prefix)
                r_pre.bold = True
                r_pre.italic = True
            p.add_run(text)
            p.alignment = docx_body_align
            return p

        # Sections
        for sec in formatted["formatted_sections"]:
            sid = sec["section_id"]
            if sid == "title":
                continue
            heading = sec["formatted_heading"]
            body = strip_redundant_leading_heading(sec["formatted_content"] or "", heading)

            if sid == "abstract":
                if is_two_col:
                    _add_body_para(body.strip(), p_style=style_abs, is_italic_prefix="Abstract—")
                else:
                    _add_heading(heading, level=1)
                    _add_body_para(body)
                continue
            if sid == "keywords":
                if is_two_col:
                    _add_body_para(body.strip(), p_style=style_kw, is_italic_prefix="Index Terms—")
                else:
                    _add_heading(heading, level=1)
                    _add_body_para(body)
                continue

            _add_heading(heading, level=1)
            for block in [b.strip() for b in re.split(r"\n\s*\n", body) if b.strip()]:
                if self._is_markdown_table(block):
                    table_rows = self._parse_markdown_table(block)
                    if table_rows:
                        num_cols = max(len(r) for r in table_rows)
                        tbl = doc.add_table(rows=len(table_rows), cols=num_cols)
                        for t_sname in ["Table Grid", "Normal Table"]:
                            if t_sname in doc.styles:
                                tbl.style = t_sname
                                break
                        for r_idx, row in enumerate(table_rows):
                            for c_idx, cell in enumerate(row):
                                if c_idx < num_cols:
                                    tbl.cell(r_idx, c_idx).text = self._clean_markdown_line(cell)
                elif block.startswith("###"):
                    lines_b = block.splitlines()
                    lvl = 3 if lines_b[0].strip().startswith("####") else 2
                    _add_heading(self._clean_markdown_line(lines_b[0]), level=lvl)
                    rest_b = "\n".join(lines_b[1:]).strip()
                    if rest_b:
                        _add_body_para(self._clean_markdown_line(rest_b))
                else:
                    _add_body_para(self._clean_markdown_line(block))

        for decl in formatted.get("declarations_to_include") or []:
            _add_heading(decl["heading"].upper() if is_two_col else decl["heading"], level=1)
            _add_body_para(decl["text"])

        doc.save(str(out_path))

        # Verify generated DOCX opens cleanly
        verify_doc = DocxDocument(str(out_path))
        para_count = len(verify_doc.paragraphs)
        if para_count == 0:
            raise RuntimeError("DOCX verification failed: generated document contains zero paragraphs.")

        return {
            "export_id": export_id,
            "manuscript_id": ms_id,
            "format": "docx",
            "journal_id": journal_profile.get("journal_id"),
            "journal_name": journal_profile.get("journal_name"),
            "file_path": str(out_path),
            "filename": out_path.name,
            "size_bytes": out_path.stat().st_size,
            "verified_openable": True,
            "paragraph_count": para_count,
            "created_at": now_iso(),
        }

    def export_pdf(
        self,
        manuscript: dict[str, Any],
        journal_profile: dict[str, Any],
    ) -> dict[str, Any]:
        """Generate a readable multi-page formatted PDF matching journal profile (1 or 2 columns) and verify with pypdf."""
        formatted = JournalFormattingEngine.format_manuscript(manuscript, journal_profile)
        ms_id = manuscript.get("manuscript_id") or "manuscript"
        export_id = f"exp_pdf_{uuid.uuid4().hex[:8]}"
        out_path = self._ms_export_dir(ms_id) / f"{ms_id}_{export_id}.pdf"

        layout = formatted.get("layout_config") or {}
        if isinstance(layout, dict) and "formatting_requirements" in layout:
            layout = layout["formatting_requirements"]
        margins = layout.get("margins_inches") or {}
        page_dim = str(layout.get("page_dimensions") or "Letter").lower()
        pagesize = A4 if "a4" in page_dim else letter
        is_two_col = (int(layout.get("column_layout") or 1) == 2 or journal_profile.get("publisher_id") == "ieee")

        font_sz = float(layout.get("font_size_pt") or (9.5 if is_two_col else 10.5))
        line_spacing_mult = float(layout.get("line_spacing") or (1.2 if is_two_col else 1.35))
        leading = font_sz * line_spacing_mult

        styles = getSampleStyleSheet()
        alignment_str = str(layout.get("text_alignment") or "justify").lower()
        pdf_align = TA_JUSTIFY if "justify" in alignment_str else TA_LEFT

        top_m = float(margins.get("top", 0.75)) * inch
        bot_m = float(margins.get("bottom", 0.85)) * inch
        left_m = float(margins.get("left", 0.7 if is_two_col else 0.75)) * inch
        right_m = float(margins.get("right", 0.7 if is_two_col else 0.75)) * inch

        journal_label = formatted.get("journal_name") or "ResearchMind"

        def _draw_footer(canvas_obj, doc_obj):
            canvas_obj.saveState()
            canvas_obj.setFont("Times-Roman", 8)
            canvas_obj.drawString(left_m, 0.45 * inch, journal_label[:70])
            canvas_obj.drawRightString(pagesize[0] - right_m, 0.45 * inch, f"Page {doc_obj.page}")
            canvas_obj.restoreState()

        title_style = ParagraphStyle(
            "RMTitle", parent=styles["Title"], fontName="Times-Bold",
            fontSize=18 if is_two_col else 15, leading=22 if is_two_col else 19,
            spaceAfter=6, alignment=TA_CENTER if is_two_col else TA_LEFT,
        )
        author_style = ParagraphStyle(
            "RMAuthor", parent=styles["Normal"], fontName="Times-Roman",
            fontSize=10, leading=13, spaceAfter=2, alignment=TA_CENTER if is_two_col else TA_LEFT,
        )
        affil_style = ParagraphStyle(
            "RMAffil", parent=styles["Normal"], fontName="Times-Italic",
            fontSize=9, leading=12, spaceAfter=4, alignment=TA_CENTER if is_two_col else TA_LEFT,
        )
        h1_style = ParagraphStyle(
            "RMH1", parent=styles["Heading1"], fontName="Times-Bold",
            fontSize=10 if is_two_col else 12, leading=12.5 if is_two_col else 15,
            spaceBefore=8, spaceAfter=3, alignment=TA_CENTER if is_two_col else TA_LEFT,
        )
        h2_style = ParagraphStyle(
            "RMH2", parent=styles["Heading2"], fontName="Times-BoldItalic",
            fontSize=9.5 if is_two_col else 10.5, leading=12 if is_two_col else 13.5,
            spaceBefore=6, spaceAfter=2.5,
        )
        h3_style = ParagraphStyle(
            "RMH3", parent=styles["Heading3"], fontName="Times-Bold",
            fontSize=9 if is_two_col else 9.5, leading=11.5 if is_two_col else 12.5,
            spaceBefore=5, spaceAfter=2,
        )
        body_style = ParagraphStyle(
            "RMBody", parent=styles["Normal"], fontName="Times-Roman",
            fontSize=font_sz, leading=leading, spaceAfter=4, alignment=pdf_align,
        )
        table_hdr_style = ParagraphStyle(
            "RMTableHdr", parent=styles["Normal"], fontName="Times-Bold",
            fontSize=7.5 if is_two_col else 8.5, leading=9.5 if is_two_col else 11,
        )
        table_cell_style = ParagraphStyle(
            "RMTableCell", parent=styles["Normal"], fontName="Times-Roman",
            fontSize=7 if is_two_col else 8, leading=9 if is_two_col else 10.5,
        )

        story = []
        if is_two_col:
            story.append(NextPageTemplate("TwoCol"))

        # Title & Author Block
        story.append(Paragraph(self._html_escape(formatted.get("title") or "Research Manuscript"), title_style))
        authors = formatted.get("authors") or []
        if authors:
            author_lines = self._format_author_lines(authors)
            for line_idx, aline in enumerate(author_lines):
                st = author_style if line_idx == 0 else affil_style
                clean_line = re.sub(r"</?sup>", "", aline)
                story.append(Paragraph(clean_line, st))

        if is_two_col:
            story.append(FrameBreak())
        else:
            story.append(Spacer(1, 0.12 * inch))

        usable_w = pagesize[0] - left_m - right_m
        gutter = 0.22 * inch
        col_w = (usable_w - gutter) / 2 if is_two_col else usable_w

        for sec in formatted["formatted_sections"]:
            sid = sec["section_id"]
            if sid == "title":
                continue
            heading = sec["formatted_heading"]
            body = strip_redundant_leading_heading(sec["formatted_content"] or "", heading)

            if sid == "abstract" and is_two_col:
                story.append(Paragraph(f"<b><i>Abstract</i>—</b>{self._md_to_html_inline(body.strip())}", body_style))
                continue
            elif sid == "keywords" and is_two_col:
                story.append(Paragraph(f"<b><i>Index Terms</i>—</b>{self._md_to_html_inline(body.strip())}", body_style))
                story.append(Spacer(1, 0.08 * inch))
                continue

            story.append(Paragraph(self._html_escape(heading), h1_style))
            for block in [b.strip() for b in re.split(r"\n\s*\n", body) if b.strip()]:
                if self._is_markdown_table(block):
                    table_rows = self._parse_markdown_table(block)
                    if table_rows:
                        num_cols = max(len(r) for r in table_rows)
                        table_data = []
                        for r_idx, row in enumerate(table_rows):
                            row_cells = []
                            for c_idx in range(num_cols):
                                cell_val = row[c_idx] if c_idx < len(row) else ""
                                st = table_hdr_style if r_idx == 0 else table_cell_style
                                row_cells.append(Paragraph(self._md_to_html_inline(cell_val), st))
                            table_data.append(row_cells)
                        cell_w = col_w / max(1, num_cols)
                        t = Table(table_data, colWidths=[cell_w] * num_cols)
                        t.setStyle(TableStyle([
                            ('LINEABOVE', (0, 0), (-1, 0), 1.0, colors.black),
                            ('LINEBELOW', (0, 0), (-1, 0), 0.6, colors.black),
                            ('LINEBELOW', (0, -1), (-1, -1), 1.0, colors.black),
                            ('TOPPADDING', (0, 0), (-1, -1), 2.5),
                            ('BOTTOMPADDING', (0, 0), (-1, -1), 2.5),
                            ('LEFTPADDING', (0, 0), (-1, -1), 3),
                            ('RIGHTPADDING', (0, 0), (-1, -1), 3),
                            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                        ]))
                        story.append(Spacer(1, 0.04 * inch))
                        story.append(t)
                        story.append(Spacer(1, 0.06 * inch))
                elif block.startswith("###"):
                    lines_b = block.splitlines()
                    st_h = h3_style if lines_b[0].strip().startswith("####") else h2_style
                    story.append(Paragraph(self._html_escape(self._clean_markdown_line(lines_b[0])), st_h))
                    rest_b = "\n".join(lines_b[1:]).strip()
                    if rest_b:
                        story.append(Paragraph(self._md_to_html_inline(self._clean_markdown_heading_only(rest_b)), body_style))
                else:
                    story.append(Paragraph(self._md_to_html_inline(self._clean_markdown_heading_only(block)), body_style))

        for decl in formatted.get("declarations_to_include") or []:
            story.append(Paragraph(self._html_escape(decl["heading"].upper() if is_two_col else decl["heading"]), h1_style))
            story.append(Paragraph(self._html_escape(decl["text"]), body_style))

        if is_two_col:
            usable_h = pagesize[1] - top_m - bot_m
            title_h = 1.85 * inch
            f_title = Frame(left_m, pagesize[1] - top_m - title_h, usable_w, title_h, id="title_frame", leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
            f_col1_p1 = Frame(left_m, bot_m, col_w, usable_h - title_h - 0.12 * inch, id="c1_p1", leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
            f_col2_p1 = Frame(left_m + col_w + gutter, bot_m, col_w, usable_h - title_h - 0.12 * inch, id="c2_p1", leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)

            f_col1_rest = Frame(left_m, bot_m, col_w, usable_h, id="c1_rest", leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
            f_col2_rest = Frame(left_m + col_w + gutter, bot_m, col_w, usable_h, id="c2_rest", leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)

            tpl_first = PageTemplate(id="FirstPage", frames=[f_title, f_col1_p1, f_col2_p1], onPage=_draw_footer)
            tpl_rest = PageTemplate(id="TwoCol", frames=[f_col1_rest, f_col2_rest], onPage=_draw_footer)

            doc = BaseDocTemplate(str(out_path), pagesize=pagesize)
            doc.addPageTemplates([tpl_first, tpl_rest])
            doc.build(story)
        else:
            doc = SimpleDocTemplate(
                str(out_path),
                pagesize=pagesize,
                topMargin=top_m,
                bottomMargin=bot_m,
                leftMargin=left_m,
                rightMargin=right_m,
            )
            doc.build(story, onFirstPage=_draw_footer, onLaterPages=_draw_footer)

        # Verify PDF readability & page count via pypdf
        reader = PdfReader(str(out_path))
        page_count = len(reader.pages)
        first_text = reader.pages[0].extract_text() if page_count > 0 else ""
        if page_count == 0 or not (first_text or "").strip():
            raise RuntimeError("PDF verification failed: generated PDF is empty or unreadable.")

        page_limit = (journal_profile.get("formatting_requirements") or {}).get("manuscript_requirements", {}).get("page_limit")
        page_overflow = bool(page_limit and page_count > int(page_limit))

        return {
            "export_id": export_id,
            "manuscript_id": ms_id,
            "format": "pdf",
            "journal_id": journal_profile.get("journal_id"),
            "journal_name": journal_profile.get("journal_name"),
            "file_path": str(out_path),
            "filename": out_path.name,
            "size_bytes": out_path.stat().st_size,
            "verified_readable": True,
            "page_count": page_count,
            "page_overflow_warning": f"PDF page count ({page_count}) exceeds limit ({page_limit})." if page_overflow else None,
            "created_at": now_iso(),
        }

    @staticmethod
    def _escape_tex(text: str) -> str:
        t = text or ""
        replacements = {
            "\\": r"\textbackslash{}",
            "{": r"\{",
            "}": r"\}",
            "&": r"\&",
            "%": r"\%",
            "#": r"\#",
            "_": r"\_",
            "^": r"\textasciicircum{}",
            "~": r"\textasciitilde{}",
        }
        pattern = re.compile("|".join(re.escape(k) for k in replacements))
        return pattern.sub(lambda m: replacements[m.group(0)], t)

    @staticmethod
    def _cite_tokens_to_tex(text: str) -> str:
        """Convert [1], [1, 2], [1], [2], and [1-3] bracket markers into valid \\cite{...} commands."""
        def _expand_list(nums_str: str) -> str:
            keys: list[str] = []
            for part in re.split(r"\s*,\s*", nums_str):
                part = part.strip().strip("[]")
                m_range = re.match(r"^(\d+)\s*[-–]\s*(\d+)$", part)
                if m_range:
                    a, b = int(m_range.group(1)), int(m_range.group(2))
                    if a <= b and (b - a) <= 20:
                        keys.extend(f"ref{k}" for k in range(a, b + 1))
                elif part.isdigit():
                    keys.append(f"ref{part}")
            return f"\\cite{{{','.join(keys)}}}" if keys else nums_str

        # Merge adjacent bracket citations like [11], [13], [14] into one \cite{ref11,ref13,ref14}
        t = re.sub(
            r"\[(\d+)\](?:\s*,\s*\[(\d+)\])+",
            lambda m: "\\cite{" + ",".join(f"ref{n}" for n in re.findall(r"\d+", m.group(0))) + "}",
            text,
        )
        # Convert comma/range groups inside brackets [1, 2] or [1-3]
        t = re.sub(
            r"\[(\d+(?:\s*[-–]\s*\d+)?(?:\s*,\s*\d+(?:\s*[-–]\s*\d+)?)*)\]",
            lambda m: _expand_list(m.group(1)),
            t,
        )
        return t

    @classmethod
    def _inline_md_to_tex(cls, text: str) -> str:
        """Escape LaTeX prose safely while preserving $...$ / $$...$$ math and converting bold/italic/code/citations."""
        stashed, math_spans = cls._stash_math_spans(text or "", normalize_display_tex=True)
        code_spans: list[str] = []

        def _stash_code(m: re.Match[str]) -> str:
            idx_c = len(code_spans)
            code_spans.append(f"\\texttt{{{cls._escape_tex(m.group(1))}}}")
            return f"\x00CODESPAN{idx_c}\x00"

        with_codes = re.sub(r"`([^`\n]+)`", _stash_code, stashed)
        seg = cls._escape_tex(with_codes)
        seg = re.sub(r"\*\*(.+?)\*\*", lambda m: f"\\textbf{{{m.group(1)}}}", seg)
        seg = re.sub(r"(?<!\*)\*([^*\n]+?)\*(?!\*)", lambda m: f"\\textit{{{m.group(1)}}}", seg)
        seg = cls._cite_tokens_to_tex(seg)
        for idx_c, code_tex in enumerate(code_spans):
            seg = seg.replace(f"\x00CODESPAN{idx_c}\x00", code_tex)
        for idx_m, math_tex in enumerate(math_spans):
            seg = seg.replace(f"\x00MATHSPAN{idx_m}\x00", math_tex)
        return seg.replace("`", "\\textasciigrave{}")

    @classmethod
    def _markdown_to_tex(cls, body: str) -> str:
        """Convert markdown section body (headings, tables, lists, equations, citations) cleanly into LaTeX."""
        blocks = [b.strip() for b in re.split(r"\n\s*\n", body or "") if b.strip()]
        out_blocks: list[str] = []
        table_idx = 0

        for block in blocks:
            if cls._is_markdown_table(block):
                table_idx += 1
                rows = cls._parse_markdown_table(block)
                if not rows:
                    continue
                num_cols = max(len(r) for r in rows)
                col_spec = "l" + ("c" * max(0, num_cols - 1))
                tlines = [
                    "\\begin{table}[t]",
                    "\\centering",
                    f"\\caption{{Empirical Summary Table {table_idx}}}",
                    f"\\begin{{tabular}}{{{col_spec}}}",
                    "\\toprule",
                ]
                for r_idx, row in enumerate(rows):
                    cells = [cls._inline_md_to_tex(row[c] if c < len(row) else "") for c in range(num_cols)]
                    tlines.append(" & ".join(cells) + " \\\\")
                    if r_idx == 0:
                        tlines.append("\\midrule")
                tlines.extend(["\\bottomrule", "\\end{tabular}", "\\end{table}"])
                out_blocks.append("\n".join(tlines))
                continue

            lines = block.splitlines()
            first = lines[0].strip()
            # Handle blocks starting with ### / #### / ##### subheadings (followed optionally by prose lines)
            m_sub = re.match(r"^(#{3,6})\s+(.+)$", first)
            if m_sub:
                hashes, title_raw = m_sub.group(1), m_sub.group(2).strip()
                cmd = "\\subsubsection" if len(hashes) >= 5 else "\\subsection"
                out_blocks.append(f"{cmd}{{{cls._inline_md_to_tex(title_raw)}}}")
                rest = "\n".join(lines[1:]).strip()
                if rest:
                    out_blocks.append(cls._markdown_to_tex(rest))
                continue

            # Split block into contiguous prose, bullet-list, and ordered-list runs
            runs: list[tuple[str, list[str]]] = []
            for ln in lines:
                s = ln.strip()
                if not s:
                    continue
                if re.match(r"^[-*]\s+", s):
                    kind = "ul"
                elif re.match(r"^\d+\.\s+", s):
                    kind = "ol"
                else:
                    kind = "p"
                if runs and runs[-1][0] == kind:
                    runs[-1][1].append(s)
                else:
                    runs.append((kind, [s]))

            if any(k in ("ul", "ol") for k, _ in runs):
                for kind, rlines in runs:
                    if kind == "ul":
                        items = [
                            "  \\item " + cls._inline_md_to_tex(re.sub(r"^[-*]\s+", "", item))
                            for item in rlines
                        ]
                        out_blocks.append("\\begin{itemize}\n" + "\n".join(items) + "\n\\end{itemize}")
                    elif kind == "ol":
                        items = [
                            "  \\item " + cls._inline_md_to_tex(re.sub(r"^\d+\.\s+", "", item))
                            for item in rlines
                        ]
                        out_blocks.append("\\begin{enumerate}\n" + "\n".join(items) + "\n\\end{enumerate}")
                    else:
                        out_blocks.append(cls._inline_md_to_tex(" ".join(rlines)))
                continue

            out_blocks.append(cls._inline_md_to_tex(block))

        return "\n\n".join(out_blocks)

    @staticmethod
    def _check_latex_class_available(latex_class: str) -> dict[str, Any]:
        pdflatex = shutil.which("pdflatex")
        cls_available = False
        if shutil.which("kpsewhich"):
            try:
                proc = subprocess.run(
                    ["kpsewhich", f"{latex_class}.cls"],
                    capture_output=True, text=True, timeout=3, check=False,
                )
                cls_available = proc.returncode == 0 and bool(proc.stdout.strip())
            except Exception:
                cls_available = False
        return {
            "pdflatex_installed": bool(pdflatex),
            "required_class": f"{latex_class}.cls",
            "required_class_available": cls_available,
            "can_compile_locally": bool(pdflatex and cls_available),
        }

    def export_latex_project(
        self,
        manuscript: dict[str, Any],
        journal_profile: dict[str, Any],
    ) -> dict[str, Any]:
        """Generate a complete self-contained LaTeX ZIP bundle (main.tex, references.bib, README.md)."""
        formatted = JournalFormattingEngine.format_manuscript(manuscript, journal_profile)
        ms_id = manuscript.get("manuscript_id") or "manuscript"
        export_id = f"exp_tex_{uuid.uuid4().hex[:8]}"
        out_zip = self._ms_export_dir(ms_id) / f"{ms_id}_{export_id}_latex.zip"

        latex_class = journal_profile.get("latex_class") or "article"
        cols = (formatted.get("layout_config") or {}).get("column_layout") or 1
        cls_opts = "journal,twocolumn" if (latex_class == "IEEEtran" and cols == 2) else ("preprint,11pt" if latex_class == "elsarticle" else "11pt")
        cit_style = formatted.get("citation_style") or "ieee"
        bib_style = "IEEEtran" if cit_style == "ieee" else ("apalike" if "apa" in cit_style else "plainnat")

        # Generate references.bib from verified citation records
        bib_entries: list[str] = []
        sources = manuscript.get("citations") or []
        for idx, s in enumerate(sources, start=1):
            key = f"ref{idx}"
            authors = " and ".join(s.get("authors") or ["Unknown"]).replace("&", "\\&")
            title = str(s.get("title") or "Untitled").replace("{", "").replace("}", "").replace("&", "\\&")
            year = str(s.get("publication_year") or s.get("year") or "n.d.")
            journal = str(s.get("journal") or s.get("venue") or "").strip().replace("&", "\\&")
            raw_doi = str(s.get("doi") or "").strip()
            doi = raw_doi
            if doi.startswith("https://doi.org/"):
                doi = doi[len("https://doi.org/"):]
            elif doi.startswith("http://doi.org/"):
                doi = doi[len("http://doi.org/"):]
            entry = [f"@article{{{key},", f"  author = {{{authors}}},", f"  title = {{{{{title}}}}},"]
            if journal:
                entry.append(f"  journal = {{{journal}}},")
            entry.append(f"  year = {{{year}}},")
            if doi:
                entry.append(f"  doi = {{{doi}}},")
            entry.append("}")
            bib_entries.append("\n".join(entry))
        bib_text = "\n\n".join(bib_entries) if bib_entries else "% No citations registered yet."

        # Build main.tex cleanly
        tex_lines = [
            f"\\documentclass[{cls_opts}]{{{latex_class}}}",
            "\\usepackage[utf8]{inputenc}",
            "\\usepackage[T1]{fontenc}",
            "\\usepackage{amsmath,amssymb,booktabs,graphicx,hyperref,microtype}",
            "",
            f"\\title{{{self._escape_tex(formatted.get('title') or 'Research Manuscript')}}}",
        ]
        authors = formatted.get("authors") or []
        if authors:
            author_blocks = []
            for a in authors:
                if not isinstance(a, dict):
                    continue
                nm = self._escape_tex(a.get("name", ""))
                aff = self._escape_tex(a.get("affiliation", ""))
                author_blocks.append(f"{nm}\\\\\\small {aff}" if aff else nm)
            auth_str = " \\and ".join(author_blocks) if author_blocks else "ResearchMind Author"
            tex_lines.append(f"\\author{{{auth_str}}}")
        else:
            tex_lines.append("\\author{ResearchMind Author}")
        tex_lines.extend(["", "\\begin{document}", "\\maketitle", ""])

        for sec in formatted["formatted_sections"]:
            sid = sec["section_id"]
            if sid in ("title", "references"):
                continue
            body_clean = strip_redundant_leading_heading(sec["formatted_content"] or "", sec["formatted_heading"])
            body_tex = self._markdown_to_tex(body_clean)
            if sid == "abstract":
                tex_lines.extend(["\\begin{abstract}", body_tex, "\\end{abstract}", ""])
            elif sid == "keywords":
                kw_body = re.sub(r"^(?:Index\s+Terms|Keywords)\s*[:—-]\s*", "", body_tex, flags=re.I).strip()
                if latex_class == "IEEEtran":
                    tex_lines.extend(["\\begin{IEEEkeywords}", kw_body, "\\end{IEEEkeywords}", ""])
                else:
                    tex_lines.extend([f"\\paragraph*{{Keywords:}} {kw_body}", ""])
            else:
                sec_name = re.sub(r"^(?:[IVX]+|\d+)[\.\s]+", "", sec["formatted_heading"]).strip()
                tex_lines.extend([f"\\section{{{self._escape_tex(sec_name)}}}", body_tex, ""])

        for decl in formatted.get("declarations_to_include") or []:
            tex_lines.extend([f"\\section*{{{self._escape_tex(decl['heading'])}}}", self._escape_tex(decl["text"]), ""])

        tex_lines.extend([
            f"\\bibliographystyle{{{bib_style}}}",
            "\\bibliography{references}",
            "\\end{document}",
        ])
        main_tex = "\n".join(tex_lines)

        compiler_check = self._check_latex_class_available(latex_class)
        readme = "\n".join([
            f"# LaTeX Project Export — {formatted.get('journal_name')}",
            f"- Document class: `{latex_class}`",
            f"- Bibliography style: `{bib_style}` (`references.bib` included)",
            f"- Local compiler available: {compiler_check['can_compile_locally']}",
            "",
            "## Compile Instructions",
            "```bash",
            "pdflatex main.tex",
            "bibtex main",
            "pdflatex main.tex",
            "pdflatex main.tex",
            "```",
            "" if compiler_check["required_class_available"] else f"NOTE: `{latex_class}.cls` was not detected locally. Obtain the official class file from {journal_profile.get('author_guidelines_url') or 'the publisher website'} before compiling.",
        ])

        with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("main.tex", main_tex)
            zf.writestr("references.bib", bib_text)
            zf.writestr("README.md", readme)
            zf.writestr("figures/.keep", "Place high-resolution figures (>=300 DPI) here.\n")
            zf.writestr("tables/.keep", "Place external LaTeX table fragments here.\n")

        zcheck = validate_zip_archive(out_zip)
        if not zcheck["valid"]:
            raise RuntimeError(f"Generated LaTeX ZIP failed integrity check: {zcheck['reason']}")

        return {
            "export_id": export_id,
            "manuscript_id": ms_id,
            "format": "latex",
            "journal_id": journal_profile.get("journal_id"),
            "journal_name": journal_profile.get("journal_name"),
            "file_path": str(out_zip),
            "filename": out_zip.name,
            "size_bytes": out_zip.stat().st_size,
            "latex_class": latex_class,
            "compiler_check": compiler_check,
            "zip_integrity_verified": True,
            "entries": zcheck["entries"],
            "created_at": now_iso(),
        }
