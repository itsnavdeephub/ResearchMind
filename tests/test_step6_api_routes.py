"""Integration Tests for Step 6 Section Generation REST API, Persistence & Frontend Controls."""

from __future__ import annotations

import pathlib
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.api import manuscript_routes
from backend.main import app
from tests.test_step6_sections import _sample_evidence_success


class TestStep6APIRoutes(unittest.TestCase):
    """Tests all Step 6 section endpoints, consistency checks, version comparison, and persistence."""

    def setUp(self):
        self.client = TestClient(app)
        resp = self.client.post(
            "/api/manuscripts",
            json={
                "title": "Topological Quantum Graph Pooling for Cross-Camera DR Grading",
                "topic": "Diabetic Retinopathy Classification",
                "domain": "Medical AI",
                "keywords": ["diabetic retinopathy", "quantum graph"],
                "problem_statement": "Cross-camera domain shift degrades diabetic retinopathy grading performance.",
                "research_gap": "Current models fail across unseen camera sensors.",
                "research_objectives": ["Evaluate cross-camera DR classification reliability using quantum graph pooling."],
                "research_questions": ["Does quantum graph pooling improve cross-camera Kappa on Messidor-2?"],
                "proposed_methodology": "Topological quantum graph pooling over retinal vasculature graphs.",
                "dataset_info": "APTOS 2019, Messidor-2",
                "experimental_status": "planned",
                "citations": [
                    {
                        "title": "Hybrid Quantum Graph Networks for Retinal Grading",
                        "authors": ["A. Smith"],
                        "publication_year": 2024,
                        "doi": "10.1000/ret.2024",
                    }
                ],
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.manuscript_id = resp.json()["manuscript"]["manuscript_id"]

    def tearDown(self):
        self.client.delete(f"/api/manuscripts/{self.manuscript_id}")

    def test_step6_all_section_endpoints_and_persistence(self):
        # 1. POST /sections/introduction/generate
        with (
            patch.object(manuscript_routes.writer.generator.evidence_collector, "collect_for_section_with_status", return_value=_sample_evidence_success()),
            patch.object(
                manuscript_routes.writer.generator,
                "_call_qwen",
                return_value="## 1. Introduction\n\nDiabetic retinopathy screening suffers from cross-camera domain shift [1].\n\nWe propose topological quantum graph pooling to overcome this gap.",
            ),
        ):
            gen_resp = self.client.post(
                f"/api/manuscripts/{self.manuscript_id}/sections/introduction/generate",
                json={"action": "generate"},
            )
        self.assertEqual(gen_resp.status_code, 200)
        self.assertEqual(gen_resp.json()["status"], "success")

        # 2 & 3. GET /sections and GET /sections/introduction
        secs = self.client.get(f"/api/manuscripts/{self.manuscript_id}/sections").json()["sections"]
        self.assertGreaterEqual(len(secs), 10)
        intro = self.client.get(f"/api/manuscripts/{self.manuscript_id}/sections/introduction").json()["section"]
        self.assertIn("cross-camera domain shift [1]", intro["content"])

        # 4. POST /sections/introduction/improve (Academic Writing Engine)
        with patch.object(
            manuscript_routes.writer.generator,
            "_call_qwen",
            return_value="## 1. Introduction\n\nClinical diabetic retinopathy screening encounters significant cross-camera domain shift [1].\n\nAccordingly, we propose topological quantum graph pooling to resolve this bottleneck.",
        ):
            imp_resp = self.client.post(f"/api/manuscripts/{self.manuscript_id}/sections/introduction/improve")
        self.assertEqual(imp_resp.status_code, 200)

        # 5. POST /sections/introduction/regenerate with paragraph_index
        with (
            patch.object(manuscript_routes.writer.generator.evidence_collector, "collect_for_section_with_status", return_value=_sample_evidence_success()),
            patch.object(
                manuscript_routes.writer.generator,
                "_call_qwen",
                return_value="Regenerated third paragraph explicitly connects methodology to verified objectives.",
            ),
        ):
            reg_resp = self.client.post(
                f"/api/manuscripts/{self.manuscript_id}/sections/introduction/regenerate",
                json={"action": "regenerate", "paragraph_index": 2},
            )
        self.assertEqual(reg_resp.status_code, 200)
        self.assertIn("Regenerated third paragraph", reg_resp.json()["section"]["content"])

        # 6. GET /sections/introduction/versions?compare_v1=1&compare_v2=2
        ver_resp = self.client.get(
            f"/api/manuscripts/{self.manuscript_id}/sections/introduction/versions?compare_v1=1&compare_v2=2"
        )
        self.assertEqual(ver_resp.status_code, 200)
        self.assertGreaterEqual(len(ver_resp.json()["version_history"]), 3)
        self.assertTrue(ver_resp.json()["comparison"]["has_changes"])

        # 7. POST /sections/introduction/approve -> then silent regenerate blocked with HTTP 409
        app_resp = self.client.post(
            f"/api/manuscripts/{self.manuscript_id}/sections/introduction/approve",
            json={"decision": "approved", "note": "Looks great"},
        )
        self.assertEqual(app_resp.status_code, 200)
        self.assertEqual(app_resp.json()["section"]["generation_status"], "approved")

        blocked = self.client.post(
            f"/api/manuscripts/{self.manuscript_id}/sections/introduction/regenerate",
            json={"action": "regenerate", "force_overwrite": False},
        )
        self.assertEqual(blocked.status_code, 409)

        # 8. POST /sections/introduction/verify -> includes consistency_report
        verify_resp = self.client.post(f"/api/manuscripts/{self.manuscript_id}/sections/introduction/verify")
        self.assertEqual(verify_resp.status_code, 200)
        self.assertIn("consistency", verify_resp.json())

        # 9. PUT /sections/results-and-experimental-analysis & reload persistence check
        res_gen = self.client.post(
            f"/api/manuscripts/{self.manuscript_id}/sections/results-and-experimental-analysis/generate",
            json={"action": "generate"},
        )
        self.assertEqual(res_gen.status_code, 200)
        self.assertIn("Results pending", res_gen.json()["section"]["content"])

        reloaded = self.client.get(f"/api/manuscripts/{self.manuscript_id}").json()["manuscript"]
        reloaded_intro = next(s for s in reloaded["sections"] if s["section_id"] == "introduction")
        self.assertEqual(reloaded_intro["generation_status"], "approved")
        self.assertGreaterEqual(len(reloaded_intro["version_history"]), 3)

    def test_frontend_contains_step6_section_writing_studio_controls(self):
        html_path = pathlib.Path(__file__).resolve().parent.parent / "frontend" / "lreuse.html"
        html = html_path.read_text(encoding="utf-8")
        for expected_id in (
            "ms-generate-btn",
            "ms-improve-writing-btn",
            "ms-regenerate-para-btn",
            "ms-approve-btn",
            "ms-reject-btn",
            "ms-version-select",
            "ms-compare-versions-btn",
            "ms-completion-indicator",
            "ms-section-editor",
        ):
            self.assertIn(expected_id, html)


if __name__ == "__main__":
    unittest.main()
