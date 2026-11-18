"""Phase 1 Unit Tests: Research Gap Identification & Provenance Integrity."""

from __future__ import annotations

import json
import unittest
from unittest.mock import MagicMock, patch

from backend.manuscript.gap_analysis_service import GapAnalysisService, ManuscriptLiteratureContext


def _sample_manuscript() -> dict:
    return {
        "manuscript_id": "ms_test_gap_01",
        "title": "Topology-Aware Quantum Graph Networks for Diabetic Retinopathy Grading",
        "topic": "Diabetic Retinopathy Grading with Quantum Graph Neural Networks",
        "domain": "Medical Image Analysis",
        "keywords": ["diabetic retinopathy", "quantum neural networks", "fundus imaging"],
        "problem_statement": "Existing CNN models suffer from domain shift across portable fundus cameras.",
        "research_objectives": ["Evaluate cross-dataset generalization across Messidor and APTOS 2019."],
        "research_questions": ["Does hybrid topological pooling reduce cross-camera sensitivity?"],
        "proposed_methodology": "Hybrid quantum-classical GNN over retinal vessel graphs.",
        "dataset_info": "APTOS 2019 and IDRiD",
        "citations": [],
        "sections": [],
    }


class TestStep3Phase1GapAnalysis(unittest.TestCase):

    def test_genuine_potential_gap_supported_by_multiple_papers(self):
        """Scenario 1: Genuine potential research gap backed by multiple retrieved papers and limitations."""
        mock_retriever = MagicMock()
        mock_retriever.retrieve.return_value = {
            "evidence": [
                {
                    "rank": 1,
                    "chunk_id": "doc_a_chunk_1",
                    "document_id": "doc_a",
                    "paper": {"title": "Hybrid QNN for Fundus Images", "doi": "10.1000/qnn.2024", "year": 2024},
                    "authors": ["A. Smith"],
                    "section": "Limitations",
                    "text": "Our simulated quantum circuit was limited to 64x64 downscaled APTOS images and failed to generalize to Messidor cohorts.",
                },
                {
                    "rank": 2,
                    "chunk_id": "doc_b_chunk_3",
                    "document_id": "doc_b",
                    "paper": {"title": "Mobile CNN Retinopathy Screening", "doi": "10.1000/mob.2023", "year": 2023},
                    "authors": ["B. Jones"],
                    "section": "Discussion",
                    "text": "Cross-camera domain shift reduced AUC by 14% when tested without multi-center external validation.",
                },
            ]
        }

        ctx_builder = ManuscriptLiteratureContext(retriever_factory=lambda: mock_retriever)
        service = GapAnalysisService(literature_context=ctx_builder)

        llm_payload = {
            "summary": "Both [1] and [2] document sensitivity to image downscaling and cross-camera domain shifts.",
            "gaps": [
                {
                    "title": "Potential Cross-Camera Generalization Gap Under High-Resolution Constraints",
                    "category": "Generalization Gap",
                    "explanation": "Studies [1] and [2] note degraded performance across external retinal cameras and low-resolution inputs.",
                    "supporting_paper_indices": [1, 2],
                    "supporting_evidence_passages": ["Cross-camera domain shift reduced AUC by 14%"],
                    "relevant_paper_limitations": [
                        "Limited to 64x64 downscaled APTOS images [1]",
                        "Reduced AUC on external cohorts [2]",
                    ],
                    "confidence_level": "high",
                    "potential_research_opportunity": "Investigate resolution-preserving topological features evaluated on multi-center cohorts.",
                }
            ],
        }

        with patch.object(service, "_call_llm", return_value=llm_payload), \
             patch.object(ManuscriptLiteratureContext, "_fetch_neo4j_citations", return_value=[]):
            res = service.analyze_gaps(_sample_manuscript())

        self.assertEqual(res["status"], "success")
        self.assertEqual(res["evidence_coverage"], "adequate")
        self.assertEqual(len(res["gaps"]), 1)
        gap = res["gaps"][0]
        self.assertTrue(gap["gap_id"].startswith("gap_"))
        self.assertEqual(gap["category"], "Generalization Gap")
        self.assertEqual(gap["evidence_coverage"], "adequate")
        self.assertEqual(gap["confidence_level"], "high")
        self.assertTrue(gap["is_potential_only"])
        self.assertEqual(gap["status_label"], "Potential Research Gap")
        # Never auto-approved
        self.assertEqual(gap["decision"], "pending")
        self.assertEqual(len(gap["supporting_papers"]), 2)
        self.assertGreaterEqual(len(gap["supporting_evidence_passages"]), 2)

    def test_false_gap_caused_by_incomplete_retrieval(self):
        """Scenario 2: Incomplete retrieval (only 1 paper) + absence-only claim must be flagged as insufficient/unverified."""
        mock_retriever = MagicMock()
        mock_retriever.retrieve.return_value = {
            "evidence": [
                {
                    "rank": 1,
                    "chunk_id": "doc_only_chunk_1",
                    "document_id": "doc_only",
                    "paper": {"title": "Single Baseline Paper", "doi": "10.1000/single.2022", "year": 2022},
                    "authors": ["C. Lee"],
                    "section": "Introduction",
                    "text": "Deep CNNs achieve high accuracy on standard APTOS benchmarks.",
                }
            ]
        }

        ctx_builder = ManuscriptLiteratureContext(retriever_factory=lambda: mock_retriever)
        service = GapAnalysisService(literature_context=ctx_builder)

        llm_payload = {
            "summary": "Only one paper was available.",
            "gaps": [
                {
                    "title": "No prior studies exist on quantum graph networks",
                    "category": "Methodological Gap",
                    "explanation": "There are no prior studies investigating quantum graphs in this domain [1].",
                    "supporting_paper_indices": [1],
                    "supporting_evidence_passages": [],
                    "relevant_paper_limitations": [],
                    "confidence_level": "high",
                    "potential_research_opportunity": "Explore quantum graph architectures.",
                }
            ],
        }

        with patch.object(service, "_call_llm", return_value=llm_payload), \
             patch.object(ManuscriptLiteratureContext, "_fetch_neo4j_citations", return_value=[]):
            res = service.analyze_gaps(_sample_manuscript())

        self.assertEqual(res["status"], "partial_coverage")
        self.assertIsNotNone(res["incomplete_retrieval_warning"])
        self.assertEqual(len(res["gaps"]), 1)
        gap = res["gaps"][0]
        # Downgraded strictly because it's a false/absence gap under partial retrieval
        self.assertEqual(gap["evidence_coverage"], "insufficient")
        self.assertEqual(gap["confidence_level"], "low")
        self.assertEqual(gap["status_label"], "Unverified Potential Gap")
        self.assertEqual(gap["decision"], "pending")
        self.assertIn("false gap", (gap.get("warning") or "").lower())

    def test_missing_paper_metadata_flagged_without_fabrication(self):
        """Scenario 6: Missing DOI, authors, or publication year must be flagged clearly and NEVER fabricated."""
        mock_retriever = MagicMock()
        mock_retriever.retrieve.return_value = {
            "evidence": [
                {
                    "rank": 1,
                    "chunk_id": "doc_m1_chunk_1",
                    "document_id": "doc_m1",
                    "paper": {"title": "Preprint Without Metadata", "doi": None, "year": None},
                    "section": "Results",
                    "text": "Model shows instability on noisy images.",
                },
                {
                    "rank": 2,
                    "chunk_id": "doc_m2_chunk_1",
                    "document_id": "doc_m2",
                    "paper": {"title": "Workshop Paper", "doi": "", "year": 2024},
                    "section": "Limitations",
                    "text": "Lacks reproducibility code and hyperparameters.",
                },
            ]
        }

        ctx_builder = ManuscriptLiteratureContext(retriever_factory=lambda: mock_retriever)
        service = GapAnalysisService(literature_context=ctx_builder)

        with patch.object(service, "_call_llm", return_value={"summary": "Ok", "gaps": []}), \
             patch.object(ManuscriptLiteratureContext, "_fetch_neo4j_citations", return_value=[]):
            res = service.analyze_gaps(_sample_manuscript())

        self.assertGreaterEqual(len(res["metadata_warnings"]), 2)
        p1 = res["supporting_literature"][0]
        self.assertIsNone(p1["doi"])
        self.assertIsNone(p1["publication_year"])
        self.assertIn("doi_or_arxiv", p1["missing_metadata_fields"])
        self.assertIn("publication_year", p1["missing_metadata_fields"])
        self.assertIn("authors", p1["missing_metadata_fields"])

    def test_retrieval_failure_fails_closed_with_zero_gaps(self):
        """Scenario 7: Retrieval exception must return retrieval_failed, insufficient coverage, and zero gaps."""
        failing_retriever = MagicMock()
        failing_retriever.retrieve.side_effect = RuntimeError("Qdrant connection refused")

        ctx_builder = ManuscriptLiteratureContext(retriever_factory=lambda: failing_retriever)
        service = GapAnalysisService(literature_context=ctx_builder)

        res = service.analyze_gaps(_sample_manuscript())

        self.assertEqual(res["status"], "retrieval_failed")
        self.assertEqual(res["retrieval_status"], "failed")
        self.assertEqual(res["evidence_coverage"], "insufficient")
        self.assertEqual(res["gaps"], [])

    def test_llm_failure_fails_closed_with_zero_gaps(self):
        """Scenario 8: LLM failure must return llm_failed and never invent or auto-approve gaps."""
        mock_retriever = MagicMock()
        mock_retriever.retrieve.return_value = {
            "evidence": [
                {
                    "rank": 1,
                    "chunk_id": "doc_a_chunk_1",
                    "document_id": "doc_a",
                    "paper": {"title": "Paper A", "doi": "10.1000/a", "year": 2023},
                    "authors": ["A. Author"],
                    "section": "Limitations",
                    "text": "Sample size is limited.",
                },
                {
                    "rank": 2,
                    "chunk_id": "doc_b_chunk_1",
                    "document_id": "doc_b",
                    "paper": {"title": "Paper B", "doi": "10.1000/b", "year": 2024},
                    "authors": ["B. Author"],
                    "section": "Limitations",
                    "text": "High inference latency.",
                },
            ]
        }

        ctx_builder = ManuscriptLiteratureContext(retriever_factory=lambda: mock_retriever)
        service = GapAnalysisService(literature_context=ctx_builder)

        with patch.object(service, "_call_llm", side_effect=ConnectionError("Qwen 8100 offline")), \
             patch.object(ManuscriptLiteratureContext, "_fetch_neo4j_citations", return_value=[]):
            res = service.analyze_gaps(_sample_manuscript())

        self.assertEqual(res["status"], "llm_failed")
        self.assertEqual(res["llm_status"], "failed")
        self.assertEqual(res["gaps"], [])
        self.assertEqual(len(res["supporting_literature"]), 2)


if __name__ == "__main__":
    unittest.main()
