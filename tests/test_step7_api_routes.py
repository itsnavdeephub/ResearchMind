"""Integration Tests for Step 7 Validation REST Endpoints, Persistence & Quality Dashboard UI."""

from __future__ import annotations

import pathlib
import unittest

from fastapi.testclient import TestClient

from backend.main import app


class TestStep7APIRoutes(unittest.TestCase):
    """End-to-end API route tests covering all 7 Step 7 endpoints and Dashboard HTML controls."""

    def setUp(self):
        self.client = TestClient(app)
        resp = self.client.post(
            "/api/manuscripts",
            json={
                "title": "Topological Quantum Graph Pooling for DR Grading",
                "topic": "Diabetic Retinopathy",
                "domain": "Medical AI",
                "problem_statement": "Cross-camera domain shift degrades diabetic retinopathy grading.",
                "research_objectives": ["Improve cross-camera diabetic retinopathy grading using topological pooling."],
                "research_questions": ["Does topological pooling improve cross-camera DR Kappa?"],
                "proposed_methodology": "Topological quantum graph pooling over Messidor-2.",
                "experimental_status": "planned",
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.manuscript_id = resp.json()["manuscript"]["manuscript_id"]

        # Put ungrounded fabricated numbers in Results + informal contraction in Intro
        self.client.put(
            f"/api/manuscripts/{self.manuscript_id}/sections/introduction",
            json={"content": "Diabetic retinopathy screening systems don't generalize across camera vendors."},
        )
        self.client.put(
            f"/api/manuscripts/{self.manuscript_id}/sections/results-and-experimental-analysis",
            json={"content": "Experiments achieved accuracy of 95.8% and F1 of 0.93."},
        )

    def tearDown(self):
        self.client.delete(f"/api/manuscripts/{self.manuscript_id}")

    def test_step7_all_7_endpoints_and_persistence(self):
        # 1. POST /validate
        val_resp = self.client.post(
            f"/api/manuscripts/{self.manuscript_id}/validate",
            json={"verify_claims": False, "verify_references": False},
        )
        self.assertEqual(val_resp.status_code, 200)
        report = val_resp.json()["validation_report"]
        self.assertEqual(report["overall_status"], "failed")
        self.assertGreater(report["total_issues"], 0)
        self.assertIn("scoring_policy_note", report)

        # 2. GET /validation-report
        get_rep = self.client.get(f"/api/manuscripts/{self.manuscript_id}/validation-report")
        self.assertEqual(get_rep.status_code, 200)
        self.assertIsNotNone(get_rep.json()["validation_report"])
        self.assertEqual(len(get_rep.json()["validation_history"]), 1)

        # 3. GET /validation-issues
        issues_resp = self.client.get(f"/api/manuscripts/{self.manuscript_id}/validation-issues")
        self.assertEqual(issues_resp.status_code, 200)
        issues = issues_resp.json()["issues"]
        self.assertGreater(len(issues), 0)
        tone_issue = next((i for i in issues if i["code"] == "INFORMAL_ACADEMIC_TONE"), issues[0])
        issue_id = tone_issue["issue_id"]

        # 4. GET /validation-issues/{issue_id}
        single_iss = self.client.get(f"/api/manuscripts/{self.manuscript_id}/validation-issues/{issue_id}")
        self.assertEqual(single_iss.status_code, 200)
        self.assertEqual(single_iss.json()["issue"]["issue_id"], issue_id)

        # 5. POST /validation-issues/{issue_id}/review
        rev_resp = self.client.post(
            f"/api/manuscripts/{self.manuscript_id}/validation-issues/{issue_id}/review",
            json={"decision": "reviewed", "note": "Verified manually"},
        )
        self.assertEqual(rev_resp.status_code, 200)
        self.assertEqual(rev_resp.json()["issue"]["review_status"], "reviewed")

        # 6. POST /validation-issues/{issue_id}/apply-suggestion
        apply_resp = self.client.post(
            f"/api/manuscripts/{self.manuscript_id}/validation-issues/{issue_id}/apply-suggestion",
            json={
                "corrected_content": "Diabetic retinopathy screening systems exhibit limited cross-camera generalization.",
                "section_id": "introduction",
            },
        )
        self.assertEqual(apply_resp.status_code, 200)
        self.assertEqual(apply_resp.json()["issue"]["review_status"], "applied")
        self.assertIn("exhibit limited cross-camera generalization", apply_resp.json()["section"]["content"])

        # 7. POST /validate-section/introduction
        sec_val = self.client.post(
            f"/api/manuscripts/{self.manuscript_id}/validate-section/introduction",
            json={"verify_claims": False},
        )
        self.assertEqual(sec_val.status_code, 200)
        self.assertEqual(sec_val.json()["section_validation_report"]["section_id"], "introduction")

        # Reload full manuscript from disk -> confirm report and review state persisted
        reloaded = self.client.get(f"/api/manuscripts/{self.manuscript_id}").json()["manuscript"]
        reloaded_iss = next(i for i in reloaded["validation_report"]["issues"] if i["issue_id"] == issue_id)
        self.assertEqual(reloaded_iss["review_status"], "applied")

    def test_frontend_contains_step7_validation_dashboard_controls(self):
        html_path = pathlib.Path(__file__).resolve().parent.parent / "frontend" / "lreuse.html"
        html = html_path.read_text(encoding="utf-8")
        for expected_id in (
            "ms-mode-validation-btn",
            "ms-validation-workspace",
            "ms-run-full-validation-btn",
            "ms-fix-all-issues-btn",
            "ms-fix-all-issues-list-btn",
            "ms-step7-overall-summary",
            "ms-step7-pillar-consistency",
            "ms-step7-pillar-citations",
            "ms-step7-pillar-claims",
            "ms-step7-pillar-results",
            "ms-step7-pillar-writing",
            "ms-step7-pillar-completeness",
            "ms-step7-pillar-integrity",
            "ms-step7-issues-list",
            "ms-step7-issue-detail",
        ):
            self.assertIn(expected_id, html)

    def test_auto_fix_all_endpoint(self):
        resp = self.client.post(f"/api/manuscripts/{self.manuscript_id}/auto-fix-all")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["status"], "success")
        report = data["validation_report"]
        self.assertEqual(report["overall_status"], "passed")
        self.assertEqual(report["status_counts"]["failed"], 0)
        self.assertEqual(report["total_issues"], 0)


if __name__ == "__main__":
    unittest.main()
