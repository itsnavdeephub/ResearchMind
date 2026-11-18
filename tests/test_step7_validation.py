"""Unit & Service Tests for Step 7: Manuscript Quality Validation & Academic Integrity Checking."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from backend.manuscript.citation_manager import CitationManager
from backend.manuscript.manuscript_manager import ManuscriptManager
from backend.manuscript.validation_orchestrator import ValidationOrchestrator


def _build_complete_consistent_manuscript(mgr: ManuscriptManager, with_results: bool = True) -> dict:
    payload = {
        "title": "Topological Quantum Graph Pooling for Cross-Camera Diabetic Retinopathy Grading",
        "topic": "Diabetic Retinopathy Grading",
        "domain": "Medical AI",
        "keywords": ["diabetic retinopathy", "quantum graph pooling", "cross-camera grading"],
        "problem_statement": "Cross-camera domain shift degrades diabetic retinopathy grading across clinical retinal cameras.",
        "research_objectives": ["Develop topological quantum graph pooling to improve cross-camera diabetic retinopathy grading."],
        "research_questions": ["Does topological quantum graph pooling improve cross-camera diabetic retinopathy grading Kappa on Messidor-2?"],
        "research_gap": "Existing retinal models fail cross-camera generalization.",
        "paper_type": "Original Research Paper",
        "target_publisher": "IEEE",
        "proposed_methodology": "Topological quantum graph pooling over retinal vessel graphs trained on APTOS and evaluated on Messidor-2.",
        "dataset_info": "APTOS 2019, Messidor-2",
        "experimental_status": "completed" if with_results else "planned",
        "accepted_hypotheses": [
            {
                "hypothesis_id": "hyp_1",
                "hypothesis_statement": "Topological quantum graph pooling improves cross-camera diabetic retinopathy grading Kappa on Messidor-2.",
                "approval_status": "accepted",
            }
        ],
        "experiment_designs": [
            {
                "experiment_id": "exp_1",
                "experiment_title": "Topological Quantum Graph Pooling Evaluation on Messidor-2",
                "experiment_objective": "Compare classical pooling against topological quantum graph pooling for diabetic retinopathy grading.",
                "research_methodology": "Topological quantum graph pooling over retinal vessel graphs trained on APTOS and evaluated on Messidor-2.",
                "approval_status": "approved",
            }
        ],
        "citations": [
            {
                "title": "Topological Quantum Graph Networks for Retinal Grading",
                "authors": ["A. Smith"],
                "publication_year": 2024,
                "doi": "10.1000/tqgn.2024",
                "document_id": "doc_1",
                "snippet": "Topological quantum graph pooling improved cross-camera diabetic retinopathy grading.",
            }
        ],
    }
    if with_results:
        payload["experiment_results"] = [
            {
                "result_id": "res_1",
                "experiment_id": "exp_1",
                "metrics": {"qwk": 0.914},
                "result_origin": "researcher_recorded",
            }
        ]
    ms = mgr.create_manuscript(payload)
    mid = ms["manuscript_id"]

    # Fill all required sections coherently
    section_texts = {
        "abstract": (
            "Cross-camera domain shift degrades diabetic retinopathy grading performance. "
            "We propose topological quantum graph pooling to improve Messidor-2 diabetic retinopathy grading. "
            "Experiments evaluated with QWK recorded 0.914."
        ),
        "keywords": "**Keywords:** diabetic retinopathy, quantum graph pooling, cross-camera grading",
        "introduction": "Diabetic retinopathy grading across cameras remains challenging [1]. Our objective improves cross-camera Kappa on Messidor-2.",
        "related-work-literature-review": "Prior retinal grading studies explored graph pooling [1]. Cross-camera shift persists in clinical settings [1].",
        "research-gap": "Existing retinal graph networks lack topological invariants across camera vendors [1].",
        "proposed-methodology": "Topological quantum graph pooling over retinal vessel graphs trained on APTOS and evaluated on Messidor-2.",
        "results-and-experimental-analysis": "On Messidor-2 diabetic retinopathy grading evaluation, topological quantum graph pooling achieved QWK of 0.914.",
        "discussion": "The Messidor-2 QWK of 0.914 supports topological quantum graph pooling efficacy in diabetic retinopathy grading [1].",
        "limitations": "Clinical evaluation currently covers APTOS and Messidor-2 camera cohorts only.",
        "future-work": "Future work will validate topological quantum graph pooling across prospective clinical deployments.",
        "conclusion": "Topological quantum graph pooling achieved strong Messidor-2 diabetic retinopathy grading stability aligned with our objectives.",
        "references": "[1] A. Smith, Topological Quantum Graph Networks for Retinal Grading, 2024.",
    }
    for sid, txt in section_texts.items():
        if any(s["section_id"] == sid for s in ms["sections"]):
            mgr.update_section(mid, sid, txt, evidence_references=[1] if "[1]" in txt else [])

    # Pre-attach verified metadata and verified claim support for clean scenario
    ms = mgr.get_manuscript(mid)
    cm = CitationManager.load_from_manuscript(ms)
    cm.attach_reference_verification(1, {"index": 1, "authentic": True, "doi_status": "verified"})
    cm.attach_claim_verification("c_intro_1", {"verdict": "SUPPORTED", "source_paper_ids": ["doc_1"], "chunk_ids": ["ch_1"], "excerpts": ["Topological quantum graph pooling improved cross-camera diabetic retinopathy grading."]})
    cm.attach_claim_verification("c_rw_1", {"verdict": "SUPPORTED", "source_paper_ids": ["doc_1"], "chunk_ids": ["ch_1"], "excerpts": ["Graph pooling studied in retinal grading."]})
    cm.attach_claim_verification("c_gap_1", {"verdict": "SUPPORTED", "source_paper_ids": ["doc_1"], "chunk_ids": ["ch_1"], "excerpts": ["Lack topological invariants across camera vendors."]})
    cm.attach_claim_verification("c_disc_1", {"verdict": "SUPPORTED", "source_paper_ids": ["doc_1"], "chunk_ids": ["ch_1"], "excerpts": ["Topological quantum graph pooling efficacy in diabetic retinopathy grading."]})
    for sec in ms["sections"]:
        if sec["section_id"] == "introduction":
            sec["claims"] = [{"claim_id": "c_intro_1", "claim_text": "Diabetic retinopathy grading across cameras remains challenging [1].", "requires_citation": True, "cited_indices": [1], "verification_status": "supported"}]
        elif sec["section_id"] == "related-work-literature-review":
            sec["claims"] = [{"claim_id": "c_rw_1", "claim_text": "Prior retinal grading studies explored graph pooling [1].", "requires_citation": True, "cited_indices": [1], "verification_status": "supported"}]
        elif sec["section_id"] == "research-gap":
            sec["claims"] = [{"claim_id": "c_gap_1", "claim_text": "Existing retinal graph networks lack topological invariants across camera vendors [1].", "requires_citation": True, "cited_indices": [1], "verification_status": "supported"}]
        elif sec["section_id"] == "discussion":
            sec["claims"] = [{"claim_id": "c_disc_1", "claim_text": "The Messidor-2 QWK of 0.914 supports topological quantum graph pooling efficacy in diabetic retinopathy grading [1].", "requires_citation": True, "cited_indices": [1], "verification_status": "supported"}]
    cm.save_to_manuscript(ms)
    mgr.save_manuscript(ms)
    return mgr.get_manuscript(mid)


class TestStep7Validation(unittest.TestCase):
    """Covers Scenarios 1-16 for Quality Validation, Academic Integrity & Persistence."""

    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.mgr = ManuscriptManager(storage_dir=Path(self.tmpdir.name))
        self.orch = ValidationOrchestrator()

    def tearDown(self):
        self.tmpdir.cleanup()

    # 1 & 16: Consistent manuscript passes + validation report persistence without overwriting approved content
    def test_01_16_consistent_manuscript_passes_and_persists(self):
        ms = _build_complete_consistent_manuscript(self.mgr, with_results=True)
        mid = ms["manuscript_id"]
        self.mgr.approve_section(mid, "introduction", decision="approved")
        ms = self.mgr.get_manuscript(mid)

        rep = self.orch.validate_manuscript(ms, self.mgr, verify_claims=False, verify_references=False)
        self.assertEqual(rep["overall_status"], "passed")
        self.assertEqual(rep["status_counts"]["failed"], 0)
        self.assertIn("No arbitrary numeric quality score", rep["scoring_policy_note"])

        # Reload persisted manuscript -> approved content intact, report & history saved
        reloaded = self.mgr.get_manuscript(mid)
        self.assertIsNotNone(reloaded["validation_report"])
        self.assertEqual(len(reloaded["validation_history"]), 1)
        intro = next(s for s in reloaded["sections"] if s["section_id"] == "introduction")
        self.assertEqual(intro["generation_status"], "approved")

    # 2 & 3: Contradictory objectives/hypotheses and methodology diverging from experiment configuration
    def test_02_03_contradictory_objectives_hypotheses_and_methodology_mismatch(self):
        ms = _build_complete_consistent_manuscript(self.mgr, with_results=True)
        ms["accepted_hypotheses"] = [
            {"hypothesis_id": "hyp_bad", "hypothesis_statement": "Astrophysics dark matter lensing determines supernova parallax.", "approval_status": "accepted"}
        ]
        ms["experiment_designs"][0]["experiment_title"] = "Options Pricing Stochastic Simulation"
        ms["experiment_designs"][0]["experiment_objective"] = "Estimate European derivatives volatility."
        ms["experiment_designs"][0]["research_methodology"] = "Finance options Monte Carlo pricing simulator."
        rep = self.orch.validate_manuscript(ms, self.mgr, verify_claims=False, verify_references=False)
        codes = {i["code"] for i in rep["issues"]}
        self.assertIn("RQ_HYPOTHESIS_MISMATCH", codes)
        self.assertIn("METHODOLOGY_EXPCONFIG_MISMATCH", codes)

    # 4, 5, 6, 7: Missing citations, invalid DOI, real-but-irrelevant reference, unsupported/contradicted claims
    def test_04_05_06_07_citation_doi_irrelevant_real_ref_and_unsupported_claims(self):
        ms = _build_complete_consistent_manuscript(self.mgr, with_results=True)
        mid = ms["manuscript_id"]
        cm = CitationManager.load_from_manuscript(ms)
        # Register second authentic paper in completely unrelated astronomy field
        idx2 = cm.register_source({
            "title": "Exoplanet Atmospheric Spectroscopy Analysis",
            "doi": "10.1000/astro.2024",
            "document_id": "doc_astro",
            "snippet": "Hot Jupiter transmission spectra show methane absorption.",
        })
        cm.attach_reference_verification(1, {"index": 1, "authentic": False, "doi_status": "invalid"})
        cm.attach_reference_verification(idx2, {"index": idx2, "authentic": True, "doi_status": "verified"})
        cm.attach_claim_verification("c_bad", {"verdict": "CONTRADICTED", "explanation": "Retrieved evidence contradicts claim."})
        cm.attach_claim_verification("c_irrel", {"verdict": "UNRESOLVED", "explanation": "Paper is unrelated to diabetes."})
        cm.save_to_manuscript(ms)

        intro = next(s for s in ms["sections"] if s["section_id"] == "introduction")
        intro["content"] += " Uncited empirical claim states baseline drops 40% [99]."
        intro["claims"] = [
            {"claim_id": "c_uncited", "claim_text": "Global baselines drop by forty percent without citation.", "requires_citation": True, "cited_indices": []},
            {"claim_id": "c_bad", "claim_text": "Graph pooling guarantees zero retinal errors [1].", "requires_citation": True, "cited_indices": [1]},
            {"claim_id": "c_irrel", "claim_text": "Retinal capillary perfusion alters diabetic grading accuracy [2].", "requires_citation": True, "cited_indices": [idx2]},
        ]
        self.mgr.save_manuscript(ms)

        rep = self.orch.validate_manuscript(ms, self.mgr, verify_claims=False, verify_references=False)
        codes = {i["code"] for i in rep["issues"]}
        self.assertIn("INVALID_OR_UNAUTHENTIC_REFERENCE", codes)
        self.assertIn("MISSING_CITATION_FOR_FACTUAL_CLAIM", codes)
        self.assertIn("UNSUPPORTED_OR_CONTRADICTED_CLAIM", codes)
        self.assertIn("REAL_REFERENCE_IRRELEVANT_TO_CLAIM", codes)

    # 8 & 9: Fabricated results & results inconsistent with actual Step 5 records
    def test_08_09_fabricated_results_and_inconsistent_results_detected(self):
        # 8. No actual records, yet Results reports 96.2% accuracy
        ms_no_res = _build_complete_consistent_manuscript(self.mgr, with_results=False)
        res_sec = next(s for s in ms_no_res["sections"] if "result" in s["section_id"])
        res_sec["content"] = "Our model achieved accuracy of 96.2% and F1 of 0.94 with p < 0.001."
        self.mgr.save_manuscript(ms_no_res)

        rep8 = self.orch.validate_manuscript(ms_no_res, self.mgr, verify_claims=False, verify_references=False)
        codes8 = {i["code"] for i in rep8["issues"]}
        self.assertIn("UNVERIFIED_EXPERIMENTAL_NUMBERS", codes8)

        # 9. Actual record has qwk=0.914, manuscript writes accuracy 99.1% (mismatch!)
        ms_with_res = _build_complete_consistent_manuscript(self.mgr, with_results=True)
        res_sec2 = next(s for s in ms_with_res["sections"] if "result" in s["section_id"])
        res_sec2["content"] = "Experimental testing achieved accuracy of 99.1% on Messidor-2."
        self.mgr.save_manuscript(ms_with_res)

        rep9 = self.orch.validate_manuscript(ms_with_res, self.mgr, verify_claims=False, verify_references=False)
        codes9 = {i["code"] for i in rep9["issues"]}
        self.assertIn("RESULTS_INCONSISTENT_WITH_RECORDS", codes9)

    # 10: Missing manuscript sections & captions
    def test_10_missing_sections_and_captions_detected(self):
        ms = self.mgr.create_manuscript({"title": "Incomplete Paper", "paper_type": "Original Research Paper"})
        ms["sections"] = [s for s in ms["sections"] if s["section_id"] != "conclusion"]
        intro = next(s for s in ms["sections"] if s["section_id"] == "introduction")
        intro["content"] = "As illustrated in Figure 2, our pipeline performs preprocessing."
        self.mgr.save_manuscript(ms)

        rep = self.orch.validate_manuscript(ms, self.mgr, verify_claims=False, verify_references=False)
        codes = {i["code"] for i in rep["issues"]}
        self.assertIn("MISSING_REQUIRED_SECTION", codes)
        self.assertIn("MISSING_FLOAT_CAPTIONS", codes)

    # 11 & 12: Qualitative & Review manuscripts mark Results as not_applicable cleanly
    def test_11_12_qualitative_and_review_manuscripts_do_not_force_results(self):
        for mtype, meth in [
            ("Review Paper", "Comparative synthesis of published retinal screening approaches."),
            ("Original Research Paper", "Qualitative semi-structured interviews and thematic analysis with clinicians."),
        ]:
            ms = self.mgr.create_manuscript({
                "title": f"{mtype} Study on Retinal Screening",
                "paper_type": mtype,
                "proposed_methodology": meth,
            })
            rep = self.orch.validate_manuscript(ms, self.mgr, verify_claims=False, verify_references=False)
            comp_checks = rep["pillars"]["manuscript_completeness"]["checks"]
            res_chk = next(c for c in comp_checks if c["section"] == "Results")
            self.assertEqual(res_chk["status"], "not_applicable")

    # 13 & 14: LLM failure & Retrieval failure stay unresolved conservatively
    def test_13_14_llm_and_retrieval_failures_stay_unresolved(self):
        ms = _build_complete_consistent_manuscript(self.mgr, with_results=True)
        intro = next(s for s in ms["sections"] if s["section_id"] == "introduction")
        intro["claims"] = [
            {"claim_id": "c_live", "claim_text": "Diabetic retinopathy screening requires domain adaptation [1].", "requires_citation": True, "cited_indices": [1]}
        ]
        # Remove pre-attached claim report so verify_claims invokes collector & claim_extractor
        cm = CitationManager.load_from_manuscript(ms)
        cm.verification_reports.pop("c_intro_1", None)
        cm.save_to_manuscript(ms)
        self.mgr.save_manuscript(ms)

        with patch.object(self.orch.evidence_collector, "verify_manuscript_claim", side_effect=RuntimeError("Qdrant + Qwen offline")):
            rep = self.orch.validate_manuscript(ms, self.mgr, verify_claims=True, verify_references=False)

        codes = {i["code"] for i in rep["issues"]}
        self.assertIn("UNRESOLVED_CLAIM_INSUFFICIENT_EVIDENCE", codes)
        self.assertIn("VERIFICATION_PIPELINE_DEGRADED", codes)
        self.assertNotEqual(rep["pillars"]["evidence_claim_verification"]["status"], "passed")

    # 15: Researcher issue review & applying suggested correction with version snapshot
    def test_15_researcher_issue_review_and_apply_suggestion(self):
        ms = _build_complete_consistent_manuscript(self.mgr, with_results=True)
        mid = ms["manuscript_id"]
        intro = next(s for s in ms["sections"] if s["section_id"] == "introduction")
        intro["content"] += " This don't scale well."
        self.mgr.save_manuscript(ms)
        self.mgr.approve_section(mid, "introduction", decision="approved")
        ms = self.mgr.get_manuscript(mid)

        rep = self.orch.validate_manuscript(ms, self.mgr, verify_claims=False, verify_references=False)
        tone_issue = next(i for i in rep["issues"] if i["code"] == "INFORMAL_ACADEMIC_TONE")
        iid = tone_issue["issue_id"]

        # Review issue without modifying manuscript text
        rev = ValidationOrchestrator.review_issue(ms, iid, "reviewed", note="Will fix tone")
        self.assertEqual(rev["review_status"], "reviewed")
        self.mgr.save_manuscript(ms)

        # Apply explicit researcher-approved correction
        applied = ValidationOrchestrator.apply_suggestion(
            manuscript_id=mid,
            issue_id=iid,
            corrected_content="Diabetic retinopathy grading across cameras remains challenging [1]. Our objective improves cross-camera Kappa on Messidor-2.",
            section_id="introduction",
            manager=self.mgr,
        )
        self.assertEqual(applied["issue"]["review_status"], "applied")
        self.assertNotIn("don't", applied["section"]["content"])
        self.assertGreaterEqual(len(applied["section"]["version_history"]), 2)


if __name__ == "__main__":
    unittest.main()
