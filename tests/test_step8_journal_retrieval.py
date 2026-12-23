"""Unit & Security Tests for Step 8 Discovery, Adapters, Extraction, Uploads & Retrieval Safety."""

from __future__ import annotations

import io
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import requests
from docx import Document as DocxDocument
from reportlab.pdfgen import canvas

from backend.manuscript.journal_models import build_journal_profile
from backend.manuscript.journal_registry import JournalManager
from backend.manuscript.journal_retrieval import JournalTemplateFetcher
from backend.manuscript.journal_retrieval.guideline_extractor import GuidelineExtractor
from backend.manuscript.journal_retrieval.source_validator import (
    validate_official_source,
    validate_safe_https_url,
    validate_zip_archive,
)
from backend.manuscript.journal_retrieval.template_downloader import SafeTemplateDownloader
from backend.manuscript.template_library import TemplateLibrary


def _make_docx_bytes(text: str = "Sample template body.") -> bytes:
    buf = io.BytesIO()
    doc = DocxDocument()
    doc.add_paragraph(text)
    doc.save(buf)
    return buf.getvalue()


def _make_pdf_bytes(text: str = "Abstract must not exceed 200 words. Two-column format at 300 dpi.") -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    c.drawString(72, 720, text)
    c.save()
    return buf.getvalue()


class _FakeStreamResponse:
    def __init__(self, content: bytes, status_code: int = 200, content_type: str = "text/html", headers: dict | None = None):
        self._content = content
        self.status_code = status_code
        self.ok = 200 <= status_code < 300
        self.headers = {"Content-Type": content_type, **(headers or {})}

    def iter_content(self, chunk_size: int = 65536):
        yield self._content

    def json(self):
        import json
        return json.loads(self._content.decode("utf-8"))


class TestStep8JournalRetrieval(unittest.TestCase):
    """Covers Part 16 Scenarios 1-16 and 22-26 with mocked external HTTP responses."""

    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        root = Path(self.tmpdir.name)
        self.jm = JournalManager(storage_dir=root / "registry")
        self.lib = TemplateLibrary(root_dir=root / "templates")
        self.dl = SafeTemplateDownloader(resolve_dns=False, timeout=5)
        self.fetcher = JournalTemplateFetcher(journal_manager=self.jm, downloader=self.dl, library=self.lib)

    def tearDown(self):
        self.tmpdir.cleanup()

    # 1 & 2: Publisher discovery & Journal search (local + mocked OpenAlex)
    def test_01_02_publisher_discovery_and_journal_search(self):
        pubs = self.jm.list_publishers()
        pub_ids = {p["publisher_id"] for p in pubs}
        self.assertTrue({"ieee", "elsevier", "springer", "wiley", "generic"}.issubset(pub_ids))

        # Extensible custom publisher
        custom = self.jm.register_publisher({"name": "Oxford University Press", "official_domains": ["academic.oup.com"]})
        self.assertEqual(custom["publisher_id"], "oxford-university-press")

        # Search by publisher, ISSN, domain
        res_issn = self.jm.search_journals(issn="0933-3657", include_openalex=False)
        self.assertEqual(len(res_issn), 1)
        self.assertEqual(res_issn[0]["journal_id"], "elsevier-aiim")

        # Mocked OpenAlex search discovery
        oa_payload = {
            "results": [
                {
                    "display_name": "Journal of Quantum Health Informatics",
                    "host_organization_name": "IEEE",
                    "homepage_url": "https://ieeexplore.ieee.org/xpl/RecentIssue.jsp?punumber=999999",
                    "issn": ["2168-2194"],
                    "issn_l": "2168-2194",
                    "topics": [{"display_name": "Medical AI"}],
                }
            ]
        }
        mock_oa_resp = MagicMock(ok=True)
        mock_oa_resp.json.return_value = oa_payload
        with patch("backend.manuscript.journal_registry.requests.get", return_value=mock_oa_resp):
            oa_found = self.jm.search_journals(query="Quantum Health", include_openalex=True)
        self.assertTrue(any(j["issn"] == "2168-2194" and j["publisher_id"] == "ieee" for j in oa_found))

    # 3: Official website & domain validation (never trust lookalike or filename alone)
    def test_03_official_source_validation(self):
        ok_ieee = validate_official_source(
            "https://journals.ieeeauthorcenter.ieee.org/templates/IEEEtran.zip",
            publisher_id="ieee",
            resolve_dns=False,
        )
        self.assertTrue(ok_ieee["allowed"])
        self.assertEqual(ok_ieee["verification_status"], "Official Source Verified")

        fake_lookalike = validate_official_source(
            "https://evil-ieee.org/IEEEtran_official.docx",
            publisher_id="ieee",
            resolve_dns=False,
        )
        self.assertFalse(fake_lookalike["allowed"])
        self.assertEqual(fake_lookalike["verification_status"], "Source Requires Review")

    # 4, 5, 6, 7: IEEE, Elsevier, Springer Nature, Wiley automatic retrieval adapters
    def test_04_05_06_07_all_four_publisher_adapters(self):
        docx_bytes = _make_docx_bytes("Abstract not exceed 220 words. Two-column format required. Data availability statement required.")

        for jid, html_url, dl_url in [
            ("ieee-transactions-generic", "https://journals.ieeeauthorcenter.ieee.org/create-your-ieee-journal-article/authoring-tools-and-templates/", "https://journals.ieeeauthorcenter.ieee.org/files/IEEEtran.docx"),
            ("elsevier-aiim", "https://www.elsevier.com/researcher/author/policies-and-guidelines/latex-instructions", "https://www.elsevier.com/files/elsarticle.docx"),
            ("springer-nature-scientific-reports", "https://www.springernature.com/gp/authors/campaigns/latex-author-support", "https://resource-cms.springernature.com/files/sn-jnl.docx"),
            ("wiley-generic-journal", "https://authorservices.wiley.com/author-resources/Journal-Authors/Prepare/manuscript-preparation-guidelines.html", "https://authorservices.wiley.com/files/wiley.docx"),
        ]:
            html_page = f'<html><body><p>Abstract must be 150-250 words.</p><a href="{dl_url}">Download Word Template</a></body></html>'.encode("utf-8")

            def _mock_get(url, **_kw):
                if url.endswith(".docx"):
                    return _FakeStreamResponse(docx_bytes, 200, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
                return _FakeStreamResponse(html_page, 200, "text/html")

            with patch("backend.manuscript.journal_retrieval.template_downloader.requests.get", side_effect=_mock_get):
                job = self.fetcher.retrieve(jid, retrieve_templates=True)

            self.assertEqual(job["verification_status"], "Official Source Verified")
            self.assertEqual(len(job["templates"]), 1)
            self.assertEqual(job["templates"][0]["source_type"], "official_retrieved")

    # 8 & 9: Journal without downloadable template (guidelines-only)
    def test_08_09_guidelines_only_journal_without_template_downloads(self):
        html_page = b"""
        <html><body>
          <h1>Author Instructions</h1>
          <p>Abstract must be 180 to 240 words. Double-column layout with 300 dpi figures and Data Availability statement required.</p>
        </body></html>
        """
        with patch(
            "backend.manuscript.journal_retrieval.template_downloader.requests.get",
            return_value=_FakeStreamResponse(html_page, 200, "text/html"),
        ):
            job = self.fetcher.retrieve("wiley-generic-journal", retrieve_templates=True)

        self.assertEqual(job["retrieval_status"], "No Official Template Found")
        self.assertEqual(job["templates"], [])
        rules = job["extracted_guidelines"]["formatting_requirements"]
        self.assertEqual(rules["manuscript_requirements"]["abstract_word_limit"], [180, 240])
        self.assertEqual(rules["formatting_requirements"]["column_layout"], 2)

    # 10, 11, 12: PDF, DOCX, LaTeX extraction
    def test_10_11_12_pdf_docx_and_latex_guideline_extraction(self):
        with tempfile.TemporaryDirectory() as td:
            pdir = Path(td)
            pdf_p = pdir / "guide.pdf"
            pdf_p.write_bytes(_make_pdf_bytes())
            pdf_res = GuidelineExtractor.extract_from_pdf(pdf_p)
            self.assertEqual(pdf_res["formatting_requirements"]["formatting_requirements"]["column_layout"], 2)

            docx_p = pdir / "tpl.docx"
            docx_p.write_bytes(_make_docx_bytes("Competing interest declaration required. APA 7 style."))
            docx_res = GuidelineExtractor.extract_from_docx(docx_p)
            self.assertEqual(docx_res["formatting_requirements"]["citation_and_references"]["citation_style"], "apa")

            tex_p = pdir / "main.tex"
            tex_p.write_text("\\documentclass[twocolumn,10pt]{IEEEtran}\n\\bibliographystyle{IEEEtran}\n\\begin{document}Hi\\end{document}", encoding="utf-8")
            tex_res = GuidelineExtractor.extract_from_latex(tex_p)
            self.assertEqual(tex_res["formatting_requirements"]["formatting_requirements"]["latex_class"], "IEEEtran")
            self.assertEqual(tex_res["formatting_requirements"]["formatting_requirements"]["font_size_pt"], 10)
            self.assertEqual(tex_res["formatting_requirements"]["formatting_requirements"]["column_layout"], 2)

    # 13, 14, 15, 16: Manual upload, invalid files, checksum dedupe, versioning
    def test_13_14_15_16_manual_upload_invalid_dedupe_and_versioning(self):
        # 14. Invalid extension / invalid signature rejected cleanly
        with self.assertRaises(ValueError):
            self.lib.upload_manual_template("generic", "j1", "malware.exe", b"MZ...")
        with self.assertRaises(ValueError):
            self.lib.upload_manual_template("generic", "j1", "fake.pdf", b"NOTAPDF")

        # 13. Valid manual DOCX upload labeled separately
        docx1 = _make_docx_bytes("First manual version")
        up1 = self.lib.upload_manual_template("ieee", "ieee-transactions-generic", "custom.docx", docx1)
        self.assertEqual(up1["source_type"], "manual_researcher_upload")
        self.assertFalse(up1["is_official"])
        self.assertEqual(up1["verification_status"], "Source Requires Review")

        # 15. Exact duplicate bytes detected cleanly via SHA-256
        dup = self.lib.upload_manual_template("ieee", "ieee-transactions-generic", "custom_copy.docx", docx1)
        self.assertTrue(dup["duplicate_detected"])
        self.assertEqual(dup["template_id"], up1["template_id"])

        # 16. Updated file creates version 2
        docx2 = _make_docx_bytes("Second manual version with APA style")
        up2 = self.lib.upload_manual_template("ieee", "ieee-transactions-generic", "custom_v2.docx", docx2)
        self.assertEqual(len(up2["versions"]), 2)
        self.assertEqual(up2["versions"][-1]["version_number"], 2)

    # 22, 23, 24, 25, 26: Security, Timeout, Broken URL, Unauthorized/CAPTCHA, SSRF, Zip-Slip
    def test_22_23_24_25_26_security_timeouts_errors_ssrf_and_zip_slip(self):
        # 25. SSRF protection rejects internal IPs, localhost, HTTP scheme, and redirects to loopback
        for bad_url in (
            "http://ieee.org/template.docx",
            "https://127.0.0.1/secret",
            "https://169.254.169.254/latest/meta-data",
            "https://localhost/admin",
            "https://10.0.0.5/internal",
        ):
            ok, _reason = validate_safe_https_url(bad_url, resolve_dns=False)
            self.assertFalse(ok)

        # Redirect hop pointing to loopback blocked
        redir_resp = _FakeStreamResponse(b"", 302, headers={"Location": "https://127.0.0.1/evil.docx"})
        with patch("backend.manuscript.journal_retrieval.template_downloader.requests.get", return_value=redir_resp):
            r_hop = self.dl.fetch_url_safely("https://journals.ieeeauthorcenter.ieee.org/start", publisher_id="ieee")
        self.assertFalse(r_hop["ok"])

        # 22. Timeout -> Retrieval Failed
        with patch("backend.manuscript.journal_retrieval.template_downloader.requests.get", side_effect=requests.exceptions.Timeout("Timed out")):
            r_to = self.dl.fetch_url_safely("https://journals.ieeeauthorcenter.ieee.org/start", publisher_id="ieee")
        self.assertFalse(r_to["ok"])
        self.assertEqual(r_to["status"], "Retrieval Failed")

        # 23. Broken URL (404) -> Retrieval Failed
        with patch("backend.manuscript.journal_retrieval.template_downloader.requests.get", return_value=_FakeStreamResponse(b"Not Found", 404)):
            r_404 = self.dl.fetch_url_safely("https://journals.ieeeauthorcenter.ieee.org/missing", publisher_id="ieee")
        self.assertEqual(r_404["status"], "Retrieval Failed")

        # 24. Unauthorized / CAPTCHA gate -> Source Requires Review (never bypassed)
        with patch("backend.manuscript.journal_retrieval.template_downloader.requests.get", return_value=_FakeStreamResponse(b"Please solve CAPTCHA", 200)):
            r_cap = self.dl.fetch_url_safely("https://journals.ieeeauthorcenter.ieee.org/gated", publisher_id="ieee")
        self.assertFalse(r_cap["ok"])
        self.assertEqual(r_cap["status"], "Source Requires Review")

        # 26. ZIP path traversal (Zip-Slip) rejected strictly
        with tempfile.TemporaryDirectory() as td:
            bad_zip = Path(td) / "slip.zip"
            with zipfile.ZipFile(bad_zip, "w") as zf:
                zf.writestr("../../etc/passwd", "root:x:0:0")
            zcheck = validate_zip_archive(bad_zip)
            self.assertFalse(zcheck["valid"])
            self.assertIn("path traversal", zcheck["reason"].lower())


if __name__ == "__main__":
    unittest.main()
