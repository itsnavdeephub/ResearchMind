"""Integration Tests for Step 4 API Routes, Editing, Approval Gating, Persistence & Frontend Hookup."""

from __future__ import annotations

import pathlib
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.api import manuscript_routes
from backend.main import app
from tests.test_step4_hypotheses import _valid_llm_hypothesis_payload


class TestStep4APIRoutes(unittest.TestCase):
    """End-to-end API route tests covering Scenarios 11 and 12 + UI presence."""

    def setUp(self):
        self.client = TestClient(app)
        resp = self.client.post(
            "/api/manuscripts",
            json={
                "title": "Topological Quantum Graph Pooling for Cross-Camera DR Grading",
                "topic": "Diabetic Retinopathy Grading",
                "domain": "Medical AI",
                "keywords": ["diabetic retinopathy", "quantum graph", "Messidor-2"],
                "problem_statement": "Cross-camera domain shift degrades clinical DR grading reliability.",
                "research_gap": "Existing models fail cross-camera generalization between APTOS 2019 and Messidor-2.",
                "research_objectives": [
                    "Develop cross-camera invariant retinal graph features for Diabetic Retinopathy grading."
                ],
                "research_questions": [
                    "Does topological quantum graph pooling improve cross-camera Quadratic Weighted Kappa on Messidor-2?"
                ],
                "proposed_methodology": "Topological Quantum Graph Pooling over retinal vasculature graphs evaluated via 5-fold CV.",
                "dataset_info": "APTOS 2019, Messidor-2",
                "experimental_status": "planned",
                "expected_contributions": [
                    "Domain-invariant topological quantum graph pooling layer"
                ],
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.manuscript_id = resp.json()["manuscript"]["manuscript_id"]

    def tearDown(self):
        self.client.delete(f"/api/manuscripts/{self.manuscript_id}")

    def test_step4_all_endpoints_editing_approval_and_disk_persistence(self):
        """Covers Scenarios 11 & 12: generate, list, inspect, validate, edit, reject unapproved add, accept+add, experiment mapping, reload."""
        fake_ctx = {
            "query": "Diabetic Retinopathy Grading",
            "retrieval_status": "success",
            "retrieval_error": None,
            "papers": [
                {
                    "document_id": "doc_1",
                    "title": "Hybrid QNN for Fundus Images",
                    "doi": "10.1000/qnn.2024",
                    "publication_year": 2024,
                    "passages": [{"chunk_id": "c_1", "excerpt": "Cross-camera evaluation dropped QWK."}],
                }
            ],
        }

        # 1. POST /generate-hypotheses
        with (
            patch.object(manuscript_routes.hypothesis_generator.literature_context, "gather", return_value=fake_ctx),
            patch.object(manuscript_routes.hypothesis_generator, "_call_llm", return_value=_valid_llm_hypothesis_payload()),
        ):
            gen_resp = self.client.post(f"/api/manuscripts/{self.manuscript_id}/generate-hypotheses")

        self.assertEqual(gen_resp.status_code, 200)
        gen_data = gen_resp.json()
        self.assertEqual(gen_data["status"], "success")
        self.assertEqual(len(gen_data["hypotheses"]), 1)
        hyp_id = gen_data["hypotheses"][0]["hypothesis_id"]
        self.assertEqual(gen_data["hypotheses"][0]["approval_status"], "pending")

        # 2. GET /hypotheses
        list_resp = self.client.get(f"/api/manuscripts/{self.manuscript_id}/hypotheses")
        self.assertEqual(list_resp.status_code, 200)
        self.assertEqual(len(list_resp.json()["hypotheses"]), 1)

        # 3. GET /hypotheses/{hypothesis_id}
        single_resp = self.client.get(f"/api/manuscripts/{self.manuscript_id}/hypotheses/{hyp_id}")
        self.assertEqual(single_resp.status_code, 200)
        self.assertEqual(single_resp.json()["hypothesis"]["hypothesis_id"], hyp_id)

        # 4. POST /hypotheses/{hypothesis_id}/validate
        val_resp = self.client.post(f"/api/manuscripts/{self.manuscript_id}/hypotheses/{hyp_id}/validate")
        self.assertEqual(val_resp.status_code, 200)
        self.assertEqual(val_resp.json()["validation_report"]["validation_status"], "Valid candidate")

        # 5. PUT /hypotheses/{hypothesis_id} (Scenario 11 editing + automatic re-validation)
        new_stmt = (
            "Topological quantum graph pooling improves cross-camera Messidor-2 Quadratic Weighted Kappa "
            "and lesion sensitivity over classical mean graph pooling."
        )
        put_resp = self.client.put(
            f"/api/manuscripts/{self.manuscript_id}/hypotheses/{hyp_id}",
            json={"hypothesis_statement": new_stmt},
        )
        self.assertEqual(put_resp.status_code, 200)
        edited_hyp = put_resp.json()["hypothesis"]
        self.assertTrue(edited_hyp["edited"])
        self.assertEqual(edited_hyp["hypothesis_statement"], new_stmt)
        self.assertEqual(edited_hyp["validation_status"], "Valid candidate")

        # 6. POST /hypotheses/{hypothesis_id}/decision — block add_to_manuscript if not accepted
        blocked_resp = self.client.post(
            f"/api/manuscripts/{self.manuscript_id}/hypotheses/{hyp_id}/decision",
            json={"decision": "pending", "add_to_manuscript": True},
        )
        self.assertEqual(blocked_resp.status_code, 400)

        # Now researcher accepts and adds to manuscript
        acc_resp = self.client.post(
            f"/api/manuscripts/{self.manuscript_id}/hypotheses/{hyp_id}/decision",
            json={"decision": "accepted", "note": "Approved for Section 3", "add_to_manuscript": True},
        )
        self.assertEqual(acc_resp.status_code, 200)
        self.assertEqual(acc_resp.json()["hypothesis"]["approval_status"], "accepted")
        self.assertTrue(acc_resp.json()["hypothesis"]["added_to_manuscript"])
        self.assertEqual(len(acc_resp.json()["manuscript_hypotheses_added"]), 1)

        # 7. POST /hypotheses/{hypothesis_id}/experiment-mapping (deterministic fallback when LLM offline)
        with patch("backend.manuscript.hypothesis_validator.requests.post", side_effect=RuntimeError("offline")):
            map_resp = self.client.post(
                f"/api/manuscripts/{self.manuscript_id}/hypotheses/{hyp_id}/experiment-mapping"
            )
        self.assertEqual(map_resp.status_code, 200)
        mapping = map_resp.json()["experiment_mapping"]
        self.assertTrue(mapping["is_recommendation_only"])
        self.assertFalse(mapping["actual_results_available"])
        self.assertIn("Topological quantum graph pooling", mapping["experiment_procedure"])

        # Scenario 12: Reload full manuscript from disk and confirm everything persisted cleanly
        reloaded = self.client.get(f"/api/manuscripts/{self.manuscript_id}").json()["manuscript"]
        self.assertEqual(len(reloaded["hypotheses"]), 1)
        self.assertEqual(reloaded["hypotheses"][0]["hypothesis_statement"], new_stmt)
        self.assertEqual(reloaded["hypotheses"][0]["approval_status"], "accepted")
        self.assertTrue(reloaded["hypotheses"][0]["added_to_manuscript"])
        self.assertIsNotNone(reloaded["hypotheses"][0]["experiment_mapping"])
        self.assertEqual(len(reloaded["manuscript_hypotheses_added"]), 1)

    def test_frontend_contains_step4_hypothesis_panels_and_controls(self):
        html_path = pathlib.Path(__file__).resolve().parent.parent / "frontend" / "lreuse.html"
        html = html_path.read_text(encoding="utf-8")
        for expected_id in (
            "ms-mode-hypotheses-btn",
            "ms-hypotheses-workspace",
            "ms-generate-hypotheses-btn",
            "ms-step4-hypotheses-list",
            "ms-step4-h0-h1-panel",
            "ms-step4-variables-panel",
            "ms-step4-validation-panel",
            "ms-step4-experiment-panel",
            "ms-step4-approved-list",
        ):
            self.assertIn(expected_id, html)


if __name__ == "__main__":
    unittest.main()
