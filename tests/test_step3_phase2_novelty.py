"""Phase 2 Unit Tests: Novelty Analysis & Overlap Detection."""

from __future__ import annotations

import unittest
from unittest.mock import MagicMock, patch

from backend.manuscript.gap_analysis_service import ManuscriptLiteratureContext
from backend.manuscript.novelty_analyzer import NoveltyAnalyzer, NOT_A_PLAGIARISM_DISCLAIMER


def _sample_manuscript() -> dict:
    return {
        "manuscript_id": "ms_test_novelty_01",
        "title": "Hybrid Quantum Convolutional Neural Network for Retinal Lesion Triage",
        "topic": "Diabetic Retinopathy Grading",
        "domain": "Medical AI",
        "keywords": ["diabetic retinopathy", "quantum convolutional neural network", "APTOS"],
        "problem_statement": "Automated retinal lesion grading under noisy inputs.",
        "research_objectives": ["Evaluate hybrid quantum convolutional layers on APTOS 2019."],
        "research_questions": ["Does variational quantum circuit pooling improve AUC on APTOS 2019?"],
        "proposed_methodology": "Variational Quantum Circuit combined with ResNet-18 backbone on APTOS 2019",
        "dataset_info": "APTOS 2019",
        "experimental_status": "planned",
        "experimental_results": "",
        "expected_contributions": [
            "Hybrid variational quantum circuit ResNet-18 classifier for APTOS 2019 diabetic retinopathy grading"
        ],
        "citations": [],
        "sections": [],
    }


class TestStep3Phase2NoveltyAnalysis(unittest.TestCase):

    def test_methodology_already_explored_escalates_overlap(self):
        """Scenario 3: Proposed methodology already explored in retrieved paper -> flags Significant Overlap Detected."""
        mock_retriever = MagicMock()
        mock_retriever.retrieve.return_value = {
            "evidence": [
                {
                    "rank": 1,
                    "chunk_id": "doc_1_chunk_1",
                    "document_id": "doc_1",
                    "paper": {"title": "Hybrid Variational Quantum Circuit ResNet-18 on APTOS 2019", "doi": "10.1000/qcnn", "year": 2024},
                    "authors": ["X. Zhang"],
                    "section": "Methodology",
                    "text": "We combine a ResNet-18 backbone with a variational quantum circuit for APTOS 2019 diabetic retinopathy grading.",
                },
                {
                    "rank": 2,
                    "chunk_id": "doc_2_chunk_1",
                    "document_id": "doc_2",
                    "paper": {"title": "Baseline CNNs for Fundus Screening", "doi": "10.1000/cnn", "year": 2022},
                    "authors": ["Y. Kim"],
                    "section": "Results",
                    "text": "Standard convolutional baselines reach 0.89 AUC on Messidor.",
                },
            ]
        }

        ctx_builder = ManuscriptLiteratureContext(retriever_factory=lambda: mock_retriever)
        analyzer = NoveltyAnalyzer(literature_context=ctx_builder)

        # Even if LLM optimistically attempts "Potentially Distinct", deterministic overlap escalates it
        optimistic_llm = {
            "novelty_label": "Potentially Distinct",
            "summary": "The manuscript uses ResNet-18 with variational quantum circuits.",
            "similarities": [{"aspect": "method", "description": "Paper [1] also uses ResNet-18 + variational quantum circuit on APTOS 2019.", "paper_indices": [1]}],
            "differences": [],
            "potentially_novel_aspects": [],
            "overlapping_contributions": [{"proposed_element": "Hybrid VQC ResNet-18", "overlapping_paper_index": 1, "explanation": "Direct overlap with [1]."}],
            "unestablished_novelty_areas": [],
            "additional_literature_to_review": [],
            "dimensions_comparison": {"methods": "Overlaps directly with [1]."},
        }

        with patch.object(analyzer, "_call_llm", return_value=optimistic_llm), \
             patch.object(ManuscriptLiteratureContext, "_fetch_neo4j_citations", return_value=[]):
            res = analyzer.analyze_novelty(_sample_manuscript())

        self.assertIn(res["novelty_label"], ("Significant Overlap Detected", "Similar Existing Work Found"))
        self.assertGreaterEqual(len(res["overlap_signals"]), 1)
        self.assertEqual(res["disclaimer"], NOT_A_PLAGIARISM_DISCLAIMER)
        # Experimental status is 'planned', so unestablished novelty area must be flagged
        self.assertTrue(any("planned" in str(u).lower() for u in res["unestablished_novelty_areas"]))

    def test_similarity_between_proposed_contribution_and_existing_research(self):
        """Scenario 4: Contribution overlaps with existing literature -> returns Similar Existing Work Found."""
        mock_retriever = MagicMock()
        mock_retriever.retrieve.return_value = {
            "evidence": [
                {
                    "rank": 1,
                    "chunk_id": "doc_1_chunk_2",
                    "document_id": "doc_1",
                    "paper": {"title": "Quantum Transfer Learning in Medical Imaging", "doi": "10.1000/qtl", "year": 2023},
                    "authors": ["M. Patel"],
                    "section": "Introduction",
                    "text": "Our contribution applies dressed quantum circuits on ResNet features for diabetic retinopathy classification on APTOS 2019.",
                },
                {
                    "rank": 2,
                    "chunk_id": "doc_2_chunk_1",
                    "document_id": "doc_2",
                    "paper": {"title": "Benchmark Evaluation Metrics for DR", "doi": "10.1000/bench", "year": 2023},
                    "authors": ["R. Roy"],
                    "section": "Methods",
                    "text": "Evaluates QWK and sensitivity across multi-center retinal datasets.",
                },
            ]
        }

        ctx_builder = ManuscriptLiteratureContext(retriever_factory=lambda: mock_retriever)
        analyzer = NoveltyAnalyzer(literature_context=ctx_builder)

        llm_res = {
            "novelty_label": "Similar Existing Work Found",
            "summary": "Core contribution aligns closely with [1].",
            "similarities": [{"aspect": "contribution", "description": "Both combine quantum circuits with ResNet on APTOS 2019 [1].", "paper_indices": [1]}],
            "differences": [{"aspect": "metric", "description": "Proposes additional robustness checks compared to [2].", "paper_indices": [2]}],
            "potentially_novel_aspects": ["Domain robustness evaluation protocol"],
            "overlapping_contributions": [{"proposed_element": "Hybrid ResNet quantum classifier", "overlapping_paper_index": 1, "explanation": "Already reported in [1]."}],
            "unestablished_novelty_areas": ["No empirical results yet"],
            "additional_literature_to_review": [{"title": "Quantum Transfer Learning in Medical Imaging", "reason": "Direct conceptual baseline"}],
            "dimensions_comparison": {"contributions": "Significant thematic similarity with [1]."},
        }

        with patch.object(analyzer, "_call_llm", return_value=llm_res), \
             patch.object(ManuscriptLiteratureContext, "_fetch_neo4j_citations", return_value=[]):
            res = analyzer.analyze_novelty(_sample_manuscript())

        self.assertEqual(res["novelty_label"], "Similar Existing Work Found")
        self.assertEqual(len(res["overlapping_contributions"]), 1)
        self.assertEqual(len(res["similarities"]), 1)

    def test_insufficient_evidence_for_novelty_assessment(self):
        """Scenario 5: Too few retrieved papers or empty corpus -> strictly Insufficient Evidence to Assess."""
        mock_retriever = MagicMock()
        mock_retriever.retrieve.return_value = {"evidence": []}

        ctx_builder = ManuscriptLiteratureContext(retriever_factory=lambda: mock_retriever)
        analyzer = NoveltyAnalyzer(literature_context=ctx_builder)

        with patch.object(ManuscriptLiteratureContext, "_fetch_neo4j_citations", return_value=[]):
            res = analyzer.analyze_novelty(_sample_manuscript())

        self.assertEqual(res["status"], "insufficient_evidence")
        self.assertEqual(res["novelty_label"], "Insufficient Evidence to Assess")
        self.assertEqual(res["potentially_novel_aspects"], [])

    def test_retrieval_and_llm_failure_return_insufficient_evidence(self):
        """Scenarios 7 & 8: Retrieval crash or LLM crash must NEVER return Potentially Distinct."""
        # Retrieval failure
        failing_ret = MagicMock()
        failing_ret.retrieve.side_effect = TimeoutError("BGE reranker timeout")
        analyzer = NoveltyAnalyzer(literature_context=ManuscriptLiteratureContext(retriever_factory=lambda: failing_ret))
        res_ret = analyzer.analyze_novelty(_sample_manuscript())
        self.assertEqual(res_ret["status"], "retrieval_failed")
        self.assertEqual(res_ret["novelty_label"], "Insufficient Evidence to Assess")

        # LLM failure
        ok_ret = MagicMock()
        ok_ret.retrieve.return_value = {
            "evidence": [
                {"rank": 1, "chunk_id": "c1", "document_id": "d1", "paper": {"title": "P1", "doi": "10.1/1", "year": 2023}, "text": "Quantum circuit paper."},
                {"rank": 2, "chunk_id": "c2", "document_id": "d2", "paper": {"title": "P2", "doi": "10.1/2", "year": 2024}, "text": "Another study."},
            ]
        }
        analyzer2 = NoveltyAnalyzer(literature_context=ManuscriptLiteratureContext(retriever_factory=lambda: ok_ret))
        with patch.object(analyzer2, "_call_llm", side_effect=RuntimeError("503 Model unavailable")), \
             patch.object(ManuscriptLiteratureContext, "_fetch_neo4j_citations", return_value=[]):
            res_llm = analyzer2.analyze_novelty(_sample_manuscript())

        self.assertEqual(res_llm["status"], "llm_failed")
        self.assertEqual(res_llm["novelty_label"], "Insufficient Evidence to Assess")


if __name__ == "__main__":
    unittest.main()
