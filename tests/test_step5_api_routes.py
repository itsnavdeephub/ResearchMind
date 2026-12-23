"""Integration Tests for Step 5 API Routes, Approval Gating, Persistence & Frontend Panels."""

from __future__ import annotations

import pathlib
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.api import manuscript_routes
from backend.main import app
from tests.test_step4_hypotheses import _valid_llm_hypothesis_payload
from tests.test_step5_experiments import _valid_llm_experiment_payload


class TestStep5APIRoutes(unittest.TestCase):
    """End-to-end tests for all 9 Step 5 REST routes, persistence, and UI hooks."""

    def setUp(self):
        self.client = TestClient(app)
        resp = self.client.post(
            "/api/manuscripts",
            json={
                "title": "Cross-Camera Retinal Graph Grading via Topological Quantum Pooling",
                "topic": "Diabetic Retinopathy Classification",
                "domain": "Medical AI",
                "keywords": ["diabetic retinopathy", "quantum graph"],
                "problem_statement": "Cross-camera domain shift hurts DR grading generalization.",
                "research_gap": "Existing models degrade across Messidor-2 and APTOS 2019.",
                "research_objectives": ["Evaluate cross-camera DR classification QWK using quantum graph pooling."],
                "research_questions": ["Does quantum graph pooling generalize better than classical pooling?"],
                "proposed_methodology": "Comparative classification experiment across APTOS 2019 and Messidor-2.",
                "dataset_info": "APTOS 2019, Messidor-2",
                "experimental_status": "planned",
                "expected_contributions": ["Topological quantum pooling"],
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.manuscript_id = resp.json()["manuscript"]["manuscript_id"]

        # Complete Step 4 workflow cleanly so manuscript has a researcher-approved hypothesis
        fake_ctx = {
            "query": "Diabetic Retinopathy Classification",
            "retrieval_status": "success",
            "retrieval_error": None,
            "papers": [
                {
                    "document_id": "doc_1",
                    "title": "Cross-Domain Retinal Grading",
                    "doi": "10.1000/ret.2024",
                    "publication_year": 2024,
                    "datasets": ["EyePACS"],
                    "methods": ["ResNet-50"],
                    "passages": [{"chunk_id": "c_1", "excerpt": "Cross-camera domain shift reduced QWK."}],
                }
            ],
        }
        with (
            patch.object(manuscript_routes.hypothesis_generator.literature_context, "gather", return_value=fake_ctx),
            patch.object(manuscript_routes.hypothesis_generator, "_call_llm", return_value=_valid_llm_hypothesis_payload()),
        ):
            hyp_gen = self.client.post(f"/api/manuscripts/{self.manuscript_id}/generate-hypotheses")
        self.assertEqual(hyp_gen.status_code, 200)
        hyp_id = hyp_gen.json()["hypotheses"][0]["hypothesis_id"]
        acc_hyp = self.client.post(
            f"/api/manuscripts/{self.manuscript_id}/hypotheses/{hyp_id}/decision",
            json={"decision": "accepted", "add_to_manuscript": True},
        )
        self.assertEqual(acc_hyp.status_code, 200)

    def tearDown(self):
        self.client.delete(f"/api/manuscripts/{self.manuscript_id}")

    def test_step5_all_9_endpoints_and_disk_persistence(self):
        fake_ctx = {
            "query": "Diabetic Retinopathy Classification",
            "retrieval_status": "success",
            "retrieval_error": None,
            "papers": [
                {
                    "document_id": "doc_1",
                    "title": "Cross-Domain Retinal Grading",
                    "doi": "10.1000/ret.2024",
                    "publication_year": 2024,
                    "datasets": ["EyePACS"],
                    "methods": ["ResNet-50"],
                }
            ],
        }

        # 1. POST /design-experiments
        with (
            patch.object(manuscript_routes.experiment_service.literature_context, "gather", return_value=fake_ctx),
            patch.object(manuscript_routes.experiment_service, "_call_llm", return_value=_valid_llm_experiment_payload()),
        ):
            gen_resp = self.client.post(f"/api/manuscripts/{self.manuscript_id}/design-experiments")
        self.assertEqual(gen_resp.status_code, 200)
        gen_data = gen_resp.json()
        self.assertEqual(gen_data["status"], "success")
        exp_id = gen_data["experiments"][0]["experiment_id"]

        # 2 & 3. GET /experiments and GET /experiments/{experiment_id}
        list_resp = self.client.get(f"/api/manuscripts/{self.manuscript_id}/experiments")
        self.assertEqual(list_resp.status_code, 200)
        self.assertEqual(len(list_resp.json()["experiments"]), 1)

        single_resp = self.client.get(f"/api/manuscripts/{self.manuscript_id}/experiments/{exp_id}")
        self.assertEqual(single_resp.status_code, 200)
        self.assertEqual(single_resp.json()["experiment"]["experiment_id"], exp_id)

        # 4. PUT /experiments/{experiment_id} (add custom dataset + customize config + select model)
        mod_id = single_resp.json()["experiment"]["model_recommendations"][0]["recommendation_id"]
        put_resp = self.client.put(
            f"/api/manuscripts/{self.manuscript_id}/experiments/{exp_id}",
            json={
                "custom_dataset": {"dataset_name": "RFMiD Custom Split", "license": "CC-BY 4.0"},
                "model_decision": {"recommendation_id": mod_id, "decision": "accepted"},
                "experimental_configuration": {"number_of_experimental_runs": 5},
            },
        )
        self.assertEqual(put_resp.status_code, 200)
        updated_exp = put_resp.json()["experiment"]
        self.assertIn("RFMiD Custom Split", updated_exp["selected_datasets"])
        self.assertEqual(len(updated_exp["selected_models"]), 1)
        self.assertEqual(updated_exp["experimental_configuration"]["configuration_status"], "researcher_customized")

        # 5. Executing BEFORE approval must return 400
        blocked_exec = self.client.post(f"/api/manuscripts/{self.manuscript_id}/experiments/{exp_id}/execute")
        self.assertEqual(blocked_exec.status_code, 400)

        # 6. POST /approve
        app_resp = self.client.post(
            f"/api/manuscripts/{self.manuscript_id}/experiments/{exp_id}/approve",
            json={"decision": "approved", "note": "Verified splits and license"},
        )
        self.assertEqual(app_resp.status_code, 200)
        self.assertEqual(app_resp.json()["experiment"]["approval_status"], "approved")

        # 7. POST /execute (dry-run validation succeeds without fabricating metrics)
        exec_resp = self.client.post(f"/api/manuscripts/{self.manuscript_id}/experiments/{exp_id}/execute")
        self.assertEqual(exec_resp.status_code, 200)
        self.assertEqual(exec_resp.json()["execution"]["error_status"], "dry_run_validated")
        self.assertIsNone(exec_resp.json()["execution"]["actual_results"])

        # 8. POST /record-results and GET /results
        rec_resp = self.client.post(
            f"/api/manuscripts/{self.manuscript_id}/experiments/{exp_id}/record-results",
            json={
                "metrics": {"qwk": 0.918, "roc_auc": 0.955},
                "dataset_version": "Messidor-2 + RFMiD v1",
                "model_version": "QGraphPool-r5",
                "random_seed": 42,
                "notes": "Measured offline on research cluster",
            },
        )
        self.assertEqual(rec_resp.status_code, 200)
        self.assertEqual(rec_resp.json()["result"]["result_origin"], "researcher_recorded")

        res_list = self.client.get(f"/api/manuscripts/{self.manuscript_id}/experiments/{exp_id}/results")
        self.assertEqual(res_list.status_code, 200)
        self.assertEqual(len(res_list.json()["executions"]), 1)
        self.assertEqual(len(res_list.json()["results"]), 1)

        # 9. POST /export-protocol
        exp_md = self.client.post(
            f"/api/manuscripts/{self.manuscript_id}/experiments/{exp_id}/export-protocol",
            json={"format": "markdown"},
        )
        self.assertEqual(exp_md.status_code, 200)
        self.assertIn("13. **Reproducibility Documentation:**", exp_md.json()["markdown"])

        # Reload full manuscript from disk to confirm complete Step 5 persistence
        reloaded = self.client.get(f"/api/manuscripts/{self.manuscript_id}").json()["manuscript"]
        self.assertEqual(len(reloaded["experiment_designs"]), 1)
        self.assertEqual(len(reloaded["experiment_executions"]), 1)
        self.assertEqual(len(reloaded["experiment_results"]), 1)
        self.assertEqual(reloaded["experiment_results"][0]["metrics"]["qwk"], 0.918)

    def test_frontend_contains_step5_experiment_panels_and_controls(self):
        html_path = pathlib.Path(__file__).resolve().parent.parent / "frontend" / "lreuse.html"
        html = html_path.read_text(encoding="utf-8")
        for expected_id in (
            "ms-mode-experiments-btn",
            "ms-experiments-workspace",
            "ms-generate-experiments-btn",
            "ms-step5-experiments-list",
            "ms-step5-datasets-panel",
            "ms-step5-models-panel",
            "ms-step5-variables-panel",
            "ms-step5-metrics-panel",
            "ms-step5-stats-panel",
            "ms-step5-protocol-panel",
            "ms-step5-tracking-panel",
            "ms-step5-add-ds-btn",
            "ms-step5-export-protocol-btn",
            "ms-step5-execute-btn",
            "ms-step5-record-results-btn",
        ):
            self.assertIn(expected_id, html)


if __name__ == "__main__":
    unittest.main()
