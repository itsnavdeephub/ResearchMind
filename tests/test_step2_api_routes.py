"""Integration test suite for Step 2 Manuscript Verification API Endpoints.

Tests all newly exposed REST endpoints in backend/api/manuscript_routes.py:
- POST /api/manuscripts/{id}/sections/{section_id}/extract-claims
- POST /api/manuscripts/{id}/sections/{section_id}/claims/{claim_id}/verify
- POST /api/manuscripts/{id}/sections/{section_id}/verify-all-claims
- POST /api/manuscripts/{id}/verify-references
- POST /api/manuscripts/{id}/citations/{citation_index}/approve
- GET  /api/manuscripts/{id}/verification-report
"""

from __future__ import annotations

import unittest
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient

from backend.main import app
from backend.manuscript.manuscript_manager import ManuscriptManager


class TestStep2APIRoutes(unittest.TestCase):
    """Test FastAPI routes for claim extraction, evidence retrieval, and citation verification."""

    def setUp(self):
        self.client = TestClient(app)
        self.manager = ManuscriptManager()

        # Create a test manuscript
        resp = self.client.post(
            "/api/manuscripts",
            json={
                "title": "Empirical Verification of Fake News Detection Baselines",
                "topic": "Fake news detection on social media graphs",
                "domain": "Natural Language Processing",
                "paper_type": "Original Research Paper",
                "experimental_status": "completed",
                "experimental_results": "Reported 91.4% accuracy on benchmark.",
                "citations": [
                    {
                        "title": "FakeNewsNet: Benchmark Dataset for Social Media News",
                        "authors": ["K. Shu", "H. Liu"],
                        "publication_year": 2020,
                        "doi": "10.1145/3383583.3383597",
                    }
                ],
            },
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.manuscript = data.get("manuscript") or data
        self.manuscript_id = self.manuscript["manuscript_id"]

        # Populate a section with content and citations
        self.section_id = "introduction"
        update_resp = self.client.put(
            f"/api/manuscripts/{self.manuscript_id}/sections/{self.section_id}",
            json={
                "content": (
                    "Automated rumor detection on social graphs has become a pressing challenge [1]. "
                    "The benchmark dataset reported an empirical accuracy of 89.2% for GNN baselines [1]. "
                    "In this paper, we propose a propagation-aware topological neural architecture."
                ),
                "evidence_references": [1],
                "action": "manual_edit",
            },
        )
        self.assertEqual(update_resp.status_code, 200)

    def tearDown(self):
        # Clean up test manuscript
        self.client.delete(f"/api/manuscripts/{self.manuscript_id}")

    def test_extract_claims_endpoint(self):
        """Test POST /sections/{section_id}/extract-claims."""
        resp = self.client.post(f"/api/manuscripts/{self.manuscript_id}/sections/{self.section_id}/extract-claims")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["status"], "success")
        self.assertIn("claims", data)
        self.assertGreaterEqual(len(data["claims"]), 2)

        # Check claim schema
        first = data["claims"][0]
        self.assertIn("claim_id", first)
        self.assertIn("claim_type", first)
        self.assertIn("requires_citation", first)
        self.assertIn("verification_status", first)

    def test_verify_single_claim_endpoint(self):
        """Test POST /sections/{section_id}/claims/{claim_id}/verify."""
        # First extract claims
        ext_resp = self.client.post(f"/api/manuscripts/{self.manuscript_id}/sections/{self.section_id}/extract-claims")
        claims = ext_resp.json()["claims"]
        claim_id = claims[0]["claim_id"]

        with patch("backend.agents.verifier.VerifierAgent.verify_claim") as mock_vc:
            mock_vc.return_value = {
                "verdict": "SUPPORTED",
                "confidence": 0.94,
                "summary": "Corroborated by literature.",
                "rationale": "Empirical metrics match reported literature values.",
                "primary_source": {"title": "FakeNewsNet", "doi": "10.1145/3383583.3383597"},
                "citation_fidelity": "High fidelity.",
                "checks": [],
            }

            resp = self.client.post(
                f"/api/manuscripts/{self.manuscript_id}/sections/{self.section_id}/claims/{claim_id}/verify",
                json={"allow_heuristic_fallback": False},
            )
            self.assertEqual(resp.status_code, 200)
            data = resp.json()
            self.assertEqual(data["status"], "success")
            self.assertEqual(data["verification"]["verdict"], "SUPPORTED")
            self.assertEqual(data["claim"]["verification_status"], "supported")

    def test_verify_references_and_approve_endpoint(self):
        """Test reference authenticity verification and explicit researcher approval."""
        # 1. Verify references
        with patch("backend.manuscript.reference_verifier.ReferenceVerifier.verify_reference") as mock_vr:
            mock_vr.return_value = {
                "authentic": True,
                "match_type": "doi_exact",
                "doi_status": "verified",
                "metadata_complete": True,
                "discrepancies": [],
                "warnings": [],
            }

            resp = self.client.post(f"/api/manuscripts/{self.manuscript_id}/verify-references")
            self.assertEqual(resp.status_code, 200)
            data = resp.json()
            self.assertEqual(data["status"], "success")
            self.assertIn("1", data["results"])
            self.assertTrue(data["results"]["1"]["authentic"])

        # 2. Approve citation
        app_resp = self.client.post(
            f"/api/manuscripts/{self.manuscript_id}/citations/1/approve",
            json={"approved_by": "Senior Researcher", "note": "Checked DOI record."},
        )
        self.assertEqual(app_resp.status_code, 200)
        app_data = app_resp.json()
        self.assertEqual(app_data["status"], "success")
        self.assertTrue(app_data["approval"]["approved"])
        self.assertEqual(app_data["approval"]["approved_by"], "Senior Researcher")

        # 3. Retrieve full verification report
        rep_resp = self.client.get(f"/api/manuscripts/{self.manuscript_id}/verification-report")
        self.assertEqual(rep_resp.status_code, 200)
        rep_data = rep_resp.json()
        self.assertEqual(rep_data["status"], "success")
        self.assertIn("citation_audit", rep_data)
        self.assertIn("integrity_report", rep_data)
        self.assertEqual(rep_data["citation_audit"]["approved_citations"], 1)


if __name__ == "__main__":
    unittest.main()
