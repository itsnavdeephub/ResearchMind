"""Tests for multi-paper Find Papers comparison (abstract-first, selective download, zero unrelated infiltration)."""

from __future__ import annotations

import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.agents.comparison import ComparisonAgent
from backend.main import app


class TestFindPapersComparison(unittest.TestCase):

    def test_compare_external_papers_uses_abstract_without_unnecessary_download(self):
        """Selecting multiple papers from Find Papers compares ONLY those papers using abstracts (no PDF download)."""
        agent = ComparisonAgent()
        selected_external = [
            {
                "title": "Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks",
                "abstract": "We propose RAG models where parametric memory is a pre-trained seq2seq model and non-parametric memory is a dense vector index of Wikipedia. Evaluated on Natural Questions and TriviaQA, RAG achieves 44.5% exact match accuracy. A limitation is retrieval index staleness.",
                "authors": ["P. Lewis"],
                "publication_year": 2020,
                "doi": "10.1000/rag2020",
            },
            {
                "title": "Dense Passage Retrieval for Open-Domain Question Answering",
                "abstract": "We introduce Dense Passage Retrieval (DPR) using a dual-encoder BERT framework. Tested on SQuAD and Natural Questions, DPR outperforms BM25 by 9% top-20 passage accuracy. However, dual-encoder training requires hard negative mining.",
                "authors": ["V. Karpukhin"],
                "publication_year": 2020,
                "doi": "10.1000/dpr2020",
            },
        ]

        with patch.object(ComparisonAgent, "_ingest_external_only_if_needed", side_effect=lambda p: dict(p)) as mock_ing, \
             patch("backend.agents.comparison.requests.post", side_effect=ConnectionError("Qwen offline")):
            res = agent.compare_structured(
                query="Compare selected papers: RAG vs DPR",
                document_ids=None,
                external_papers=selected_external,
            )

        self.assertEqual(res["status"], "success")
        titles = [p["title"] for p in res["papers"]]
        self.assertEqual(len(titles), 2)
        self.assertIn("Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks", titles)
        self.assertIn("Dense Passage Retrieval for Open-Domain Question Answering", titles)
        # No diabetic retinopathy fallback strings leaked into NLP papers
        self.assertNotIn("Clinical retinal fundus image benchmark", res["markdown_table"])
        # _ingest_external_only_if_needed called with papers having >80 char abstracts (returns immediately without download)
        self.assertEqual(mock_ing.call_count, 2)

    def test_selective_download_skipped_gracefully_when_abstract_present(self):
        """_ingest_external_only_if_needed must NOT trigger AutomaticIngestion when abstract >= 80 chars."""
        paper_with_abstract = {
            "title": "Sparse Attention Transformers",
            "abstract": "We introduce block-sparse attention layers for long-context sequences achieving 3x speedup on PG-19 benchmarks while maintaining perplexity.",
            "doi": "10.1000/sparse",
        }
        with patch("backend.external.auto_ingest.AutomaticIngestion") as mock_auto:
            out = ComparisonAgent._ingest_external_only_if_needed(paper_with_abstract)
        mock_auto.assert_not_called()
        self.assertEqual(out["title"], "Sparse Attention Transformers")

    def test_selective_download_triggered_only_when_abstract_missing(self):
        """_ingest_external_only_if_needed calls AutomaticIngestion ONLY if abstract is missing/sparse and DOI/arXiv present."""
        paper_no_abs = {
            "title": "Paper Without Abstract",
            "abstract": "",
            "doi": "10.1000/noabs",
        }
        with patch("backend.external.auto_ingest.AutomaticIngestion") as mock_auto:
            mock_auto.return_value.process_paper.return_value = {"status": "failed"}
            ComparisonAgent._ingest_external_only_if_needed(paper_no_abs)
        mock_auto.return_value.process_paper.assert_called_once()

    def test_api_compare_accepts_external_papers(self):
        """POST /api/compare passes external_papers cleanly and returns matrix for those exact papers."""
        client = TestClient(app)
        payload = {
            "query": "Compare selected papers on sparse attention",
            "document_ids": None,
            "external_papers": [
                {
                    "title": "Longformer: The Long-Document Transformer",
                    "abstract": "We introduce Longformer with an attention mechanism that scales linearly with sequence length. Evaluated on WikiHop and TriviaQA, Longformer outperforms RoBERTa.",
                    "publication_year": 2020,
                    "arxiv_id": "2004.05150",
                },
                {
                    "title": "Big Bird: Transformers for Longer Sequences",
                    "abstract": "We propose BigBird, a sparse attention mechanism that reduces quadratic complexity to linear O(n). Evaluated on Natural Questions and TriviaQA benchmarks.",
                    "publication_year": 2020,
                    "arxiv_id": "2007.14062",
                },
            ],
        }
        with patch("backend.agents.comparison.requests.post", side_effect=ConnectionError("Qwen offline")):
            resp = client.post("/api/compare", json=payload)

        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(len(data["papers"]), 2)
        titles = {p["title"] for p in data["papers"]}
        self.assertEqual(
            titles,
            {
                "Longformer: The Long-Document Transformer",
                "Big Bird: Transformers for Longer Sequences",
            },
        )

    def test_topic_query_discovers_papers_when_local_corpus_has_no_match(self):
        """When no checkboxes are selected and local library has no topic match, live discovery provides relevant papers."""
        agent = ComparisonAgent()
        fake_discovered = [
            {
                "title": "FlashAttention: Fast and Memory-Efficient Exact Attention",
                "abstract": "We propose FlashAttention, an IO-aware exact attention algorithm using tiling to reduce HBM reads/writes. Evaluated on BERT and GPT-2, achieving 3x training speedup.",
                "publication_year": 2022,
                "arxiv_id": "2205.14135",
            },
            {
                "title": "FlashAttention-2: Faster Attention with Better Parallelism",
                "abstract": "We propose FlashAttention-2 improving work partitioning across thread blocks and warps, reaching 2x speedup over FlashAttention on A100 GPUs.",
                "publication_year": 2023,
                "arxiv_id": "2307.08691",
            },
        ]
        with patch.object(ComparisonAgent, "load_extractions", return_value=[]), \
             patch.object(ComparisonAgent, "load_processed_papers", return_value=[]), \
             patch("backend.external.discovery.PaperDiscovery") as mock_disc, \
             patch("backend.agents.comparison.requests.post", side_effect=ConnectionError("Qwen offline")):
            mock_disc.return_value.search.return_value = fake_discovered
            res = agent.compare_structured(
                query="Compare FlashAttention variants on GPU training speed",
                document_ids=None,
                external_papers=None,
            )

        self.assertEqual(len(res["papers"]), 2)
        titles = {p["title"] for p in res["papers"]}
        self.assertIn("FlashAttention: Fast and Memory-Efficient Exact Attention", titles)
        self.assertIn("FlashAttention-2: Faster Attention with Better Parallelism", titles)

    def test_single_word_overlap_does_not_leak_unrelated_papers(self):
        """Query 'Compare \"Design of Artificial Intelligence Enabled Game Engine\" with related papers from search results' must exclude unrelated library papers."""
        agent = ComparisonAgent()
        q = 'Compare "Design of Artificial Intelligence Enabled Game Engine" with related papers from search results'
        kws = agent.extract_topic_keywords(q)
        self.assertNotIn("related", kws)
        self.assertNotIn("results", kws)
        self.assertNotIn("search", kws)

        unrelated_drug = {"title": "Quantum mechanics in drug design: Progress, challenges, and future frontiers"}
        unrelated_gpt = {"title": "Is GPT-4 conscious?", "abstract": "Qualitative measurements on GPT-4 consciousness."}
        relevant_godot = {"title": "Artificial Intelligence in Video Game Development with Accessibilities in Godot Engine"}

        self.assertEqual(agent.score_paper_relevance(unrelated_drug, kws, q), 0)
        self.assertEqual(agent.score_paper_relevance(unrelated_gpt, kws, q), 0)
        self.assertGreater(agent.score_paper_relevance(relevant_godot, kws, q), 0)


if __name__ == "__main__":
    unittest.main()
