"""Unit Tests for Step 8 Formatting Engine, Citation Styles, DOCX/PDF/LaTeX Export & Readiness."""

from __future__ import annotations

import tempfile
import unittest
import zipfile
from pathlib import Path

from docx import Document as DocxDocument
from pypdf import PdfReader

from backend.manuscript.export_engine import ExportEngine
from backend.manuscript.journal_formatter import CitationStyleEngine, JournalFormattingEngine
from backend.manuscript.journal_registry import JournalManager
from backend.manuscript.manuscript_manager import ManuscriptManager
from backend.manuscript.submission_validator import SubmissionReadinessValidator


def _build_export_test_manuscript(mgr: ManuscriptManager) -> dict:
    ms = mgr.create_manuscript({
        "title": "Topological Quantum Graph Pooling for Cross-Camera Diabetic Retinopathy Grading",
        "topic": "Diabetic Retinopathy Grading",
        "domain": "Medical AI",
        "keywords": ["diabetic retinopathy", "quantum graph pooling", "Messidor-2", "cross-camera generalization"],
        "problem_statement": "Cross-camera domain shift reduces DR grading reliability.",
        "paper_type": "Original Research Paper",
        "target_publisher": "IEEE",
        "author_info": [{"name": "A. Researcher", "affiliation": "AI Medical Lab"}],
        "experimental_status": "completed",
        "experiment_results": [{"result_id": "r1", "metrics": {"qwk": 0.914, "roc_auc": 0.952}}],
        "citations": [
            {
                "title": "Hybrid QNN for Fundus Images",
                "authors": ["J. Doe", "B. Lee"],
                "publication_year": 2024,
                "journal": "IEEE Trans. Med. Imaging",
                "doi": "10.1109/tmi.2024.0001",
            },
            {
                "title": "Graph Pooling in Ophthalmology",
                "authors": ["M. Patel"],
                "publication_year": 2023,
                "journal": "Medical Image Analysis",
                "doi": "10.1016/j.media.2023.102",
            },
        ],
    })
    mid = ms["manuscript_id"]
    abs_words = " ".join(["Retinal cross-camera grading problem and topological quantum graph pooling evaluation summary word."] * 22)
    mgr.update_section(mid, "abstract", abs_words)
    mgr.update_section(mid, "introduction", "Retinal vasculature graphs improve invariance [1, 2]. Our approach preserves lesion topology.")
    mgr.update_section(mid, "related-work-literature-review", "Prior work introduced QNN fundus models [1] and graph pooling [2].")
    mgr.update_section(mid, "research-gap", "Existing models lose precision under unseen cameras [1].")
    mgr.update_section(mid, "proposed-methodology", "Topological quantum graph pooling over vascular connectivity matrices with $E = mc^2$.")
    mgr.update_section(mid, "results-and-experimental-analysis", "On Messidor-2 evaluation, QWK reached 0.914 and ROC-AUC reached 0.952.")
    mgr.update_section(mid, "discussion", "Findings confirm vascular topology aids cross-camera generalization [1].")
    mgr.update_section(mid, "limitations", "Limited to two retrospective cohorts.")
    mgr.update_section(mid, "conclusion", "Topological quantum graph pooling achieved robust generalization. Data Availability and Competing Interest declared.")
    return mgr.get_manuscript(mid)


class TestStep8FormattingAndExport(unittest.TestCase):
    """Covers Part 16 Scenarios 17-21, 27, and 28."""

    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        root = Path(self.tmpdir.name)
        self.mgr = ManuscriptManager(storage_dir=root / "ms")
        self.jm = JournalManager(storage_dir=root / "reg")
        self.exporter = ExportEngine(export_dir=root / "exports")
        self.ms = _build_export_test_manuscript(self.mgr)

    def tearDown(self):
        self.tmpdir.cleanup()

    # 17 & 28: Citation formatting across styles & strict scientific content preservation
    def test_17_28_citation_formatting_and_content_preservation(self):
        sources = self.ms["citations"]
        txt = "Prior work [1, 2] established baselines [1]."
        apa_txt = CitationStyleEngine.format_in_text_citations(txt, sources, style="apa")
        self.assertIn("(Doe et al., 2024; Patel, 2023)", apa_txt)

        bib_apa = CitationStyleEngine.format_bibliography(sources, style="apa", ordering="alphabetical")
        self.assertEqual(len(bib_apa["entries"]), 2)
        self.assertIn("10.1109/tmi.2024.0001", bib_apa["formatted_text"])

        ieee_j = self.jm.get_journal("ieee-transactions-generic")
        formatted = JournalFormattingEngine.format_manuscript(self.ms, ieee_j)
        self.assertTrue(formatted["scientific_content_preserved"])
        res_sec = next(s for s in formatted["formatted_sections"] if "result" in s["section_id"])
        # Exact experimental numbers & Roman IEEE heading applied without altering prose/numbers
        self.assertTrue(res_sec["formatted_heading"].isupper())
        self.assertIn("0.914", res_sec["formatted_content"])
        self.assertIn("0.952", res_sec["formatted_content"])

    # 18 & 27: Editable DOCX export verified by reopening via python-docx
    def test_18_27_docx_export_and_file_integrity(self):
        ieee_j = self.jm.get_journal("ieee-transactions-generic")
        rec = self.exporter.export_docx(self.ms, ieee_j)
        self.assertTrue(rec["verified_openable"])
        out_path = Path(rec["file_path"])
        self.assertTrue(out_path.is_file())
        reopened = DocxDocument(str(out_path))
        full_text = "\n".join(p.text for p in reopened.paragraphs)
        self.assertIn("Topological Quantum Graph Pooling", full_text)
        self.assertIn("0.914", full_text)
        self.assertIn("10.1109/tmi.2024.0001", full_text)

    # 19 & 27: Multi-page PDF export verified readable via pypdf
    def test_19_27_pdf_export_and_readability(self):
        elsevier_j = self.jm.get_journal("elsevier-aiim")
        rec = self.exporter.export_pdf(self.ms, elsevier_j)
        self.assertTrue(rec["verified_readable"])
        reader = PdfReader(rec["file_path"])
        self.assertGreaterEqual(len(reader.pages), 1)
        extracted = "\n".join(p.extract_text() or "" for p in reader.pages)
        self.assertIn("0.914", extracted)
        self.assertIn("Page 1", extracted)

    # 20 & 27: LaTeX project export verified ZIP + main.tex + references.bib + README
    def test_20_27_latex_project_export(self):
        ieee_j = self.jm.get_journal("ieee-transactions-generic")
        rec = self.exporter.export_latex_project(self.ms, ieee_j)
        self.assertTrue(rec["zip_integrity_verified"])
        self.assertEqual(rec["latex_class"], "IEEEtran")
        with zipfile.ZipFile(rec["file_path"], "r") as zf:
            names = set(zf.namelist())
            self.assertTrue({"main.tex", "references.bib", "README.md"}.issubset(names))
            tex = zf.read("main.tex").decode("utf-8")
            bib = zf.read("references.bib").decode("utf-8")
            self.assertIn("\\documentclass[journal,twocolumn]{IEEEtran}", tex)
            self.assertIn("\\cite{ref1}", tex)
            self.assertIn("10.1109/tmi.2024.0001", bib)

    # 21: Submission readiness validator
    def test_21_submission_readiness_validator(self):
        ieee_j = self.jm.get_journal("ieee-transactions-generic")
        rep = SubmissionReadinessValidator.validate(self.ms, ieee_j)
        self.assertIn(rep["overall_status"], ("Passed", "Needs Researcher Review", "Failed"))
        self.assertIn("does NOT guarantee scientific correctness", rep["disclaimer"])
        by_name = {c["check_name"]: c for c in rep["checks"]}
        self.assertEqual(by_name["Target Journal Selected"]["status"], "Passed")
        self.assertEqual(by_name["Author Information"]["status"], "Passed")


if __name__ == "__main__":
    unittest.main()
