"""Phase 4 Integration Tests: Step 3 API Routes & Persistence across Manuscript Reopening."""

from __future__ import annotations

import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.main import app


class TestStep3APIRoutes(unittest.TestCase):
    """Test Step 3 endpoints and disk persistence in data/manuscripts/."""

    def setUp(self):
        self.client = TestClient(app)
        resp = self.client.post(
            "/api/manuscripts",
            json={
                "title": "Hybrid Quantum-Classical Graph Models for Diabetic Retinopathy",
                "topic": "Diabetic Retinopathy Grading",
                "domain": "Medical AI",
                "keywords": ["diabetic retinopathy", "quantum graph", "APTOS 2019"],
                "problem_statement": "Cross-camera domain shift limits clinical deployment.",
                "research_objectives": ["Develop cross-camera invariant retinal graph features."],
                "research_questions": ["Does graph-level quantum pooling generalize across Messidor and APTOS?"],
                "proposed_methodology": "Topological Quantum Graph Pooling over retinal vasculature.",
                "dataset_info": "APTOS 2019, Messidor-2",
                "experimental_status": "planned",
                "expected_contributions": ["Initial expected contribution"],
                "citations": [
                    {
                        "title": "Hybrid QNN for Fundus Images",
                        "authors": ["A. Smith"],
                        "publication_year": 2024,
                        "doi": "10.1000/qnn.2024",
                    }
                ],
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.manuscript_id = resp.json()["manuscript"]["manuscript_id"]

    def tearDown(self):
        self.client.delete(f"/api/manuscripts/{self.manuscript_id}")

    def test_full_step3_workflow_and_persistence(self):
        """End-to-end API flow: Gap Analysis -> Gap Decision -> Novelty -> Contributions -> Edit & Accept -> Reload."""
        # 1. Mock Literature Context + LLM outputs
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
                    "authors": ["A. Smith"],
                    "methods": ["ResNet + QNN"],
                    "datasets": ["APTOS 2019"],
                    "metrics_and_results": ["QWK 0.90"],
                    "limitations": ["Downscaled 64x64 images limit lesion sensitivity."],
                    "chunk_ids": ["doc_1_chunk_1"],
                    "passages": [{"chunk_id": "doc_1_chunk_1", "section": "Limitations", "excerpt": "Limited to 64x64 images.", "text": "Limited to 64x64 images."}],
                    "missing_metadata_fields": [],
                    "metadata_complete": True,
                },
                {
                    "document_id": "doc_2",
                    "title": "Mobile Fundus Triage",
                    "doi": "10.1000/mob.2023",
                    "publication_year": 2023,
                    "authors": ["B. Jones"],
                    "methods": ["MobileNetV3"],
                    "datasets": ["IDRiD"],
                    "metrics_and_results": ["AUC 0.91"],
                    "limitations": ["No external cross-camera testing performed."],
                    "chunk_ids": ["doc_2_chunk_2"],
                    "passages": [{"chunk_id": "doc_2_chunk_2", "section": "Discussion", "excerpt": "Cross-camera validation omitted.", "text": "Cross-camera validation omitted."}],
                    "missing_metadata_fields": [],
                    "metadata_complete": True,
                },
            ],
            "evidence_passages": [
                {"chunk_id": "doc_1_chunk_1", "document_id": "doc_1", "title": "Hybrid QNN", "excerpt": "Limited to 64x64 images."},
                {"chunk_id": "doc_2_chunk_2", "document_id": "doc_2", "title": "Mobile Fundus Triage", "excerpt": "Cross-camera validation omitted."},
            ],
            "citation_relationships": [],
            "verified_claims": [],
            "metadata_warnings": [],
            "evidence_coverage": "adequate",
        }

        fake_gaps_llm = {
            "summary": "Literature reveals resolution constraints and absent cross-camera validation.",
            "gaps": [
                {
                    "title": "Potential Cross-Camera Evaluation Gap",
                    "category": "Generalization Gap",
                    "explanation": "Studies [1] and [2] lack external camera validation.",
                    "supporting_paper_indices": [1, 2],
                    "supporting_evidence_passages": ["Cross-camera validation omitted."],
                    "relevant_paper_limitations": ["No external cross-camera testing performed."],
                    "confidence_level": "high",
                    "potential_research_opportunity": "Design multi-cohort cross-camera test.",
                },
                {
                    "title": "Minor Hyperparameter Tuning Gap",
                    "category": "Reproducibility Gap",
                    "explanation": "Paper [1] omits random seed values.",
                    "supporting_paper_indices": [1],
                    "supporting_evidence_passages": ["Limited to 64x64 images."],
                    "relevant_paper_limitations": ["Downscaled 64x64 images limit lesion sensitivity."],
                    "confidence_level": "low",
                    "potential_research_opportunity": "Release deterministic training seeds.",
                },
            ],
        }

        fake_novelty_llm = {
            "novelty_label": "Potentially Distinct",
            "summary": "Manuscript introduces topological graph pooling over vascular trees, distinct from pixel-patch CNNs in [1, 2].",
            "similarities": [{"aspect": "dataset", "description": "Also uses APTOS 2019 [1].", "paper_indices": [1]}],
            "differences": [{"aspect": "method", "description": "Uses retinal vessel topology graphs rather than 64x64 patches [1].", "paper_indices": [1]}],
            "potentially_novel_aspects": ["Vascular topology representation in quantum layers"],
            "overlapping_contributions": [],
            "unestablished_novelty_areas": ["Experimental results pending"],
            "additional_literature_to_review": [{"title": "Mobile Fundus Triage", "reason": "Baseline mobile latency comparison"}],
            "dimensions_comparison": {"methods": "Distinct vascular graph representation vs [1, 2]."},
        }

        fake_contrib_llm = {
            "contributions": [
                {
                    "contribution_statement": "Formulates topological quantum pooling designed for cross-camera retinal triage.",
                    "explanation": "Bridges cross-camera generalization gaps across [1] and [2].",
                    "related_gap_id": "placeholder",
                    "supporting_paper_indices": [1, 2],
                    "difference_from_existing_work": "Preserves vessel graph geometry unlike 64x64 downscaling in [1].",
                    "validation_required": "Evaluate QWK and AUC on APTOS 2019 -> Messidor-2 transfer split.",
                }
            ],
            "refined_research_questions": [
                {
                    "question_text": "Does vascular graph pooling retain AUC across unseen Messidor-2 cameras?",
                    "related_gap_id": "placeholder",
                    "related_contribution_index": 0,
                    "rationale": "Targets cross-camera generalization gap.",
                }
            ],
            "refined_research_objectives": [
                {
                    "objective_text": "Benchmark cross-camera generalization against ResNet and MobileNetV3 baselines.",
                    "related_gap_id": "placeholder",
                    "related_contribution_index": 0,
                    "success_criteria": "AUC & QWK cross-cohort evaluation.",
                }
            ],
            "research_scope": "APTOS 2019 and Messidor-2 fundus image grading.",
            "research_assumptions": ["Vessel extraction succeeds at clinical resolution."],
            "methodological_directions": [{"direction": "Cross-camera domain evaluation", "target_gap_id": "placeholder", "validation_strategy": "LOO camera split"}],
        }

        with patch("backend.manuscript.gap_analysis_service.ManuscriptLiteratureContext.gather", return_value=fake_ctx), \
             patch("backend.manuscript.gap_analysis_service.GapAnalysisService._call_llm", return_value=fake_gaps_llm), \
             patch("backend.manuscript.novelty_analyzer.NoveltyAnalyzer._call_llm", return_value=fake_novelty_llm), \
             patch("backend.manuscript.contribution_generator.ContributionGenerator._call_llm", return_value=fake_contrib_llm):

            # Step A: Analyze gaps
            g_resp = self.client.post(f"/api/manuscripts/{self.manuscript_id}/analyze-gaps")
            self.assertEqual(g_resp.status_code, 200)
            g_data = g_resp.json()
            self.assertEqual(g_data["status"], "success")
            self.assertEqual(len(g_data["gaps"]), 2)
            self.assertEqual(len(g_data["supporting_paper_ids"]), 2)
            self.assertEqual(len(g_data["supporting_evidence_ids"]), 2)

            gap_accept_id = g_data["gaps"][0]["gap_id"]
            gap_reject_id = g_data["gaps"][1]["gap_id"]

            # Step B: Accept 1st gap, reject 2nd gap (Scenario 9)
            d1 = self.client.post(
                f"/api/manuscripts/{self.manuscript_id}/research-gaps/{gap_accept_id}/decision",
                json={"decision": "accepted", "note": "Core thesis focus"},
            )
            self.assertEqual(d1.status_code, 200)
            d2 = self.client.post(
                f"/api/manuscripts/{self.manuscript_id}/research-gaps/{gap_reject_id}/decision",
                json={"decision": "rejected", "note": "Out of scope"},
            )
            self.assertEqual(d2.status_code, 200)

            # Verify persisted state via GET /research-gaps
            get_g = self.client.get(f"/api/manuscripts/{self.manuscript_id}/research-gaps")
            self.assertEqual(get_g.status_code, 200)
            persisted_gaps = {g["gap_id"]: g for g in get_g.json()["gaps"]}
            self.assertEqual(persisted_gaps[gap_accept_id]["decision"], "accepted")
            self.assertEqual(persisted_gaps[gap_reject_id]["decision"], "rejected")
            self.assertEqual(len(get_g.json()["accepted_research_gaps"]), 1)

            # Step C: Analyze Novelty
            n_resp = self.client.post(f"/api/manuscripts/{self.manuscript_id}/analyze-novelty")
            self.assertEqual(n_resp.status_code, 200)
            n_data = n_resp.json()
            self.assertEqual(n_data["novelty_label"], "Potentially Distinct")

            # Verify GET /novelty-report
            get_n = self.client.get(f"/api/manuscripts/{self.manuscript_id}/novelty-report")
            self.assertEqual(get_n.status_code, 200)
            self.assertEqual(get_n.json()["novelty_report"]["novelty_label"], "Potentially Distinct")

            # Step D: Generate Contributions & Refinements
            c_resp = self.client.post(f"/api/manuscripts/{self.manuscript_id}/generate-contributions")
            self.assertEqual(c_resp.status_code, 200)
            c_data = c_resp.json()
            self.assertEqual(c_data["status"], "success")
            self.assertTrue(c_data["used_accepted_gaps_only"])
            contrib_id = c_data["contributions"][0]["contribution_id"]

            # Confirm candidate starts pending & does NOT overwrite manuscript accepted contributions yet
            reopened = self.client.get(f"/api/manuscripts/{self.manuscript_id}").json()["manuscript"]
            self.assertEqual(reopened["accepted_contributions"], [])
            self.assertEqual(reopened["expected_contributions"], ["Initial expected contribution"])

            # Step E: Researcher edits & accepts contribution (Scenario 10)
            ed_resp = self.client.post(
                f"/api/manuscripts/{self.manuscript_id}/contributions/{contrib_id}/decision",
                json={
                    "decision": "accepted",
                    "edited_statement": "Proposes invariant topological quantum pooling evaluated under cross-camera Messidor-2 shifts.",
                    "note": "Refined wording",
                },
            )
            self.assertEqual(ed_resp.status_code, 200)
            ed_data = ed_resp.json()
            self.assertTrue(ed_data["contribution"]["edited"])
            self.assertEqual(ed_data["contribution"]["decision"], "accepted")
            self.assertEqual(len(ed_data["accepted_contributions"]), 1)
            self.assertEqual(
                ed_data["expected_contributions"],
                ["Proposes invariant topological quantum pooling evaluated under cross-camera Messidor-2 shifts."],
            )

            # Step F: Reopen full manuscript & confirm complete persistence
            final_ms = self.client.get(f"/api/manuscripts/{self.manuscript_id}").json()["manuscript"]
            self.assertEqual(len(final_ms["accepted_research_gaps"]), 1)
            self.assertEqual(len(final_ms["accepted_contributions"]), 1)
            self.assertIsNotNone(final_ms["novelty_report"])
            self.assertIsNotNone(final_ms["refined_rq_objectives"])


if __name__ == "__main__":
    unittest.main()
