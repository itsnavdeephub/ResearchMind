"""Research Hypothesis Agent for ResearchMind."""

from __future__ import annotations

from typing import Any


class HypothesisAgent:
    """Formulates evidence-grounded hypotheses (delegates structured manuscript workflows to HypothesisGenerator)."""

    def formulate(self, query: str, evidence: list[dict[str, Any]]) -> str:
        if not evidence:
            return f"Insufficient retrieved evidence to formulate a grounded hypothesis for: {query}."

        from backend.manuscript.hypothesis_generator import HypothesisGenerator

        pseudo_ms = {
            "manuscript_id": "ad_hoc",
            "title": query,
            "topic": query,
            "research_objectives": [f"Evaluate {query}"],
            "research_gaps": [{"gap_id": "gap_1", "title": query, "explanation": "Ad-hoc query context."}],
            "proposed_methodology": "Empirical comparison against indexed literature baselines.",
        }
        ctx_override = {
            "retrieval_status": "ad_hoc_evidence",
            "papers": [
                {
                    "document_id": e.get("document_id"),
                    "title": e.get("title") or e.get("filename") or "Source Paper",
                    "doi": e.get("doi"),
                    "publication_year": e.get("publication_year"),
                    "passages": [{"chunk_id": e.get("chunk_id"), "excerpt": (e.get("text") or "")[:300]}],
                }
                for e in evidence[:5]
            ],
        }
        gen = HypothesisGenerator()
        res = gen.generate_hypotheses(pseudo_ms, context_override=ctx_override)
        hyps = res.get("hypotheses") or []
        if hyps:
            h = hyps[0]
            return f"{h.get('hypothesis_type')}: {h.get('hypothesis_statement')}"
        return f"Proposed research investigation for: {query} based on {len(evidence)} retrieved passages."
