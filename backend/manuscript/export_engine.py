"""Multi-Format Academic Export Engine: DOCX, PDF & LaTeX Project (Step 8 Parts 8, 9 & 10)."""

from __future__ import annotations

import re
import shutil
import subprocess
import uuid
import zipfile
from pathlib import Path
from typing import Any

from docx import Document as DocxDocument
from docx.shared import Inches, Pt
from pypdf import PdfReader
from reportlab.lib.pagesizes import A4, letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

from backend.manuscript.journal_formatter import JournalFormattingEngine
from backend.manuscript.journal_models import now_iso
from backend.manuscript.journal_retrieval.source_validator import validate_zip_archive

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
    def _clean_markdown_line(text: str) -> str:
        """Strip simple markdown heading/bold markers cleanly for DOCX/PDF rendering without altering words/numbers."""
        t = re.sub(r"^#{1,6}\s+", "", (text or "").strip())
        t = t.replace("**", "")
        return t

    @staticmethod
    def _html_escape(text: str) -> str:
        return (text or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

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

        # Load base official DOCX template if provided and valid; otherwise build clean styled DOCX
        if template_docx_path and template_docx_path.is_file():
            doc = DocxDocument(str(template_docx_path))
        else:
            doc = DocxDocument()

        layout = formatted.get("layout_config") or {}
        margins = layout.get("margins_inches") or {}
        page_dim = str(layout.get("page_dimensions") or "Letter").lower()
        for section in doc.sections:
            if "a4" in page_dim:
                section.page_width = Inches(8.27)
                section.page_height = Inches(11.69)
            else:
                section.page_width = Inches(8.5)
                section.page_height = Inches(11.0)
            section.top_margin = Inches(float(margins.get("top", 0.75)))
            section.bottom_margin = Inches(float(margins.get("bottom", 1.0)))
            section.left_margin = Inches(float(margins.get("left", 0.75)))
            section.right_margin = Inches(float(margins.get("right", 0.75)))

        normal_style = doc.styles["Normal"]
        normal_style.font.name = str(layout.get("font_family") or "Times New Roman")
        normal_style.font.size = Pt(float(layout.get("font_size_pt") or 11))

        # Title & Author Block
        doc.add_heading(formatted.get("title") or "Research Manuscript", level=0)
        authors = formatted.get("authors") or []
        if authors:
            author_line = "; ".join(
                f"{a.get('name', '')} ({a.get('affiliation', '')})".strip(" ()")
                for a in authors if isinstance(a, dict)
            )
            if author_line:
                doc.add_paragraph(author_line)

        # Sections
        for sec in formatted["formatted_sections"]:
            sid = sec["section_id"]
            if sid == "title":
                continue
            doc.add_heading(sec["formatted_heading"], level=1)
            body = sec["formatted_content"] or ""
            for block in [b.strip() for b in re.split(r"\n\s*\n", body) if b.strip()]:
                if block.startswith("###"):
                    doc.add_heading(self._clean_markdown_line(block), level=2)
                else:
                    doc.add_paragraph(self._clean_markdown_line(block))

        for decl in formatted.get("declarations_to_include") or []:
            doc.add_heading(decl["heading"], level=1)
            doc.add_paragraph(decl["text"])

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
        """Generate a readable multi-page formatted PDF and verify it cleanly with pypdf."""
        formatted = JournalFormattingEngine.format_manuscript(manuscript, journal_profile)
        ms_id = manuscript.get("manuscript_id") or "manuscript"
        export_id = f"exp_pdf_{uuid.uuid4().hex[:8]}"
        out_path = self._ms_export_dir(ms_id) / f"{ms_id}_{export_id}.pdf"

        layout = formatted.get("layout_config") or {}
        margins = layout.get("margins_inches") or {}
        page_dim = str(layout.get("page_dimensions") or "Letter").lower()
        pagesize = A4 if "a4" in page_dim else letter
        font_sz = float(layout.get("font_size_pt") or 10.5)
        leading = font_sz * float(layout.get("line_spacing") or 1.35)

        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            "RMTitle", parent=styles["Title"], fontName="Times-Bold", fontSize=16, leading=20, spaceAfter=10
        )
        h1_style = ParagraphStyle(
            "RMH1", parent=styles["Heading1"], fontName="Times-Bold", fontSize=12.5, leading=16, spaceBefore=12, spaceAfter=4
        )
        h2_style = ParagraphStyle(
            "RMH2", parent=styles["Heading2"], fontName="Times-BoldItalic", fontSize=11, leading=14, spaceBefore=8, spaceAfter=3
        )
        body_style = ParagraphStyle(
            "RMBody", parent=styles["Normal"], fontName="Times-Roman", fontSize=font_sz, leading=leading, spaceAfter=6
        )

        story = [Paragraph(self._html_escape(formatted.get("title") or "Research Manuscript"), title_style)]
        authors = formatted.get("authors") or []
        if authors:
            aline = "; ".join(f"{a.get('name', '')} ({a.get('affiliation', '')})".strip(" ()") for a in authors if isinstance(a, dict))
            if aline:
                story.append(Paragraph(self._html_escape(aline), body_style))
        story.append(Spacer(1, 0.12 * inch))

        for sec in formatted["formatted_sections"]:
            if sec["section_id"] == "title":
                continue
            story.append(Paragraph(self._html_escape(sec["formatted_heading"]), h1_style))
            body = sec["formatted_content"] or ""
            for block in [b.strip() for b in re.split(r"\n\s*\n", body) if b.strip()]:
                if block.startswith("###"):
                    story.append(Paragraph(self._html_escape(self._clean_markdown_line(block)), h2_style))
                else:
                    story.append(Paragraph(self._html_escape(self._clean_markdown_line(block)), body_style))

        for decl in formatted.get("declarations_to_include") or []:
            story.append(Paragraph(self._html_escape(decl["heading"]), h1_style))
            story.append(Paragraph(self._html_escape(decl["text"]), body_style))

        journal_label = formatted.get("journal_name") or "ResearchMind"

        def _draw_footer(canvas_obj, doc_obj):
            canvas_obj.saveState()
            canvas_obj.setFont("Times-Roman", 8.5)
            canvas_obj.drawString(doc_obj.leftMargin, 0.45 * inch, journal_label[:65])
            canvas_obj.drawRightString(pagesize[0] - doc_obj.rightMargin, 0.45 * inch, f"Page {doc_obj.page}")
            canvas_obj.restoreState()

        doc = SimpleDocTemplate(
            str(out_path),
            pagesize=pagesize,
            topMargin=float(margins.get("top", 0.75)) * inch,
            bottomMargin=float(margins.get("bottom", 0.85)) * inch,
            leftMargin=float(margins.get("left", 0.75)) * inch,
            rightMargin=float(margins.get("right", 0.75)) * inch,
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
        t = (text or "")
        for ch, esc in (("\\", "\\textbackslash{}"), ("&", "\\&"), ("%", "\\%"), ("#", "\\#"), ("_", "\\_")):
            t = t.replace(ch, esc)
        return t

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
            authors = " and ".join(s.get("authors") or ["Unknown"])
            title = str(s.get("title") or "Untitled").replace("{", "").replace("}", "")
            year = str(s.get("publication_year") or s.get("year") or "n.d.")
            journal = str(s.get("journal") or s.get("venue") or "").strip()
            doi = str(s.get("doi") or "").strip()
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
            "\\usepackage{amsmath,amssymb,graphicx,hyperref}",
            "",
            f"\\title{{{self._escape_tex(formatted.get('title') or 'Research Manuscript')}}}",
        ]
        authors = formatted.get("authors") or []
        if authors:
            auth_str = " \\and ".join(self._escape_tex(a.get("name", "")) for a in authors if isinstance(a, dict))
            tex_lines.append(f"\\author{{{auth_str}}}")
        else:
            tex_lines.append("\\author{ResearchMind Author}")
        tex_lines.extend(["", "\\begin{document}", "\\maketitle", ""])

        for sec in formatted["formatted_sections"]:
            sid = sec["section_id"]
            if sid in ("title", "references"):
                continue
            body_clean = self._clean_markdown_line(sec["formatted_content"] or "")
            # Convert numeric citations [1] into \cite{ref1}
            body_tex = self._escape_tex(body_clean)
            body_tex = re.sub(r"\[(\d+)\]", lambda m: f"\\cite{{ref{m.group(1)}}}", body_tex)
            if sid == "abstract":
                tex_lines.extend(["\\begin{abstract}", body_tex, "\\end{abstract}", ""])
            elif sid == "keywords":
                tex_lines.extend([f"\\paragraph*{{Keywords:}} {body_tex.replace('Keywords:', '').strip()}", ""])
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
