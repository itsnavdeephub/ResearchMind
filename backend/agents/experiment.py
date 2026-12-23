"""Experiment Planning & Design Agent for ResearchMind."""

from __future__ import annotations

from typing import Any


class ExperimentAgent:
    """Designs grounded experiments (delegates structured Manuscript Studio workflows to ExperimentDesignService)."""

    def plan_experiment(self, query: str, evidence: list[dict[str, Any]]) -> str:
        if not evidence:
            return f"Insufficient retrieved evidence to design a follow-up experiment for: {query}."

        from backend.manuscript.experiment_design_service import ExperimentDesignService

        pseudo_ms = {
            "manuscript_id": "ad_hoc_exp",
            "title": query,
            "topic": query,
            "proposed_methodology": "Empirical comparison grounded in retrieved literature.",
            "research_objectives": [f"Evaluate {query}"],
            "hypotheses": [
                {
                    "hypothesis_id": "hyp_ad_hoc",
                    "hypothesis_statement": f"Proposed approach improves target outcome for {query}.",
                    "hypothesis_type": "Research hypothesis",
                    "approval_status": "accepted",
                    "variables_involved": [],
                }
            ],
        }
        ctx_override = {
            "retrieval_status": "ad_hoc_evidence",
            "papers": [
                {
                    "document_id": e.get("document_id"),
                    "title": e.get("title") or e.get("filename") or "Source Paper",
                    "doi": e.get("doi"),
                    "publication_year": e.get("publication_year"),
                    "datasets": [],
                    "methods": [],
                }
                for e in evidence[:5]
            ],
        }
        svc = ExperimentDesignService()
        res = svc.design_experiments(pseudo_ms, context_override=ctx_override)
        exps = res.get("experiments") or []
        if exps:
            e = exps[0]
            return f"{e.get('experiment_title')}: {e.get('experiment_objective')}"
        return f"Proposed follow-up evaluation for: {query} using {len(evidence)} retrieved evidence chunks."
