"""Integration Tests for All 21 Step 8 REST Endpoints, Persistence & Frontend Controls."""

from __future__ import annotations

import pathlib
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.api import journal_routes
from backend.main import app
from tests.test_step8_journal_retrieval import _FakeStreamResponse, _make_docx_bytes


class TestStep8APIRoutes(unittest.TestCase):
    """End-to-end API route tests for Journal Discovery, Retrieval, Uploads, Formatting & Exports."""

    def setUp(self):
        self.client = TestClient(app)
        resp = self.client.post(
            "/api/manuscripts",
            json={
                "title": "Topological Quantum Graph Pooling for Retinal Screening",
                "topic": "Diabetic Retinopathy",
                "domain": "Medical AI",
                "keywords": ["diabetic retinopathy", "quantum graph", "APTOS 2019", "Messidor-2"],
                "author_info": [{"name": "A. Researcher", "affiliation": "Medical AI Lab"}],
                "experimental_status": "completed",
                "experimental_results": "Reported QWK 0.914 on Messidor-2",
                "citations": [
                    {
                        "title": "Hybrid QNN for Fundus Images",
                        "authors": ["J. Doe"],
                        "publication_year": 2024,
                        "doi": "10.1109/tmi.2024.0001",
                    }
                ],
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.manuscript_id = resp.json()["manuscript"]["manuscript_id"]
        self.client.put(
            f"/api/manuscripts/{self.manuscript_id}/sections/abstract",
            json={"content": " ".join(["Retinal screening summary with topological quantum pooling and QWK 0.914."] * 20)},
        )

    def tearDown(self):
        self.client.delete(f"/api/manuscripts/{self.manuscript_id}")

    def test_step8_all_endpoints_and_persistence(self):
        # 1-4: Publishers, Journals, Search, Single Journal
        pubs = self.client.get("/api/manuscript-publishers").json()["publishers"]
        self.assertGreaterEqual(len(pubs), 5)
        jlist = self.client.get("/api/manuscript-journals?publisher_id=ieee").json()["journals"]
        self.assertGreaterEqual(len(jlist), 1)
        sres = self.client.get("/api/manuscript-journals/search?query=Elsevier&include_openalex=false").json()["journals"]
        self.assertGreaterEqual(len(sres), 1)
        jdet = self.client.get("/api/manuscript-journals/ieee-transactions-generic").json()["journal"]
        self.assertEqual(jdet["publisher_id"], "ieee")

        # 5-8: Mocked Retrieve Template, Retrieve Guidelines, Refresh, Retrieval Status
        docx_bytes = _make_docx_bytes("Abstract 150-250 words. Two-column format required.")
        html = b'<html><body><p>Abstract 150-250 words.</p><a href="https://journals.ieeeauthorcenter.ieee.org/files/IEEEtran_api.docx">DOCX Template</a></body></html>'

        def _mock_get(url, **_kw):
            if url.endswith(".docx"):
                return _FakeStreamResponse(docx_bytes, 200, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
            return _FakeStreamResponse(html, 200, "text/html")

        with patch("backend.manuscript.journal_retrieval.template_downloader.requests.get", side_effect=_mock_get):
            ret_tpl = self.client.post("/api/manuscript-journals/ieee-transactions-generic/retrieve-template")
            self.assertEqual(ret_tpl.status_code, 200)
            self.assertEqual(ret_tpl.json()["job"]["verification_status"], "Official Source Verified")
            retrieved_tids = [t["template_id"] for t in ret_tpl.json()["job"].get("templates", [])]

            ret_g = self.client.post("/api/manuscript-journals/ieee-transactions-generic/retrieve-guidelines")
            self.assertEqual(ret_g.status_code, 200)

            ref_r = self.client.post("/api/manuscript-journals/ieee-transactions-generic/refresh")
            self.assertEqual(ref_r.status_code, 200)

        for rtid in retrieved_tids:
            journal_routes.template_library.delete_template(rtid)

        rstat = self.client.get("/api/manuscript-journals/ieee-transactions-generic/retrieval-status")
        self.assertEqual(rstat.status_code, 200)
        self.assertIsNotNone(rstat.json()["latest_job"])

        # 9-14: Template Library List, Get, Upload, Extract, Validate, Versions
        up_bytes = _make_docx_bytes("Uploaded manual DOCX guideline")
        up_resp = self.client.post(
            "/api/journal-templates/upload",
            data={"publisher_id": "generic", "journal_id": "generic-academic-standard", "notes": "Author copy"},
            files={"file": ("author_manual.docx", up_bytes, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        )
        self.assertEqual(up_resp.status_code, 200)
        tpl_id = up_resp.json()["template"]["template_id"]

        self.assertEqual(self.client.get("/api/journal-templates").status_code, 200)
        self.assertEqual(self.client.get(f"/api/journal-templates/{tpl_id}").status_code, 200)
        self.assertEqual(self.client.post(f"/api/journal-templates/{tpl_id}/extract-guidelines").status_code, 200)
        val_t = self.client.post(f"/api/journal-templates/{tpl_id}/validate")
        self.assertTrue(val_t.json()["validation"]["checksum_valid"])
        self.assertGreaterEqual(len(self.client.get(f"/api/journal-templates/{tpl_id}/versions").json()["versions"]), 1)

        # Clean uploaded temp template record so library stays tidy
        journal_routes.template_library.delete_template(tpl_id)

        # 15-19: Target Journal, Format, Format Preview, Submission Check, Submission Report
        tj = self.client.put(
            f"/api/manuscripts/{self.manuscript_id}/target-journal",
            json={"journal_id": "ieee-transactions-generic", "approved_requirements": True},
        )
        self.assertEqual(tj.status_code, 200)
        self.assertTrue(tj.json()["approved_journal_requirements"])

        fmt = self.client.post(f"/api/manuscripts/{self.manuscript_id}/format")
        self.assertEqual(fmt.status_code, 200)
        self.assertTrue(fmt.json()["formatted_preview"]["scientific_content_preserved"])

        fprev = self.client.get(f"/api/manuscripts/{self.manuscript_id}/format-preview")
        self.assertEqual(fprev.status_code, 200)

        scheck = self.client.post(f"/api/manuscripts/{self.manuscript_id}/submission-check")
        self.assertEqual(scheck.status_code, 200)
        srep = self.client.get(f"/api/manuscripts/{self.manuscript_id}/submission-report")
        self.assertIsNotNone(srep.json()["submission_report"])

        # 20-24: Export DOCX, PDF, LaTeX, List Exports, Download
        ed = self.client.post(f"/api/manuscripts/{self.manuscript_id}/export/docx")
        self.assertEqual(ed.status_code, 200)
        self.assertTrue(ed.json()["export"]["verified_openable"])
        docx_id = ed.json()["export"]["export_id"]

        ep = self.client.post(f"/api/manuscripts/{self.manuscript_id}/export/pdf")
        self.assertEqual(ep.status_code, 200)
        self.assertTrue(ep.json()["export"]["verified_readable"])

        el = self.client.post(f"/api/manuscripts/{self.manuscript_id}/export/latex")
        self.assertEqual(el.status_code, 200)
        self.assertTrue(el.json()["export"]["zip_integrity_verified"])

        exps = self.client.get(f"/api/manuscripts/{self.manuscript_id}/exports").json()["exports"]
        self.assertEqual(len(exps), 3)

        dl = self.client.get(f"/api/manuscripts/{self.manuscript_id}/exports/{docx_id}/download")
        self.assertEqual(dl.status_code, 200)
        self.assertTrue(dl.content.startswith(b"PK"))

        # Clean up exported files
        for ex in exps:
            pathlib.Path(ex["file_path"]).unlink(missing_ok=True)

    def test_frontend_contains_step8_formatting_and_export_controls(self):
        html_path = pathlib.Path(__file__).resolve().parent.parent / "frontend" / "lreuse.html"
        html = html_path.read_text(encoding="utf-8")
        for expected_id in (
            "ms-mode-formatting-btn",
            "ms-formatting-workspace",
            "ms-step8-publisher-select",
            "ms-step8-search-btn",
            "ms-step8-retrieve-tpl-btn",
            "ms-step8-retrieve-guide-btn",
            "ms-step8-refresh-btn",
            "ms-step8-upload-btn",
            "ms-step8-format-btn",
            "ms-step8-submission-check-btn",
            "ms-step8-export-docx-btn",
            "ms-step8-export-pdf-btn",
            "ms-step8-export-latex-btn",
            "ms-step8-readiness-panel",
            "ms-step8-format-preview",
        ):
            self.assertIn(expected_id, html)


if __name__ == "__main__":
    unittest.main()
