"""Unit & Service Tests for Step 6: Intelligent Manuscript Section Generation & Writing Engine."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from backend.manuscript.citation_manager import CitationManager
from backend.manuscript.manuscript_manager import ManuscriptManager
from backend.manuscript.manuscript_validator import ManuscriptValidator
from backend.manuscript.paper_writer import PaperWriter
from backend.manuscript.writing_engine import (
    RESULTS_PENDING_BANNER,
    AcademicWritingEngine,
)


def _sample_evidence_success():
    return {
        "retrieval_status": "success",
        "retrieval_error": None,
        "evidence_items": [
            {
                "citation_index": 1,
                "evidence_id": "doc_ret_1_ev_1",
                "source_paper_id": "doc_ret_1",
                "document_id": "doc_ret_1",
                "title": "Hybrid Quantum Graph Networks for Retinal Grading",
                "authors": ["A. Smith"],
                "publication_year": 2024,
                "doi": "10.1000/ret.2024",
                "page_or_section": "Section 3: Methodology",
                "supporting_passage": "Topological graph features preserved vascular biomarkers across cameras.",
                "snippet": "Topological graph features preserved vascular biomarkers across cameras.",
            }
        ],
        "evidence_prompt_text": '[1] "Hybrid Quantum Graph Networks for Retinal Grading" (DOI: 10.1000/ret.2024)',
    }


def _create_rich_manuscript(mgr: ManuscriptManager, with_actual_results: bool = False) -> dict:
    payload = {
        "title": "Topological Quantum Graph Pooling for Cross-Camera Diabetic Retinopathy Grading",
        "topic": "Cross-Camera Diabetic Retinopathy Grading",
        "domain": "Medical AI",
        "keywords": ["diabetic retinopathy", "quantum graph pooling", "cross-camera generalization"],
        "problem_statement": "Cross-camera domain shift degrades diabetic retinopathy grading performance in clinical settings.",
        "research_objectives": ["Evaluate topological quantum graph pooling for cross-camera diabetic retinopathy grading."],
        "research_questions": ["Does topological quantum graph pooling improve cross-camera diabetic retinopathy Kappa on Messidor-2?"],
        "research_gap": "Existing retinal fundus models degrade across APTOS 2019 and Messidor-2 camera distributions.",
        "expected_contributions": ["Domain-invariant topological quantum graph pooling module"],
        "paper_type": "Original Research Paper",
        "proposed_methodology": "Topological quantum graph pooling trained on APTOS 2019 vascular graphs and evaluated on Messidor-2.",
        "dataset_info": "APTOS 2019, Messidor-2",
        "experimental_status": "completed" if with_actual_results else "planned",
        "accepted_research_gaps": [{"gap_id": "gap_1", "title": "Cross-camera domain shift", "explanation": "Camera domain mismatch.", "decision": "accepted"}],
        "accepted_contributions": [{"contribution_id": "c_1", "contribution_statement": "Topological quantum pooling for retinal vessel graphs.", "decision": "accepted"}],
        "accepted_hypotheses": [{"hypothesis_id": "hyp_1", "hypothesis_type": "Directional hypothesis", "hypothesis_statement": "Topological quantum graph pooling improves cross-camera diabetic retinopathy Kappa on Messidor-2."}],
        "experiment_designs": [
            {
                "experiment_id": "exp_1",
                "experiment_title": "Cross-Camera Diabetic Retinopathy Topological Pooling Ablation",
                "approval_status": "approved",
                "experimental_approach": "Experimental research",
                "research_methodology": "Topological quantum graph pooling evaluated across APTOS 2019 and Messidor-2",
                "selected_datasets": ["APTOS 2019", "Messidor-2"],
                "selected_models": ["Topological Quantum Graph Pooling"],
                "independent_variables": [{"variable_name": "Graph Pooling Layer"}],
                "dependent_variables": [{"variable_name": "Quadratic Weighted Kappa"}],
                "control_variables": [{"variable_name": "Random Seed 42"}],
                "evaluation_metrics": [{"metric_name": "Quadratic Weighted Kappa"}],
                "experimental_configuration": {"validation_strategy": "5-fold CV", "random_seeds": [42, 123, 456]},
            }
        ],
        "citations": [
            {
                "title": "Hybrid Quantum Graph Networks for Retinal Grading",
                "authors": ["A. Smith"],
                "publication_year": 2024,
                "doi": "10.1000/ret.2024",
                "document_id": "doc_ret_1",
            }
        ],
    }
    if with_actual_results:
        payload["experiment_results"] = [
            {
                "result_id": "res_1",
                "experiment_id": "exp_1",
                "dataset_version": "Messidor-2 v1.1",
                "model_version": "TQGP-v2",
                "random_seed": 42,
                "metrics": {"qwk": 0.914, "roc_auc": 0.952},
                "result_origin": "researcher_recorded",
            }
        ]
    return mgr.create_manuscript(payload)


class TestStep6Sections(unittest.TestCase):
    """Covers Scenarios 1-15 for Section Generation, Integrity, Versions, Consistency, and Writing Engine."""

    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.mgr = ManuscriptManager(storage_dir=Path(self.tmpdir.name))
        self.writer = PaperWriter(manager=self.mgr)
        self.validator = ManuscriptValidator()

    def tearDown(self):
        self.tmpdir.cleanup()

    # 1 & 2 & 6 & 7: Introduction & Literature Review generation + citation integrity & provenance
    def test_01_02_06_07_intro_and_lit_review_generation_with_provenance(self):
        ms = _create_rich_manuscript(self.mgr)
        mid = ms["manuscript_id"]

        intro_text = (
            "## 1. Introduction\n\n"
            "Automated diabetic retinopathy grading degrades under cross-camera domain shift [1]. "
            "Prior studies demonstrated topological graph features preserve biomarkers [1] [99]. "
            "Accordingly, we investigate topological quantum graph pooling for cross-camera Messidor-2 generalization."
        )
        with (
            patch.object(self.writer.generator.evidence_collector, "collect_for_section_with_status", return_value=_sample_evidence_success()),
            patch.object(self.writer.generator, "_call_qwen", return_value=intro_text),
        ):
            res = self.writer.generate_single_section(mid, "introduction")

        self.assertEqual(res["status"], "success")
        sec = res["section"]
        # Scenario 6: [99] is unregistered and MUST NOT be included in valid evidence_references
        self.assertEqual(sec["evidence_references"], [1])
        # Scenario 7: Claim-to-evidence provenance populated with DOI, section, evidence_id
        prov = sec["evidence_provenance"]
        self.assertTrue(any(p.get("evidence_id") == "doc_ret_1_ev_1" and p.get("doi") == "10.1000/ret.2024" for p in prov))

        # Scenario 2: Related Work / Literature Review
        lit_text = (
            "## 2. Related Work / Literature Review\n\n"
            "Graph-based retinal grading methods rely on local vessel connectivity [1]. "
            "However, cross-camera domain generalization remains limited without explicit topological invariants [1]."
        )
        with (
            patch.object(self.writer.generator.evidence_collector, "collect_for_section_with_status", return_value=_sample_evidence_success()),
            patch.object(self.writer.generator, "_call_qwen", return_value=lit_text),
        ):
            lit_res = self.writer.generate_single_section(mid, "related-work-literature-review")
        self.assertEqual(lit_res["status"], "success")
        self.assertIn("[1]", lit_res["section"]["content"])

    # 3: Methodology generation using Step 4 hypotheses & Step 5 experiment setup
    def test_03_methodology_uses_approved_hypotheses_and_experiments(self):
        ms = _create_rich_manuscript(self.mgr)
        mid = ms["manuscript_id"]
        captured_prompts = []

        def fake_qwen(sys_p, usr_p, max_tokens=3200):
            captured_prompts.append(usr_p)
            return (
                "## 4. Proposed Methodology\n\n"
                "To test approved hypothesis hyp_1, Topological Quantum Graph Pooling is evaluated on APTOS 2019 and Messidor-2 "
                "using Quadratic Weighted Kappa across 5-fold CV with random seed 42."
            )

        with (
            patch.object(self.writer.generator.evidence_collector, "collect_for_section_with_status", return_value=_sample_evidence_success()),
            patch.object(self.writer.generator, "_call_qwen", side_effect=fake_qwen),
        ):
            res = self.writer.generate_single_section(mid, "proposed-methodology")

        self.assertEqual(res["status"], "success")
        self.assertTrue(any("hyp_1" in p and "exp_1" in p for p in captured_prompts))
        self.assertIn("Messidor-2", res["section"]["content"])

    # 4: Results generation WITHOUT actual experimental data
    def test_04_results_without_data_shows_pending_banner_zero_fabrication(self):
        ms = _create_rich_manuscript(self.mgr, with_actual_results=False)
        mid = ms["manuscript_id"]

        res = self.writer.generate_single_section(mid, "results-and-experimental-analysis")
        self.assertEqual(res["status"], "success")
        content = res["section"]["content"]
        self.assertIn(RESULTS_PENDING_BANNER, content)
        self.assertNotIn("94.", content)
        self.assertEqual(res["verification"]["status"], "verified")

    # 5: Results generation WITH actual Step 5 experiment records
    def test_05_results_with_actual_records_injects_verified_metrics(self):
        ms = _create_rich_manuscript(self.mgr, with_actual_results=True)
        mid = ms["manuscript_id"]
        captured_prompts = []

        def fake_qwen(sys_p, usr_p, max_tokens=3200):
            captured_prompts.append(usr_p)
            return "## 5. Results and Experimental Analysis\n\nOn Messidor-2 v1.1 (seed 42), TQGP-v2 recorded QWK = 0.914 and ROC-AUC = 0.952."

        with (
            patch.object(self.writer.generator.evidence_collector, "collect_for_section_with_status", return_value={"retrieval_status": "empty", "retrieval_error": None, "evidence_items": [], "evidence_prompt_text": ""}),
            patch.object(self.writer.generator, "_call_qwen", side_effect=fake_qwen),
        ):
            res = self.writer.generate_single_section(mid, "results-and-experimental-analysis")

        self.assertEqual(res["status"], "success")
        self.assertTrue(any("0.914" in p for p in captured_prompts))
        self.assertIn("0.914", res["section"]["content"])

    # 8 & 9: Missing evidence & unsupported claims flagged
    def test_08_09_missing_evidence_and_unsupported_fabricated_results_flagged(self):
        ms = _create_rich_manuscript(self.mgr, with_actual_results=False)
        mid = ms["manuscript_id"]
        empty_ev = {"retrieval_status": "empty", "retrieval_error": None, "evidence_items": [], "evidence_prompt_text": ""}
        captured = []

        def fake_qwen(sys_p, usr_p, max_tokens=3200):
            captured.append(usr_p)
            return "Prior studies show diabetic retinopathy models fail without domain adaptation [Requires researcher verification / additional evidence]."

        with (
            patch.object(self.writer.generator.evidence_collector, "collect_for_section_with_status", return_value=empty_ev),
            patch.object(self.writer.generator, "_call_qwen", side_effect=fake_qwen),
        ):
            res = self.writer.generate_single_section(mid, "introduction")

        self.assertIn("INSUFFICIENT LITERATURE EVIDENCE", captured[0])
        prov = res["section"]["evidence_provenance"]
        self.assertTrue(any(p["claim_to_evidence_relationship"] == "requires_researcher_evidence" for p in prov))

        # Manually write fabricated metrics into unconducted Results -> validator MUST flag it
        self.mgr.update_section(mid, "results-and-experimental-analysis", "Our model achieved 96.4% accuracy with p < 0.001.")
        reloaded = self.mgr.get_manuscript(mid)
        res_sec = next(s for s in reloaded["sections"] if s["section_id"] == "results-and-experimental-analysis")
        ver = self.validator.verify_section(res_sec, reloaded, CitationManager(reloaded["citations"]))
        self.assertEqual(ver["status"], "flagged")
        self.assertTrue(any(i.get("code") == "FABRICATED_METRICS_DETECTED" for i in ver["issues"]))

    # 10: Cross-section consistency checks
    def test_10_cross_section_consistency_detects_mismatches(self):
        ms = _create_rich_manuscript(self.mgr, with_actual_results=False)
        ms["problem_statement"] = "Astrophysics supernova redshift modeling calibration."  # Unrelated to Retinopathy title!
        ms["sections"].append({
            "section_id": "discussion",
            "section_title": "Discussion",
            "content": "Our proposed framework achieved 93.5% accuracy and p < 0.01 across benchmarks [88].",
        })
        rep = self.validator.check_cross_section_consistency(ms, CitationManager(ms["citations"]))
        self.assertFalse(rep["passed"])
        codes = {i["code"] for i in rep["issues"]}
        self.assertIn("TITLE_PROBLEM_MISMATCH", codes)
        self.assertIn("DISCUSSION_CLAIMS_UNCONDUCTED_RESULTS", codes)
        self.assertIn("CITATION_REFERENCE_MISMATCH", codes)

    # 11 & 12: Version history, comparison, restore, Academic Writing Engine + numeric preservation, and approval protection
    def test_11_12_versions_academic_improve_paragraph_regen_and_approval_protection(self):
        ms = _create_rich_manuscript(self.mgr)
        mid = ms["manuscript_id"]

        self.mgr.update_section(mid, "introduction", "Paragraph one mentions accuracy 0.91 [1].\n\nParagraph two needs stronger transitions.")
        # Academic Writing Improvement preserving numbers
        with patch.object(
            self.writer.generator,
            "_call_qwen",
            return_value="Paragraph one demonstrates benchmark accuracy of 0.91 [1].\n\nFurthermore, paragraph two establishes clear transitions.",
        ):
            imp = self.writer.generate_single_section(mid, "introduction", action="improve_academic_writing")
        self.assertEqual(imp["status"], "success")
        self.assertTrue(imp["section"]["generation_metadata"]["numeric_preservation"]["preserved"])

        # Numeric alteration check detection
        chk = AcademicWritingEngine.check_numeric_preservation("Achieved 0.91.", "Achieved 0.95.")
        self.assertFalse(chk["preserved"])

        # Single paragraph regeneration (paragraph_index=1) leaves Paragraph 0 untouched
        with patch.object(
            self.writer.generator,
            "_call_qwen",
            return_value="Revised paragraph two provides rigorous formal continuity.",
        ):
            para_res = self.writer.generate_single_section(mid, "introduction", action="regenerate", paragraph_index=1)
        self.assertIn("Paragraph one demonstrates benchmark accuracy of 0.91 [1].", para_res["section"]["content"])
        self.assertIn("Revised paragraph two provides rigorous formal continuity.", para_res["section"]["content"])

        # Version comparison & restore
        versions = self.mgr.get_section_versions(mid, "introduction", compare_v1=1, compare_v2=2)
        self.assertGreaterEqual(len(versions["version_history"]), 3)
        self.assertTrue(versions["comparison"]["has_changes"])

        restored = self.mgr.restore_section_version(mid, "introduction", 1)
        self.assertEqual(restored["content"], "Paragraph one mentions accuracy 0.91 [1].\n\nParagraph two needs stronger transitions.")

        # Researcher approval protects against silent overwrite
        self.mgr.approve_section(mid, "introduction", decision="approved")
        protected = self.writer.generate_single_section(mid, "introduction", force_overwrite=False)
        self.assertEqual(protected["status"], "approved_section_protected")
        # Content remains unchanged
        self.assertEqual(self.mgr.get_section(mid, "introduction")["content"], restored["content"])

        # Reject decision works cleanly
        rejected = self.mgr.approve_section(mid, "introduction", decision="rejected", note="Needs more citations")
        self.assertEqual(rejected["generation_status"], "rejected")

    # 13 & 14: LLM failure and Retrieval failure fail closed cleanly
    def test_13_14_llm_and_retrieval_failures_fail_closed(self):
        ms = _create_rich_manuscript(self.mgr)
        mid = ms["manuscript_id"]
        self.mgr.update_section(mid, "introduction", "Existing human-edited draft.")

        # 13. LLM failure preserves existing content & returns llm_failed
        with (
            patch.object(self.writer.generator.evidence_collector, "collect_for_section_with_status", return_value=_sample_evidence_success()),
            patch("backend.manuscript.section_generator.requests.post", side_effect=RuntimeError("Qwen down")),
        ):
            llm_fail = self.writer.generate_single_section(mid, "introduction")
        self.assertEqual(llm_fail["status"], "llm_failed")
        self.assertEqual(self.mgr.get_section(mid, "introduction")["content"], "Existing human-edited draft.")

        # 14. Retrieval failure on literature-dependent section returns retrieval_failed
        with patch.object(
            self.writer.generator.evidence_collector,
            "collect_for_section_with_status",
            return_value={"retrieval_status": "failed", "retrieval_error": "Qdrant unreachable", "evidence_items": [], "evidence_prompt_text": ""},
        ):
            ret_fail = self.writer.generate_single_section(mid, "related-work-literature-review")
        self.assertEqual(ret_fail["status"], "retrieval_failed")
        self.assertEqual(ret_fail["section"]["content"], "")

    # 15: Manuscript types structure adaptation
    def test_15_manuscript_types_adapt_section_structures(self):
        for mtype, expected_sec in [
            ("Survey Paper", "literature-review-taxonomy"),
            ("Conference Paper", "hypotheses-methodology"),
            ("Short Communication", "results-discussion"),
        ]:
            m = self.mgr.create_manuscript({"title": f"Test {mtype}", "paper_type": mtype})
            sec_ids = [s["section_id"] for s in m["sections"]]
            self.assertIn(expected_sec, sec_ids)


if __name__ == "__main__":
    unittest.main()
