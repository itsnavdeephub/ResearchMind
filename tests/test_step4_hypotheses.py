"""Unit & Service Tests for Step 4: Intelligent Research Hypothesis Generation & Validation."""

from __future__ import annotations

import copy
import unittest
from unittest.mock import patch

from backend.agents.hypothesis import HypothesisAgent
from backend.manuscript.hypothesis_generator import (
    HypothesisGenerator,
    classify_research_paradigm,
    normalize_hypothesis_type,
)
from backend.manuscript.hypothesis_validator import (
    HypothesisValidator,
    detect_conflicting_hypotheses,
    validate_variables,
)


def _sample_quantitative_manuscript() -> dict:
    return {
        "manuscript_id": "ms_step4_test_quant",
        "title": "Topological Quantum Graph Pooling for Cross-Camera Diabetic Retinopathy Grading",
        "topic": "Diabetic Retinopathy Grading",
        "domain": "Medical AI",
        "paper_type": "Original Research Paper",
        "proposed_methodology": "Topological Quantum Graph Pooling over retinal vasculature graphs evaluated on multi-center datasets.",
        "dataset_info": "APTOS 2019 (3,662 fundus images) and Messidor-2 (1,748 fundus images)",
        "research_objectives": [
            "Develop cross-camera invariant retinal graph representations to improve Diabetic Retinopathy grading AUC."
        ],
        "research_questions": [
            "Does topological quantum graph pooling improve cross-camera Quadratic Weighted Kappa on Messidor-2 compared to classical GCNs?"
        ],
        "accepted_research_gaps": [
            {
                "gap_id": "gap_1",
                "title": "Cross-camera vascular topology shift degrades DR grading",
                "explanation": "Existing CNNs and 64x64 QNNs fail to generalize across Aptos and Messidor camera domains.",
                "decision": "accepted",
            }
        ],
        "research_gaps": [
            {
                "gap_id": "gap_1",
                "title": "Cross-camera vascular topology shift degrades DR grading",
                "explanation": "Existing CNNs and 64x64 QNNs fail to generalize across Aptos and Messidor camera domains.",
                "decision": "accepted",
            }
        ],
        "accepted_contributions": [
            {
                "contribution_id": "contrib_1",
                "contribution_statement": "A domain-invariant topological quantum graph pooling module for retinal vessel graphs.",
                "decision": "accepted",
            }
        ],
        "refined_rq_objectives": {
            "research_questions": [
                {"question_id": "rq_1", "question_text": "Does topological quantum graph pooling outperform classical GCN pooling across Messidor-2 and APTOS-2019?"}
            ],
            "research_objectives": [
                {"objective_id": "obj_1", "objective_text": "Evaluate cross-camera DR classification QWK using quantum graph pooling."}
            ],
        },
        "gap_analysis_report": {
            "supporting_literature": [
                {
                    "document_id": "doc_qnn_1",
                    "title": "Hybrid QNN for Retinal Fundus Classification",
                    "doi": "10.1000/qnn.2024",
                    "publication_year": 2024,
                    "passages": [
                        {
                            "chunk_id": "c_1",
                            "excerpt": "64x64 image downsampling lost microaneurysm detail under cross-camera evaluation.",
                        }
                    ],
                }
            ]
        },
    }


def _valid_llm_hypothesis_payload() -> dict:
    return {
        "summary": "Generated testable hypotheses linked to accepted cross-camera DR gap and topological graph contribution.",
        "hypotheses": [
            {
                "hypothesis_statement": (
                    "Replacing classical global mean graph pooling with topological quantum graph pooling "
                    "significantly increases cross-camera Quadratic Weighted Kappa on Messidor-2 retinal grading."
                ),
                "hypothesis_type": "Directional hypothesis",
                "null_alternative_pair": {
                    "h0_statement": "Topological quantum graph pooling yields no difference in cross-camera Quadratic Weighted Kappa compared to classical global mean pooling on Messidor-2.",
                    "h1_statement": "Topological quantum graph pooling achieves higher cross-camera Quadratic Weighted Kappa than classical global mean pooling on Messidor-2.",
                    "is_statistically_testable": True,
                    "pair_consistency_note": "Mutually exclusive null and one-tailed alternative hypotheses.",
                },
                "related_question_id": "rq_1",
                "related_question_text": "Does topological quantum graph pooling outperform classical GCN pooling across Messidor-2 and APTOS-2019?",
                "related_objective_id": "obj_1",
                "related_objective_text": "Evaluate cross-camera DR classification QWK using quantum graph pooling.",
                "related_gap_id": "gap_1",
                "related_gap_title": "Cross-camera vascular topology shift degrades DR grading",
                "related_contribution_id": "contrib_1",
                "related_contribution_statement": "A domain-invariant topological quantum graph pooling module for retinal vessel graphs.",
                "supporting_paper_indices": [1],
                "research_rationale": "Vascular topology preserves geometric structure invariant to fundus camera exposure; plausibility noted in doc_qnn_1.",
                "variables_involved": [
                    {
                        "variable_name": "Graph Pooling Architecture",
                        "variable_type": "Independent Variable",
                        "operational_definition": "Pooling layer applied after GCN layers (Topological Quantum Pooling vs Classical Mean Pooling).",
                        "measurement_method": "Controlled architectural ablation condition",
                        "possible_values_or_scale": "Categorical {Classical Mean, Quantum Topological}",
                        "relationship_with_hypothesis": "Determines domain-invariant structural compression.",
                        "needs_researcher_input": False,
                    },
                    {
                        "variable_name": "Cross-Camera Quadratic Weighted Kappa",
                        "variable_type": "Dependent Variable",
                        "operational_definition": "Agreement score between predicted 5-class DR grade and ophthalmologist ground truth on Messidor-2.",
                        "measurement_method": "Cohen's Quadratic Weighted Kappa across 5-fold cross-validation",
                        "possible_values_or_scale": "Continuous [-1.0, 1.0]",
                        "relationship_with_hypothesis": "Expected to increase under quantum topological pooling.",
                        "needs_researcher_input": False,
                    },
                    {
                        "variable_name": "Training Epoch Budget and Split Seed",
                        "variable_type": "Control Variable",
                        "operational_definition": "Fixed random seed, learning rate schedule, and epoch count across compared architectures.",
                        "measurement_method": "Experimental configuration log",
                        "possible_values_or_scale": "Discrete integer hyperparameters",
                        "relationship_with_hypothesis": "Prevents optimization confounders.",
                        "needs_researcher_input": False,
                    },
                ],
                "suggested_measurement_approach": "Compute Quadratic Weighted Kappa across 5 cross-validation folds on Messidor-2.",
                "testability_explanation": "Directly falsifiable via paired cross-camera benchmark ablation on Messidor-2 and APTOS-2019.",
            }
        ],
    }


class TestStep4Hypotheses(unittest.TestCase):
    """Covers Scenarios 1-11 for Hypothesis Generation, Validation, and Decisions."""

    # Scenario 1 & 2: Accepted gap traceability + logically consistent H0/H1 pair
    def test_01_02_generate_hypothesis_from_accepted_gap_and_consistent_h0_h1(self):
        ms = _sample_quantitative_manuscript()
        gen = HypothesisGenerator()

        with patch.object(gen, "_call_llm", return_value=_valid_llm_hypothesis_payload()):
            res = gen.generate_hypotheses(ms)

        self.assertEqual(res["status"], "success")
        self.assertEqual(res["research_paradigm"], "quantitative_statistical")
        self.assertTrue(res["statistical_hypotheses_applicable"])
        self.assertEqual(len(res["hypotheses"]), 1)

        hyp = res["hypotheses"][0]
        # Traceability checks
        self.assertEqual(hyp["related_research_gap"]["gap_id"], "gap_1")
        self.assertEqual(hyp["related_contribution"]["contribution_id"], "contrib_1")
        self.assertEqual(hyp["related_research_objective"]["objective_id"], "obj_1")
        self.assertEqual(hyp["related_research_question"]["question_id"], "rq_1")
        self.assertEqual(len(hyp["supporting_literature"]), 1)
        self.assertEqual(hyp["supporting_literature"][0]["doi"], "10.1000/qnn.2024")

        # Never auto-approved or proven
        self.assertEqual(hyp["approval_status"], "pending")
        self.assertFalse(hyp["added_to_manuscript"])
        self.assertEqual(hyp["empirical_status"], "Proposed (Untested)")
        self.assertTrue(hyp["experiment_mapping"]["is_recommendation_only"])
        self.assertFalse(hyp["experiment_mapping"]["actual_results_available"])

        # H0 / H1 logical consistency & validation
        pair = hyp["null_alternative_pair"]
        self.assertIsNotNone(pair)
        self.assertNotEqual(pair["h0_statement"].lower(), pair["h1_statement"].lower())
        self.assertEqual(hyp["validation_status"], "Valid candidate")
        self.assertTrue(hyp["validation_report"]["passed"])

    # Identical H0 and H1 fails logical consistency
    def test_02b_identical_h0_h1_fails_consistency(self):
        ms = _sample_quantitative_manuscript()
        payload = _valid_llm_hypothesis_payload()
        hyp = {
            "hypothesis_id": "hyp_bad_pair",
            "hypothesis_statement": payload["hypotheses"][0]["hypothesis_statement"],
            "hypothesis_type": "Alternative hypothesis (H1)",
            "null_alternative_pair": {
                "h0_statement": "Same statement as H1",
                "h1_statement": "Same statement as H1",
            },
            "related_research_objective": {"objective_id": "obj_1", "objective_text": "Improve QWK"},
            "related_research_gap": {"gap_id": "gap_1", "gap_title": "Gap 1"},
            "research_rationale": "Grounded rationale.",
            "variables_involved": payload["hypotheses"][0]["variables_involved"],
            "suggested_measurement_approach": "Quadratic Weighted Kappa",
            "testability_explanation": "Tested via cross-validation.",
        }
        val = HypothesisValidator().validate_hypothesis(hyp, ms)
        self.assertFalse(val["criteria_checks"]["logical_consistency"])
        self.assertEqual(val["validation_status"], "Needs refinement")

    # Scenario 3: Qualitative/exploratory design without forced statistical H0/H1 hypotheses
    def test_03_qualitative_exploratory_design_does_not_force_statistical_h0_h1(self):
        ms = _sample_quantitative_manuscript()
        ms["paper_type"] = "Qualitative Review Paper"
        ms["proposed_methodology"] = (
            "Systematic qualitative thematic analysis and interpretive conceptual synthesis of clinician interview transcripts."
        )
        ms["dataset_info"] = ""

        paradigm = classify_research_paradigm(ms)
        self.assertEqual(paradigm["paradigm"], "qualitative_exploratory_conceptual")
        self.assertFalse(paradigm["statistical_hypotheses_applicable"])

        # Even if LLM attempts to emit Null hypothesis (H0) and pair, generator suppresses forced H0/H1
        payload = _valid_llm_hypothesis_payload()
        payload["hypotheses"][0]["hypothesis_type"] = "Null hypothesis (H0)"
        payload["hypotheses"][0]["variables_involved"] = [
            {
                "variable_name": "Clinician Trust Framing",
                "variable_type": "Mediating Variable",
                "operational_definition": "Recurring interpretive themes in clinician trust interviews.",
                "measurement_method": "Thematic coding frequency and codebook saturation audit",
                "possible_values_or_scale": "Ordinal thematic salience",
                "relationship_with_hypothesis": "Explains adoption framing.",
                "needs_researcher_input": True,
            }
        ]
        gen = HypothesisGenerator()
        with patch.object(gen, "_call_llm", return_value=payload):
            res = gen.generate_hypotheses(ms)

        self.assertEqual(res["status"], "success")
        self.assertFalse(res["statistical_hypotheses_applicable"])
        hyp = res["hypotheses"][0]
        self.assertEqual(hyp["hypothesis_type"], "Research hypothesis")
        self.assertIsNone(hyp["null_alternative_pair"])
        self.assertIn("Not applicable", hyp["experiment_mapping"]["statistical_tests"][0])

    # Scenario 4: Missing research gaps
    def test_04_missing_research_gaps_returns_missing_gaps_status(self):
        ms = _sample_quantitative_manuscript()
        ms["accepted_research_gaps"] = []
        ms["research_gaps"] = []
        ms["research_gap"] = ""

        res = HypothesisGenerator().generate_hypotheses(ms)
        self.assertEqual(res["status"], "missing_gaps")
        self.assertEqual(res["hypotheses"], [])

    # Scenario 5: Missing research objectives
    def test_05_missing_research_objectives_returns_missing_objectives_status(self):
        ms = _sample_quantitative_manuscript()
        ms["research_objectives"] = []
        ms["refined_rq_objectives"] = {}

        res = HypothesisGenerator().generate_hypotheses(ms)
        self.assertEqual(res["status"], "missing_objectives")
        self.assertEqual(res["hypotheses"], [])

    # Scenario 6: Invalid variable definitions
    def test_06_invalid_variable_definitions_flagged(self):
        bad_vars = [
            {
                "variable_name": "X",
                "variable_type": "Unknown Type",
                "operational_definition": "tbd",
                "measurement_method": "",
                "possible_values_or_scale": "n/a",
            }
        ]
        v_check = validate_variables(bad_vars)
        self.assertFalse(v_check["valid"])
        self.assertEqual(len(v_check["invalid_variables"]), 1)

        ms = _sample_quantitative_manuscript()
        hyp = {
            "hypothesis_id": "hyp_bad_var",
            "hypothesis_statement": "Topological quantum pooling improves diabetic retinopathy grading reliability across camera sensors.",
            "hypothesis_type": "Research hypothesis",
            "related_research_objective": {"objective_id": "obj_1", "objective_text": "Improve DR QWK"},
            "related_research_gap": {"gap_id": "gap_1", "gap_title": "Gap 1"},
            "variables_involved": bad_vars,
            "suggested_measurement_approach": "Cross-camera QWK",
            "testability_explanation": "Evaluated over Messidor-2 validation folds.",
        }
        val = HypothesisValidator().validate_hypothesis(hyp, ms)
        self.assertEqual(val["validation_status"], "Needs refinement")
        self.assertFalse(val["criteria_checks"]["measurability"])

    # Scenario 7: Unmeasurable hypotheses
    def test_07_unmeasurable_hypothesis_flagged_not_testable(self):
        ms = _sample_quantitative_manuscript()
        hyp = {
            "hypothesis_id": "hyp_unmeas",
            "hypothesis_statement": "Quantum graph pooling radiates unobservable internal spiritual energy across retinal capillaries.",
            "hypothesis_type": "Research hypothesis",
            "related_research_objective": {"objective_id": "obj_1", "objective_text": "Improve DR QWK"},
            "related_research_gap": {"gap_id": "gap_1", "gap_title": "Gap 1"},
            "variables_involved": [
                {
                    "variable_name": "Spiritual Energy",
                    "variable_type": "Dependent Variable",
                    "operational_definition": "An unobservable essence that cannot be measured.",
                    "measurement_method": "cannot be measured",
                    "possible_values_or_scale": "unmeasurable",
                }
            ],
            "suggested_measurement_approach": "Cannot be measured directly",
            "testability_explanation": "This construct cannot be measured or observed quantitatively.",
        }
        val = HypothesisValidator().validate_hypothesis(hyp, ms)
        self.assertFalse(val["criteria_checks"]["measurability"])
        self.assertFalse(val["criteria_checks"]["testability"])
        self.assertEqual(val["validation_status"], "Not testable with the proposed methodology")

    # Scenario 8: Conflicting hypotheses detection
    def test_08_conflicting_hypotheses_detected(self):
        ms = _sample_quantitative_manuscript()
        base_vars = _valid_llm_hypothesis_payload()["hypotheses"][0]["variables_involved"]
        h1 = {
            "hypothesis_id": "hyp_a",
            "hypothesis_statement": "Topological quantum graph pooling significantly increases retinal grading accuracy on Messidor-2 benchmarks.",
            "hypothesis_type": "Directional hypothesis",
            "related_research_question": {"question_id": "rq_1", "question_text": "RQ1"},
            "related_research_objective": {"objective_id": "obj_1", "objective_text": "Obj1"},
            "related_research_gap": {"gap_id": "gap_1", "gap_title": "Gap1"},
            "variables_involved": base_vars,
            "suggested_measurement_approach": "QWK on Messidor-2",
            "testability_explanation": "Cross-validation comparison.",
        }
        h2 = {
            "hypothesis_id": "hyp_b",
            "hypothesis_statement": "Topological quantum graph pooling significantly decreases retinal grading accuracy on Messidor-2 benchmarks.",
            "hypothesis_type": "Directional hypothesis",
            "related_research_question": {"question_id": "rq_2", "question_text": "RQ2"},
            "related_research_objective": {"objective_id": "obj_1", "objective_text": "Obj1"},
            "related_research_gap": {"gap_id": "gap_1", "gap_title": "Gap1"},
            "variables_involved": base_vars,
            "suggested_measurement_approach": "QWK on Messidor-2",
            "testability_explanation": "Cross-validation comparison.",
        }
        conflicts = detect_conflicting_hypotheses([h1, h2])
        self.assertEqual(len(conflicts), 1)
        val = HypothesisValidator().validate_hypothesis(h1, ms, all_hypotheses=[h1, h2])
        self.assertFalse(val["criteria_checks"]["logical_consistency"])
        self.assertEqual(len(val["conflicting_hypotheses"]), 1)
        self.assertEqual(val["validation_status"], "Needs refinement")

    # Scenario 9: LLM failure fail-closed
    def test_09_llm_failure_fails_closed(self):
        ms = _sample_quantitative_manuscript()
        gen = HypothesisGenerator()
        with patch.object(gen, "_call_llm", side_effect=RuntimeError("Qwen offline")):
            res = gen.generate_hypotheses(ms)
        self.assertEqual(res["status"], "llm_failed")
        self.assertEqual(res["llm_status"], "failed")
        self.assertEqual(res["hypotheses"], [])

    # Scenario 10: Retrieval failure fail-closed
    def test_10_retrieval_failure_fails_closed(self):
        ms = _sample_quantitative_manuscript()
        ms["gap_analysis_report"] = {}  # Force live literature_context.gather()
        gen = HypothesisGenerator()
        with patch.object(
            gen.literature_context,
            "gather",
            return_value={"retrieval_status": "failed", "retrieval_error": "Qdrant unreachable", "papers": []},
        ):
            res = gen.generate_hypotheses(ms)
        self.assertEqual(res["status"], "retrieval_failed")
        self.assertEqual(res["retrieval_status"], "failed")
        self.assertEqual(res["hypotheses"], [])

    # Scenario 11 (Unit): Editing, Re-validation, and Approval Gating + Agent Delegation
    def test_11_edit_and_approval_gating_and_agent_delegation(self):
        ms = _sample_quantitative_manuscript()
        gen = HypothesisGenerator()
        with patch.object(gen, "_call_llm", return_value=_valid_llm_hypothesis_payload()):
            res = gen.generate_hypotheses(ms)

        ms["hypotheses"] = copy.deepcopy(res["hypotheses"])
        hid = ms["hypotheses"][0]["hypothesis_id"]

        # Cannot add to manuscript before acceptance
        with self.assertRaises(ValueError):
            HypothesisGenerator.apply_hypothesis_decision(ms, hid, "pending", add_to_manuscript=True)

        # Edit statement and verify re-validation + edited flag
        edited = gen.edit_hypothesis(
            ms,
            hid,
            {"hypothesis_statement": "Good results happen."},
        )
        self.assertTrue(edited["edited"])
        self.assertEqual(edited["validation_status"], "Needs refinement")

        # Restore strong testable statement -> Valid candidate
        edited = gen.edit_hypothesis(
            ms,
            hid,
            {
                "hypothesis_statement": (
                    "Topological quantum graph pooling improves cross-camera DR Quadratic Weighted Kappa "
                    "on Messidor-2 compared with Euclidean global mean pooling."
                )
            },
        )
        self.assertEqual(edited["validation_status"], "Valid candidate")

        # Accept and add to manuscript
        accepted = HypothesisGenerator.apply_hypothesis_decision(ms, hid, "accepted", add_to_manuscript=True)
        self.assertEqual(accepted["approval_status"], "accepted")
        self.assertTrue(accepted["added_to_manuscript"])
        self.assertEqual(len(ms["accepted_hypotheses"]), 1)
        self.assertEqual(len(ms["manuscript_hypotheses_added"]), 1)

        # Check type normalization helper + HypothesisAgent delegation
        self.assertEqual(normalize_hypothesis_type("H0", allow_statistical=True), "Null hypothesis (H0)")
        self.assertEqual(normalize_hypothesis_type("H0", allow_statistical=False), "Research hypothesis")
        agent = HypothesisAgent()
        with patch.object(HypothesisGenerator, "_call_llm", return_value=_valid_llm_hypothesis_payload()):
            agent_res = agent.formulate(
                "Cross-camera DR grading",
                [{"document_id": "d1", "title": "Paper 1", "text": "64x64 image downsampling degrades DR performance."}],
            )
        self.assertIn("Directional hypothesis", agent_res)


if __name__ == "__main__":
    unittest.main()
