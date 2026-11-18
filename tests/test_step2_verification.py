"""Comprehensive Unit and Integration Test Suite for Step 2:
Research Evidence and Citation Verification in ResearchMind Manuscript Studio.

Tests cover all 8 phases and specifically validate the 7 core evaluation scenarios:
1. Real paper with supporting evidence.
2. Real paper that does not support the cited claim.
3. Claim that exaggerates the experimental result (empirical overclaim).
4. Invalid DOI.
5. Paper with incomplete metadata.
6. Claim with no available evidence.
7. LLM verification failure (fail-safe verification).

Manuscript Domain: Automated Fake News Detection Using Graph Neural Networks.
"""

from __future__ import annotations

import json
import unittest
from unittest.mock import MagicMock, patch

from backend.agents.verifier import VerifierAgent
from backend.manuscript.citation_manager import CitationManager
from backend.manuscript.claim_extractor import ClaimExtractor, VALID_CLAIM_TYPES
from backend.manuscript.evidence_collector import EvidenceCollector
from backend.manuscript.manuscript_validator import ManuscriptValidator
from backend.manuscript.reference_verifier import ReferenceVerifier


class TestStep2Verification(unittest.TestCase):
    """Test suite for research evidence, claim extraction, and citation verification."""

    def setUp(self):
        self.verifier = VerifierAgent()
        self.claim_extractor = ClaimExtractor()
        self.reference_verifier = ReferenceVerifier()
        self.evidence_collector = EvidenceCollector(verifier=self.verifier)
        self.validator = ManuscriptValidator()

        # Sample Fake News Detection Manuscript Data
        self.sample_profile = {
            "manuscript_id": "ms_fake_news_001",
            "title": "Graph Neural Networks for Multi-Modal Fake News Detection on Social Media",
            "topic": "Fake News Detection with Graph Neural Networks",
            "domain": "Natural Language Processing / Artificial Intelligence",
            "target_publisher": "IEEE",
            "target_journal": "IEEE Transactions on Knowledge and Data Engineering",
            "experimental_status": "completed",
            "experimental_results": "Achieved 91.4% accuracy on FakeNewsNet benchmark.",
        }

    # -------------------------------------------------------------------------
    # Phase 1: Verifier Agent Fail-Safe Tests
    # -------------------------------------------------------------------------

    def test_phase1_verifier_fail_safe_on_llm_failure(self):
        """Fix fail-open behavior: verify() must NEVER return verified=True when LLM call fails."""
        with patch("requests.post", side_effect=Exception("Connection refused")):
            res = self.verifier.verify(
                query="What is the accuracy of GNN on FakeNewsNet?",
                answer="The model achieved 91.4% accuracy.",
                evidence=[{"text": "Reported accuracy is 91.4% on FakeNewsNet."}],
            )
            # Must return verified=False, support_score=0.0, status='unresolved'
            self.assertFalse(res["verified"])
            self.assertEqual(res["support_score"], 0.0)
            self.assertEqual(res["status"], "unresolved")
            self.assertIn("failed", res["message"].lower())

    def test_phase1_verifier_fail_safe_on_invalid_json(self):
        """When LLM returns malformed JSON, verify() must return verified=False."""
        mock_resp = MagicMock()
        mock_resp.ok = True
        mock_resp.json.return_value = {"choices": [{"message": {"content": "Not JSON at all"}}]}

        with patch("requests.post", return_value=mock_resp):
            res = self.verifier.verify(
                query="Query",
                answer="Answer",
                evidence=[{"text": "Evidence text"}],
            )
            self.assertFalse(res["verified"])
            self.assertEqual(res["support_score"], 0.0)
            self.assertEqual(res["status"], "unresolved")

    # -------------------------------------------------------------------------
    # Phase 2: Claim Extraction Tests
    # -------------------------------------------------------------------------

    def test_phase2_claim_extraction_and_classification(self):
        """Extract claims from section text and classify them into 6 scientific categories."""
        section_content = """
        # 1. Introduction
        Fake news on social media poses severe threats to democratic institutions and public health [1].
        Transfer learning refers to leveraging pre-trained representations for downstream classification tasks.
        In this work, we propose a novel propagation-aware Graph Attention Network (P-GAT) for early rumor identification.
        Existing transformer baselines achieved 84.5% F1-score on the benchmark dataset [2].
        The network was implemented using PyTorch Geometric with 4 attention heads and trained with Adam optimizer.
        We believe that graph topological representations offer the most promising path forward for online moderation.
        """
        sec = {"section_id": "intro", "section_title": "Introduction", "content": section_content}
        claims = self.claim_extractor.extract_claims_from_section(sec, manuscript_id="ms_fake_news_001", use_llm=False)

        self.assertGreaterEqual(len(claims), 4)

        types_found = {c["claim_type"] for c in claims}
        for c in claims:
            # Check mandatory fields
            self.assertIn("claim_id", c)
            self.assertEqual(c["manuscript_id"], "ms_fake_news_001")
            self.assertEqual(c["section_id"], "intro")
            self.assertIn("claim_text", c)
            self.assertIn("requires_citation", c)
            self.assertIn("claim_type", c)
            self.assertIn(c["claim_type"], VALID_CLAIM_TYPES)
            self.assertEqual(c["verification_status"], "pending")

        # Verify specific classifications
        emp_claims = [c for c in claims if c["claim_type"] == "empirical_claim"]
        self.assertTrue(len(emp_claims) >= 1)
        self.assertTrue(emp_claims[0]["requires_citation"])
        self.assertIn("84.5%", emp_claims[0]["claim_text"])

        contrib_claims = [c for c in claims if c["claim_type"] == "proposed_contribution"]
        self.assertTrue(len(contrib_claims) >= 1)
        self.assertFalse(contrib_claims[0]["requires_citation"])

    # -------------------------------------------------------------------------
    # Scenario 1: Real Paper with Supporting Evidence
    # -------------------------------------------------------------------------

    def test_scenario_1_real_paper_supporting_evidence(self):
        """Scenario 1: Real paper with supporting evidence -> SUPPORTED."""
        evidence = [
            {
                "chunk_id": "chk_fakenewsnet_01",
                "document_id": "doc_fakenewsnet",
                "title": "FakeNewsNet: A Data Repository with Diverse Features for Fake News Research",
                "doi": "10.1145/3383583.3383597",
                "publication_year": 2020,
                "section": "Evaluation",
                "text": "The GNN baseline achieved an accuracy of 89.2% and an F1-score of 0.88 on the PolitiFact dataset.",
            }
        ]
        claim_text = "The GNN baseline achieved an accuracy of 89.2% on the PolitiFact dataset [1]."

        # Mock LLM verification success
        mock_resp = MagicMock()
        mock_resp.ok = True
        mock_resp.json.return_value = {
            "choices": [
                {
                    "message": {
                        "content": json.dumps({
                            "verdict": "SUPPORTED",
                            "confidence": 0.95,
                            "summary": "Claim is directly corroborated by reported metrics in FakeNewsNet.",
                            "rationale": "Text directly states that the GNN baseline achieved an accuracy of 89.2% on PolitiFact.",
                            "primary_source": {
                                "title": "FakeNewsNet",
                                "doi": "10.1145/3383583.3383597",
                                "excerpt": "The GNN baseline achieved an accuracy of 89.2% and an F1-score of 0.88 on the PolitiFact dataset.",
                            },
                        })
                    }
                }
            ]
        }

        with patch("requests.post", return_value=mock_resp):
            res = self.verifier.verify_claim(claim_text, evidence)
            self.assertEqual(res["verdict"], "SUPPORTED")
            self.assertGreaterEqual(res["confidence"], 0.90)
            self.assertIn("corroborated", res["summary"].lower())

    # -------------------------------------------------------------------------
    # Scenario 2: Real Paper that Does NOT Support Cited Claim
    # -------------------------------------------------------------------------

    def test_scenario_2_real_paper_not_supporting_claim(self):
        """Scenario 2: Real paper metadata matches, but content contradicts or does not support claim."""
        evidence = [
            {
                "chunk_id": "chk_photo_forensics_01",
                "document_id": "doc_photo_forensics",
                "title": "Digital Image Forensics for Splicing Detection",
                "doi": "10.1109/TIFS.2019.2900000",
                "publication_year": 2019,
                "section": "Scope",
                "text": "This paper focuses strictly on JPEG image artifact analysis and image splicing forensics. We do not evaluate social network propagation graphs or text rumors.",
            }
        ]
        claim_text = "Smith et al. proved that GNN propagation graphs achieve 99% accuracy on news text [1]."

        mock_resp = MagicMock()
        mock_resp.ok = True
        mock_resp.json.return_value = {
            "choices": [
                {
                    "message": {
                        "content": json.dumps({
                            "verdict": "CONTRADICTED",
                            "confidence": 0.92,
                            "summary": "Claim is contradicted by the cited literature.",
                            "rationale": "The cited study investigates image splicing forensics and explicitly notes it does not evaluate social network graph propagation or text rumors.",
                            "primary_source": {
                                "title": "Digital Image Forensics for Splicing Detection",
                                "doi": "10.1109/TIFS.2019.2900000",
                                "excerpt": "This paper focuses strictly on JPEG image artifact analysis... We do not evaluate social network propagation graphs.",
                            },
                        })
                    }
                }
            ]
        }

        with patch("requests.post", return_value=mock_resp):
            res = self.verifier.verify_claim(claim_text, evidence)
            self.assertEqual(res["verdict"], "CONTRADICTED")

            # Check manuscript validator flags the contradiction as critical issue
            cit_mgr = CitationManager([{"index": 1, "title": "Digital Image Forensics", "doi": "10.1109/TIFS.2019.2900000"}])
            cit_mgr.attach_claim_verification("c_contradicted", {
                "claim_id": "c_contradicted",
                "verdict": "CONTRADICTED",
                "explanation": res["rationale"],
                "chunk_ids": ["chk_photo_forensics_01"],
            })
            claims = [{"claim_id": "c_contradicted", "claim_text": claim_text, "requires_citation": True}]
            sup_res = self.validator.check_claim_support(claims, cit_mgr)
            self.assertFalse(sup_res["passed"])
            self.assertEqual(len(sup_res["contradicted"]), 1)
            self.assertEqual(sup_res["issues"][0]["code"], "CLAIM_CONTRADICTED_BY_EVIDENCE")

    # -------------------------------------------------------------------------
    # Scenario 3: Claim Exaggerating Experimental Result (Overclaim)
    # -------------------------------------------------------------------------

    def test_scenario_3_claim_exaggerates_experimental_result(self):
        """Scenario 3: Claim that exaggerates the experimental result -> PARTIALLY_SUPPORTED."""
        evidence = [
            {
                "chunk_id": "chk_bert_fakenews_01",
                "document_id": "doc_bert_fn",
                "title": "Linguistic Patterns in False News Articles",
                "doi": "10.1145/1234567.89",
                "publication_year": 2021,
                "section": "Results",
                "text": "The fine-tuned BERT model reduced false rumor dissemination by 14.5% compared to bag-of-words baselines, but false positive rates remained significant on sarcastic news.",
            }
        ]
        # Exaggerated overclaim
        claim_text = "The BERT model completely eliminates error and achieves flawless 100% accuracy on fake news detection [1]."

        mock_resp = MagicMock()
        mock_resp.ok = True
        mock_resp.json.return_value = {
            "choices": [
                {
                    "message": {
                        "content": json.dumps({
                            "verdict": "PARTIALLY_SUPPORTED",
                            "confidence": 0.88,
                            "summary": "Claim represents an empirical overclaim.",
                            "rationale": "While the model reduced errors by 14.5%, the text explicitly acknowledges significant false positives, contradicting the assertion of 100% accuracy.",
                        })
                    }
                }
            ]
        }

        with patch("requests.post", return_value=mock_resp):
            res = self.verifier.verify_claim(claim_text, evidence)
            self.assertEqual(res["verdict"], "PARTIALLY_SUPPORTED")

    # -------------------------------------------------------------------------
    # Scenario 4: Invalid DOI
    # -------------------------------------------------------------------------

    def test_scenario_4_invalid_doi(self):
        """Scenario 4: Invalid DOI -> authentic=False, doi_status='invalid'."""
        bad_source = {
            "index": 1,
            "title": "Quantum Deep Rumor Verification",
            "authors": ["Fake Author"],
            "publication_year": 2024,
            "doi": "10.99999/fake.doi.12345",
        }
        res = self.reference_verifier.verify_reference(bad_source)

        self.assertFalse(res["authentic"])
        self.assertEqual(res["doi_status"], "invalid")
        self.assertEqual(res["match_type"], "invalid_doi")
        self.assertTrue(any("invalid" in d.lower() or "fake" in d.lower() for d in res["discrepancies"]))

        # Check validator flags this reference
        cit_mgr = CitationManager([bad_source])
        cit_mgr.attach_reference_verification(1, res)
        auth_check = self.validator.check_reference_authenticity([1], cit_mgr)
        self.assertFalse(auth_check["passed"])
        self.assertIn(1, auth_check["unauthentic_indices"])
        self.assertEqual(auth_check["issues"][0]["code"], "UNAUTHENTIC_REFERENCE")

    # -------------------------------------------------------------------------
    # Scenario 5: Paper with Incomplete Metadata
    # -------------------------------------------------------------------------

    def test_scenario_5_paper_incomplete_metadata(self):
        """Scenario 5: Paper with incomplete metadata -> flags missing fields."""
        incomplete_source = {
            "index": 1,
            "title": "Reference [1]",  # Generic title
            "authors": [],             # Missing authors
            "publication_year": None,  # Missing year
            "doi": "",                 # Missing DOI
            "journal": "",             # Missing journal
        }
        res = self.reference_verifier.verify_reference(incomplete_source)

        self.assertFalse(res["metadata_complete"])
        self.assertTrue(len(res["warnings"]) > 0)
        warning_str = " ".join(res["warnings"]).lower()
        self.assertIn("incomplete", warning_str)
        self.assertIn("authors", warning_str)
        self.assertIn("publication_year", warning_str)

    # -------------------------------------------------------------------------
    # Scenario 6: Claim with No Available Evidence
    # -------------------------------------------------------------------------

    def test_scenario_6_claim_with_no_available_evidence(self):
        """Scenario 6: Claim with no evidence retrieved -> UNRESOLVED, confidence 0.0."""
        empty_evidence = []
        claim_text = "Exotic gravitational wave algorithms detect 99% of botnet fake news [9]."

        res = self.verifier.verify_claim(claim_text, empty_evidence)
        self.assertEqual(res["verdict"], "UNRESOLVED")
        self.assertEqual(res["confidence"], 0.0)
        self.assertIn("no relevant literature evidence was found", res["summary"].lower())

        # Evidence collector verification record format
        claim_obj = {
            "claim_id": "c_no_ev",
            "manuscript_id": "ms_01",
            "section_id": "sec_01",
            "claim_text": claim_text,
            "requires_citation": True,
            "cited_indices": [9],
        }
        with patch.object(self.evidence_collector, "collect_evidence_for_claim", return_value=[]):
            rec = self.evidence_collector.verify_manuscript_claim(claim_obj)
            self.assertEqual(rec["verdict"], "UNRESOLVED")
            self.assertEqual(rec["confidence"], 0.0)
            self.assertEqual(rec["chunk_ids"], [])
            self.assertEqual(rec["source_paper_ids"], [])
            self.assertIn("timestamp", rec)

    # -------------------------------------------------------------------------
    # Scenario 7: LLM Verification Failure
    # -------------------------------------------------------------------------

    def test_scenario_7_llm_verification_failure(self):
        """Scenario 7: LLM verification failure -> strictly UNRESOLVED, confidence 0.0."""
        evidence = [{"text": "Some text about news verification.", "title": "Paper A", "doi": "10.1234/a"}]
        claim_text = "GNN achieves high performance on fake news graphs."

        with patch("requests.post", side_effect=Exception("HTTP 500 Model Out of Memory")):
            res = self.verifier.verify_claim(claim_text, evidence, allow_heuristic_fallback=False)
            self.assertEqual(res["verdict"], "UNRESOLVED")
            self.assertEqual(res["confidence"], 0.0)
            self.assertIn("failed", res["summary"].lower())

    # -------------------------------------------------------------------------
    # Integration Tests: CitationManager Traceability and Researcher Approval
    # -------------------------------------------------------------------------

    def test_citation_manager_full_trace_and_approval(self):
        """Test CitationManager links claims, evidence, authenticity, and approval."""
        cit_mgr = CitationManager()
        idx1 = cit_mgr.register_source({
            "title": "FakeNewsNet Benchmark",
            "authors": ["K. Shu", "H. Liu"],
            "publication_year": 2020,
            "doi": "10.1145/3383583.3383597",
        })
        self.assertEqual(idx1, 1)

        # Attach authenticity
        cit_mgr.attach_reference_verification(1, {
            "authentic": True,
            "match_type": "doi_exact",
            "doi_status": "verified",
        })

        # Attach claim verification
        cit_mgr.attach_claim_verification("claim_001", {
            "claim_id": "claim_001",
            "claim_text": "GNN achieves 89.2% accuracy on FakeNewsNet [1].",
            "verdict": "SUPPORTED",
            "confidence": 0.95,
            "cited_indices": [1],
            "chunk_ids": ["chk_1"],
        })

        # Verify not yet approved
        self.assertFalse(cit_mgr.is_citation_approved(1))

        # Approve citation explicitly
        approval = cit_mgr.approve_citation(1, approved_by="Dr. Researcher", note="Verified against original ACM paper.")
        self.assertTrue(approval["approved"])
        self.assertTrue(cit_mgr.is_citation_approved(1))

        # Retrieve audit trace
        audit = cit_mgr.get_citation_audit(1)
        self.assertIsNotNone(audit)
        self.assertEqual(audit["source"]["doi"], "10.1145/3383583.3383597")
        self.assertTrue(audit["authenticity"]["authentic"])
        self.assertTrue(audit["approved"])
        self.assertIn("claim_001", audit["linked_claims"])

        # Persistence roundtrip
        ms_dict = {}
        cit_mgr.save_to_manuscript(ms_dict)
        restored_cit_mgr = CitationManager.load_from_manuscript(ms_dict)
        self.assertTrue(restored_cit_mgr.is_citation_approved(1))
        self.assertIsNotNone(restored_cit_mgr.get_claim_verification("claim_001"))

    # -------------------------------------------------------------------------
    # Integration Tests: ManuscriptValidator Modular Integrity Checks
    # -------------------------------------------------------------------------

    def test_manuscript_validator_modular_checks(self):
        """Test ManuscriptValidator runs modular checks and refuses to verify on ungrounded citations."""
        cit_mgr = CitationManager()
        cit_mgr.register_source({"title": "Genuine Paper", "doi": "10.1000/182"})

        # Citation index consistency check
        res_idx = self.validator.check_citation_index_consistency("This uses [1] and [99].", cit_mgr)
        self.assertFalse(res_idx["passed"])
        self.assertIn(99, res_idx["unregistered_indices"])

        # Reference authenticity check
        cit_mgr.attach_reference_verification(1, {"authentic": True})
        res_auth = self.validator.check_reference_authenticity([1], cit_mgr)
        self.assertTrue(res_auth["passed"])

        # Evidence availability check
        claims = [
            {"claim_id": "c1", "claim_text": "Model achieves 90% accuracy.", "requires_citation": True},
            {"claim_id": "c2", "claim_text": "We define attention.", "requires_citation": False},
        ]
        # c1 has no report attached yet
        res_ev = self.validator.check_evidence_availability(claims, cit_mgr)
        self.assertFalse(res_ev["passed"])
        self.assertEqual(len(res_ev["claims_lacking_evidence"]), 1)

        # Attach report with evidence
        cit_mgr.attach_claim_verification("c1", {"verdict": "SUPPORTED", "chunk_ids": ["chk_1"]})
        res_ev2 = self.validator.check_evidence_availability(claims, cit_mgr)
        self.assertTrue(res_ev2["passed"])


if __name__ == "__main__":
    unittest.main()
