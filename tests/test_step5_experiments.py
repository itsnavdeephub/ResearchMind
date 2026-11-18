"""Unit & Service Tests for Step 5: Intelligent Experiment Design, Recommendation & Tracking."""

from __future__ import annotations

import copy
import unittest
from unittest.mock import patch

from backend.agents.experiment import ExperimentAgent
from backend.manuscript.dataset_recommender import DatasetRecommender
from backend.manuscript.experiment_design_service import ExperimentDesignService
from backend.manuscript.experiment_recommender import (
    classify_experiment_research_design,
    export_protocol_markdown,
    plan_statistical_analysis,
    recommend_evaluation_metrics,
)
from backend.manuscript.experiment_tracker import ExperimentTracker, collect_reproducibility_metadata


def _sample_manuscript_with_approved_hypotheses(multiple: bool = False) -> dict:
    hyps = [
        {
            "hypothesis_id": "hyp_approved_1",
            "hypothesis_statement": (
                "Topological quantum graph pooling improves cross-camera Diabetic Retinopathy "
                "Quadratic Weighted Kappa on Messidor-2 compared to classical mean graph pooling."
            ),
            "hypothesis_type": "Directional hypothesis",
            "approval_status": "accepted",
            "related_research_question": {
                "question_id": "rq_1",
                "question_text": "Does topological quantum pooling improve cross-camera DR grading?",
            },
            "related_research_gap": {"gap_id": "gap_1", "gap_title": "Cross-camera domain shift"},
            "related_contribution": {"contribution_id": "c_1", "contribution_statement": "Quantum graph pooling module"},
            "variables_involved": [
                {
                    "variable_name": "Graph Pooling Method",
                    "variable_type": "Independent Variable",
                    "operational_definition": "Quantum Topological Pooling vs Classical Mean Pooling",
                    "measurement_method": "Architectural ablation factor",
                    "possible_values_or_scale": "Categorical",
                },
                {
                    "variable_name": "Quadratic Weighted Kappa (QWK)",
                    "variable_type": "Dependent Variable",
                    "operational_definition": "Agreement between predicted 5-class DR grade and reference grade",
                    "measurement_method": "Cohen's QWK across 5 stratified folds",
                    "possible_values_or_scale": "Continuous [-1, 1]",
                },
                {
                    "variable_name": "Dataset Split Seed & Learning Rate",
                    "variable_type": "Control Variable",
                    "operational_definition": "Identical random seeds and optimizer budget across models",
                    "measurement_method": "Config log",
                    "possible_values_or_scale": "Fixed",
                },
            ],
        }
    ]
    if multiple:
        hyps.append({
            "hypothesis_id": "hyp_approved_2",
            "hypothesis_statement": "Vascular topology preservation reduces false-negative severe DR classifications on unseen cameras.",
            "hypothesis_type": "Comparative hypothesis",
            "approval_status": "accepted",
            "related_research_question": {"question_id": "rq_2", "question_text": "Does topology reduce severe false negatives?"},
            "related_research_gap": {"gap_id": "gap_1", "gap_title": "Cross-camera domain shift"},
            "related_contribution": {"contribution_id": "c_1", "contribution_statement": "Quantum graph pooling module"},
            "variables_involved": [
                {
                    "variable_name": "Severe DR Sensitivity (Recall)",
                    "variable_type": "Dependent Variable",
                    "operational_definition": "Recall on proliferative DR grades 3-4",
                    "measurement_method": "Per-class recall",
                    "possible_values_or_scale": "Continuous [0, 1]",
                }
            ],
        })

    return {
        "manuscript_id": "ms_step5_unit",
        "title": "Cross-Camera Retinal Graph Grading via Topological Quantum Pooling",
        "topic": "Diabetic Retinopathy Classification",
        "domain": "Medical AI",
        "paper_type": "Original Research Paper",
        "proposed_methodology": "Controlled comparative classification ablation over APTOS 2019 and Messidor-2 retinal graphs.",
        "dataset_info": "APTOS 2019, Messidor-2",
        "research_objectives": ["Evaluate cross-camera DR classification reliability using quantum graph pooling."],
        "research_questions": ["Does quantum graph pooling generalize across unseen camera domains?"],
        "accepted_research_gaps": [{"gap_id": "gap_1", "title": "Cross-camera shift"}],
        "accepted_contributions": [{"contribution_id": "c_1", "contribution_statement": "Topological quantum pooling"}],
        "hypotheses": hyps,
        "accepted_hypotheses": hyps,
        "gap_analysis_report": {
            "supporting_literature": [
                {
                    "document_id": "doc_1",
                    "title": "Cross-Domain Retinal Grading Study",
                    "doi": "10.1000/ret.2024",
                    "publication_year": 2024,
                    "datasets": ["EyePACS"],
                    "methods": ["ResNet-50 Baseline", "Graph Attention Network"],
                }
            ]
        },
    }


def _valid_llm_experiment_payload(hids: list[str] | None = None) -> dict:
    return {
        "summary": "Structured reproducible comparative benchmark design.",
        "experiments": [
            {
                "experiment_title": "Cross-Camera DR Classification Ablation (APTOS -> Messidor-2)",
                "experiment_objective": "Compare classical GCN vs Topological Quantum Graph Pooling under domain shift.",
                "related_hypothesis_ids": hids or ["hyp_approved_1"],
                "experimental_approach": "Experimental research",
                "required_materials_and_resources": ["PyTorch + PennyLane simulator", "Vessel segmentation graphs"],
                "dataset_requirements": "Multi-center color fundus photography with 5-grade ETDRS labels.",
                "model_or_algorithm_requirements": "Classical GCN mean-pooling baseline vs Quantum Topological Pooling model.",
                "experimental_conditions": ["Baseline Classical Mean Pooling", "Proposed Quantum Topological Pooling"],
                "reproducibility_requirements": ["Fixed seeds [42, 123, 456]", "Commit hash logging"],
                "expected_observations": "Differences in cross-camera QWK and severe-grade recall (awaiting actual runs).",
                "limitations": ["Potential image resolution variance across clinics."],
                "dataset_candidates": [
                    {
                        "dataset_name": "Messidor-2",
                        "description": "Ophthalmology DR grading benchmark",
                        "access_url": "https://invented-should-be-stripped-if-unverified.org",
                        "license": "Invented-License",
                        "suitability_explanation": "Standard external cross-camera evaluation set.",
                    },
                    {
                        "dataset_name": "EyePACS",
                        "description": "Large-scale retinal fundus screening corpus",
                        "suitability_explanation": "Referenced in prior retrieved work.",
                    },
                ],
                "model_or_method_candidates": [
                    {
                        "name": "Topological Quantum Graph Pooling (Proposed)",
                        "category": "Proposed Model",
                        "purpose": "Domain-invariant topological graph readout",
                        "suitability_explanation": "Captures persistent Betti-like vascular features.",
                        "computational_requirements": "Requires quantum circuit simulator or batched GPU.",
                        "potential_limitations": ["Circuit simulation runtime scales with qubit count."],
                        "alternative_approaches": ["DiffPool / TopKPool"],
                    }
                ],
            }
        ],
    }


class TestStep5Experiments(unittest.TestCase):
    """Covers all 15 Step 5 test scenarios."""

    # 1 & 2: Single and multiple approved hypotheses mapped to experiment
    def test_01_02_design_from_single_and_multiple_approved_hypotheses(self):
        ms = _sample_manuscript_with_approved_hypotheses(multiple=True)
        svc = ExperimentDesignService()
        with patch.object(svc, "_call_llm", return_value=_valid_llm_experiment_payload(["hyp_approved_1", "hyp_approved_2"])):
            res = svc.design_experiments(ms)

        self.assertEqual(res["status"], "success")
        self.assertEqual(len(res["experiments"]), 1)
        exp = res["experiments"][0]
        self.assertEqual(exp["related_hypothesis_ids"], ["hyp_approved_1", "hyp_approved_2"])
        self.assertEqual(exp["approval_status"], "pending")
        self.assertFalse(exp["is_executed"])
        self.assertEqual(len(exp["protocol_steps"]), 13)
        # Export protocol markdown check
        md = export_protocol_markdown(ms, exp)
        self.assertIn("13. **Reproducibility Documentation:**", md)

    # 3: Missing or unapproved hypotheses must fail closed
    def test_03_missing_or_unapproved_hypotheses_blocked(self):
        ms = _sample_manuscript_with_approved_hypotheses()
        ms["hypotheses"][0]["approval_status"] = "pending"
        ms["accepted_hypotheses"] = []

        res = ExperimentDesignService().design_experiments(ms)
        self.assertEqual(res["status"], "missing_approved_hypotheses")
        self.assertEqual(res["experiments"], [])

    # 4 & 5: Dataset recommendation + anti-fabrication + missing dataset warning + custom entry
    def test_04_05_dataset_recommendations_and_missing_dataset_info(self):
        ms = _sample_manuscript_with_approved_hypotheses()
        ms["dataset_info"] = ""  # Missing dataset info
        svc = ExperimentDesignService()
        with patch.object(svc, "_call_llm", return_value=_valid_llm_experiment_payload()):
            res = svc.design_experiments(ms)

        exp = res["experiments"][0]
        self.assertTrue(exp["missing_dataset_info"])
        self.assertIsNotNone(exp["missing_dataset_warning"])

        by_name = {d["dataset_name"]: d for d in exp["dataset_recommendations"]}
        self.assertIn("EyePACS", by_name)
        self.assertEqual(by_name["EyePACS"]["source_origin"], "verified_literature")
        self.assertIn("Messidor-2", by_name)
        # Anti-fabrication: unverified AI URL and license were stripped/flagged
        self.assertEqual(by_name["Messidor-2"]["source_origin"], "ai_recommendation_unverified")
        self.assertIsNone(by_name["Messidor-2"]["access_url"])
        self.assertIn("Unverified", by_name["Messidor-2"]["license"])

        # Add custom dataset
        custom = DatasetRecommender.add_custom_dataset(exp, {"dataset_name": "IDRiD Clinic Subset", "license": "CC-BY 4.0"})
        self.assertEqual(custom["source_origin"], "researcher_provided")
        self.assertIn("IDRiD Clinic Subset", exp["selected_datasets"])

    # 6 & 7: Model recommendations tagged not trained + Variables & proposed default configs
    def test_06_07_model_recommendations_and_variable_config(self):
        ms = _sample_manuscript_with_approved_hypotheses()
        svc = ExperimentDesignService()
        with patch.object(svc, "_call_llm", return_value=_valid_llm_experiment_payload()):
            res = svc.design_experiments(ms)

        exp = res["experiments"][0]
        for mod in exp["model_recommendations"]:
            self.assertFalse(mod["is_implemented"])
            self.assertFalse(mod["is_evaluated"])
            self.assertIn("Not Trained", mod["recommendation_status"])

        cfg = exp["experimental_configuration"]
        self.assertEqual(cfg["configuration_status"], "proposed_defaults_require_approval")
        self.assertEqual(len(cfg["independent_variables"]), 1)
        self.assertEqual(len(cfg["dependent_variables"]), 1)
        self.assertEqual(len(cfg["control_variables"]), 1)

    # 8 & 9: Metric suitability across tasks + Statistical test selection
    def test_08_09_metric_suitability_and_statistical_test_selection(self):
        for domain_text, expected_task, expected_metric in [
            ("clinical image classification", "classification", "ROC-AUC"),
            ("continuous glucose forecast regression model", "regression", "RMSE"),
            ("hybrid dense passage retrieval and reranking", "retrieval", "nDCG"),
            ("generative language summarization llm", "generative_language", "Human Evaluation"),
        ]:
            ms = _sample_manuscript_with_approved_hypotheses()
            ms["proposed_methodology"] = domain_text
            d_info = classify_experiment_research_design(ms)
            self.assertEqual(d_info["task_family"], expected_task)
            metrics = recommend_evaluation_metrics(d_info, ms["hypotheses"])
            self.assertTrue(any(expected_metric in m["metric_name"] for m in metrics))

        stat_plan = plan_statistical_analysis(
            {"research_design": "Experimental research", "is_ml_appropriate": True},
            [],
        )
        self.assertTrue(stat_plan["statistical_testing_applicable"])
        self.assertIn("DO NOT report p-values", stat_plan["significance_status"])
        self.assertTrue(any("Shapiro-Wilk" in " ".join(t["assumptions"]) for t in stat_plan["hypothesis_tests"]))

    # 10: Qualitative research design never forced into ML experiments
    def test_10_qualitative_research_design_avoids_forced_ml(self):
        ms = _sample_manuscript_with_approved_hypotheses()
        ms["paper_type"] = "Qualitative Research Study"
        ms["proposed_methodology"] = "Semi-structured clinician interviews with thematic analysis and coding audit."
        svc = ExperimentDesignService()
        with patch.object(svc, "_call_llm", return_value=_valid_llm_experiment_payload()):
            res = svc.design_experiments(ms)

        self.assertEqual(res["research_design"], "Qualitative research")
        self.assertFalse(res["is_ml_appropriate"])
        exp = res["experiments"][0]
        self.assertFalse(exp["is_ml_appropriate"])
        self.assertFalse(exp["statistical_analysis_plan"]["statistical_testing_applicable"])
        self.assertTrue(any("Inter-Coder Reliability" in m["metric_name"] for m in exp["evaluation_metrics"]))

    # 11, 12, 13, 14: Approval guard, Execution failure, Actual results persistence, Reproducibility metadata
    def test_11_12_13_14_approval_execution_failure_results_and_reproducibility(self):
        ms = _sample_manuscript_with_approved_hypotheses()
        svc = ExperimentDesignService()
        with patch.object(svc, "_call_llm", return_value=_valid_llm_experiment_payload()):
            res = svc.design_experiments(ms)

        ms["experiment_designs"] = copy.deepcopy(res["experiments"])
        exp_id = ms["experiment_designs"][0]["experiment_id"]

        # Unapproved execution must fail cleanly
        with self.assertRaises(ValueError):
            ExperimentTracker.execute_experiment(ms, exp_id)

        # Approve experiment design
        approved = ExperimentDesignService.approve_experiment(ms, exp_id, decision="approved", note="Looks rigorous")
        self.assertEqual(approved["approval_status"], "approved")
        self.assertEqual(approved["experimental_configuration"]["configuration_status"], "researcher_approved")

        # Auto GPU workload blocked without runner
        blocked_rec = ExperimentTracker.execute_experiment(ms, exp_id, execution_mode="auto_gpu_training")
        self.assertEqual(blocked_rec["error_status"], "blocked_heavy_gpu_workload")
        self.assertIsNone(blocked_rec["actual_results"])

        # Execution failure with crashing runner never fabricates results
        def broken_runner(_ctx):
            raise RuntimeError("OutOfMemoryError during test run")

        fail_rec = ExperimentTracker.execute_experiment(ms, exp_id, execution_mode="registered_runner", runner=broken_runner)
        self.assertEqual(fail_rec["error_status"], "failed")
        self.assertIsNone(fail_rec["actual_results"])
        self.assertIn("OutOfMemoryError", "\n".join(fail_rec["logs"]))

        # Reproducibility metadata check
        repro = collect_reproducibility_metadata()
        self.assertIn("python_version", repro["software_environment"])
        self.assertIn("platform", repro["hardware_information"])
        self.assertIn("hardware_information", fail_rec)
        self.assertIn("software_environment", fail_rec)
        self.assertIn("random_seed", fail_rec)

        # Record genuine researcher results
        rec_res = ExperimentTracker.record_actual_results(
            ms,
            exp_id,
            metrics={"qwk": 0.914, "roc_auc": 0.952},
            dataset_version="Messidor-2 v1.1",
            model_version="QGraphPool-v2",
            random_seed=42,
            notes="Measured after manual workstation execution",
        )
        self.assertEqual(rec_res["result_origin"], "researcher_recorded")
        self.assertEqual(rec_res["metrics"]["qwk"], 0.914)
        self.assertEqual(len(ms["experiment_results"]), 1)

    # 15: LLM and retrieval failures fail closed with zero fabricated experiments + ExperimentAgent check
    def test_15_llm_and_retrieval_failures_and_agent_delegation(self):
        ms = _sample_manuscript_with_approved_hypotheses()
        svc = ExperimentDesignService()

        # LLM failure
        with patch.object(svc, "_call_llm", side_effect=RuntimeError("Qwen server timeout")):
            llm_fail = svc.design_experiments(ms)
        self.assertEqual(llm_fail["status"], "llm_failed")
        self.assertEqual(llm_fail["experiments"], [])

        # Retrieval failure
        ms["gap_analysis_report"] = {}
        with patch.object(
            svc.literature_context,
            "gather",
            return_value={"retrieval_status": "failed", "retrieval_error": "Qdrant connection refused", "papers": []},
        ):
            ret_fail = svc.design_experiments(ms)
        self.assertEqual(ret_fail["status"], "retrieval_failed")
        self.assertEqual(ret_fail["experiments"], [])

        # ExperimentAgent delegation
        agent = ExperimentAgent()
        with patch.object(ExperimentDesignService, "_call_llm", return_value=_valid_llm_experiment_payload(["hyp_ad_hoc"])):
            summary = agent.plan_experiment("Retinal DR grading", [{"document_id": "d1", "title": "Paper 1"}])
        self.assertIn("Cross-Camera DR Classification Ablation", summary)


if __name__ == "__main__":
    unittest.main()
