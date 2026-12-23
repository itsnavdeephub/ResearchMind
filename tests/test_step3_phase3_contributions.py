"""Phase 3 Unit Tests: Contribution Generation, RQ/Objective Refinement & Researcher Decisions."""

from __future__ import annotations

import unittest
from unittest.mock import patch

from backend.manuscript.contribution_generator import ContributionGenerator


def _manuscript_with_gaps() -> dict:
    return {
        "manuscript_id": "ms_contrib_01",
        "title": "Topology-Aware Quantum Graph Networks",
        "topic": "Diabetic Retinopathy Grading",
        "domain": "Medical AI",
        "problem_statement": "Cross-camera generalization degrades when retinal images are downscaled.",
        "research_objectives": ["Evaluate cross-camera generalization."],
        "research_questions": ["Does topological pooling stabilize cross-camera AUC?"],
        "proposed_methodology": "Topological Quantum Graph Pooling over retinal vessels.",
        "dataset_info": "APTOS 2019, Messidor-2",
        "experimental_status": "planned",
        "experimental_results": "",
        "expected_contributions": ["Initial draft contribution"],
        "research_gaps": [
            {
                "gap_id": "gap_1111aaaa",
                "title": "Potential Cross-Camera Generalization Gap",
                "category": "Generalization Gap",
                "explanation": "Prior work drops AUC across external datasets [1].",
                "supporting_papers": [
                    {"document_id": "doc_1", "title": "Paper A", "doi": "10.1000/a"}
                ],
                "potential_research_opportunity": "Test cross-camera robustness.",
                "evidence_coverage": "adequate",
                "decision": "accepted",
            }
        ],
        "gap_analysis_report": {
            "supporting_literature": [
                {
                    "document_id": "doc_1",
                    "title": "Paper A",
                    "doi": "10.1000/a",
                    "methods": ["CNN"],
                    "chunk_ids": ["doc_1_chunk_1"],
                    "passages": [{"chunk_id": "doc_1_chunk_1", "excerpt": "Cross-camera AUC dropped by 14%."}],
                }
            ]
        },
        "novelty_report": {"summary": "Potentially distinct topological pooling focus."},
    }


class TestStep3Phase3Contributions(unittest.TestCase):

    def test_contribution_generation_and_rq_links(self):
        """Test contribution generation + linked RQ/Objective/Gap/Contribution traces."""
        gen = ContributionGenerator()
        ms = _manuscript_with_gaps()

        # Deliberately include a premature "we demonstrated" phrase to verify integrity sanitization
        mock_llm = {
            "contributions": [
                {
                    "contribution_statement": "We demonstrated that topological quantum pooling stabilizes grading across cameras.",
                    "explanation": "Proposes invariant vascular graph pooling tailored for cross-cohort deployment.",
                    "related_gap_id": "gap_1111aaaa",
                    "supporting_paper_indices": [1],
                    "difference_from_existing_work": "Uses vascular graph topology instead of raw pixel patches [1].",
                    "validation_required": "Cross-dataset validation on Messidor-2 and APTOS 2019 using QWK and AUC.",
                }
            ],
            "refined_research_questions": [
                {
                    "question_text": "To what extent does vascular graph pooling improve external-cohort AUC compared to [1]?",
                    "related_gap_id": "gap_1111aaaa",
                    "related_contribution_index": 0,
                    "rationale": "Directly tests cross-camera stability.",
                }
            ],
            "refined_research_objectives": [
                {
                    "objective_text": "Benchmark topological pooling against CNN baselines under cross-camera splits.",
                    "related_gap_id": "gap_1111aaaa",
                    "related_contribution_index": 0,
                    "success_criteria": "Measure AUC variance across camera vendors.",
                }
            ],
            "research_scope": "Evaluates fundus imaging datasets APTOS 2019 and Messidor-2.",
            "research_assumptions": ["Vascular segmentation masks remain extractable under low lighting."],
            "methodological_directions": [
                {"direction": "Add vessel-graph edge normalization", "target_gap_id": "gap_1111aaaa", "validation_strategy": "Ablation"}
            ],
        }

        with patch.object(gen, "_call_llm", return_value=mock_llm):
            res = gen.generate_contributions_and_refinements(ms)

        self.assertEqual(res["status"], "success")
        self.assertTrue(res["used_accepted_gaps_only"])
        self.assertEqual(len(res["contributions"]), 1)

        c = res["contributions"][0]
        self.assertTrue(c["contribution_id"].startswith("contrib_"))
        # Premature "we demonstrated that" sanitized cleanly because experimental_status is 'planned'
        self.assertNotIn("we demonstrated that", c["contribution_statement"].lower())
        self.assertEqual(c["decision"], "pending")
        self.assertEqual(c["related_research_gap"]["gap_id"], "gap_1111aaaa")
        self.assertIn("validation_required", c)

        # Verify RQ -> Objective -> Gap -> Contribution linking
        rqs = res["refined_rq_objectives"]["research_questions"]
        objs = res["refined_rq_objectives"]["research_objectives"]
        self.assertEqual(len(rqs), 1)
        self.assertEqual(len(objs), 1)
        self.assertEqual(rqs[0]["related_gap_id"], "gap_1111aaaa")
        self.assertEqual(rqs[0]["related_contribution_id"], c["contribution_id"])
        self.assertEqual(rqs[0]["related_objective_id"], objs[0]["objective_id"])

    def test_researcher_edit_and_accept_contribution_requires_approval(self):
        """Scenario 10: Researcher edits and accepts contribution; only accepted ones enter accepted_contributions."""
        ms = _manuscript_with_gaps()
        ms["candidate_contributions"] = [
            {
                "contribution_id": "contrib_aa11",
                "contribution_statement": "Original candidate contribution statement.",
                "explanation": "Initial explanation.",
                "decision": "pending",
                "edited": False,
            },
            {
                "contribution_id": "contrib_bb22",
                "contribution_statement": "Second candidate contribution statement.",
                "explanation": "Second explanation.",
                "decision": "pending",
                "edited": False,
            },
        ]

        # Initially expected_contributions unchanged until researcher accepts
        self.assertEqual(ms["expected_contributions"], ["Initial draft contribution"])

        # Reject second contribution
        ContributionGenerator.apply_contribution_decision(ms, "contrib_bb22", decision="rejected")
        self.assertEqual(ms["accepted_contributions"], [])
        self.assertEqual(ms["expected_contributions"], ["Initial draft contribution"])

        # Edit and accept first contribution
        updated = ContributionGenerator.apply_contribution_decision(
            ms,
            "contrib_aa11",
            decision="accepted",
            edited_statement="Researcher-refined invariant vascular graph pooling design.",
            note="Verified scope for IEEE TMI submission.",
        )

        self.assertTrue(updated["edited"])
        self.assertEqual(updated["decision"], "accepted")
        self.assertEqual(updated["contribution_statement"], "Researcher-refined invariant vascular graph pooling design.")
        self.assertEqual(len(ms["accepted_contributions"]), 1)
        self.assertEqual(ms["expected_contributions"], ["Researcher-refined invariant vascular graph pooling design."])

    def test_llm_failure_returns_empty_contributions_without_auto_approval(self):
        """Scenario 8: LLM failure during contribution generation fails closed."""
        gen = ContributionGenerator()
        ms = _manuscript_with_gaps()

        with patch.object(gen, "_call_llm", side_effect=RuntimeError("Qwen connection error")):
            res = gen.generate_contributions_and_refinements(ms)

        self.assertEqual(res["status"], "llm_failed")
        self.assertEqual(res["llm_status"], "failed")
        self.assertEqual(res["contributions"], [])


if __name__ == "__main__":
    unittest.main()
