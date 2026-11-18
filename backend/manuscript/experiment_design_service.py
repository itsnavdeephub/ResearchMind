"""Intelligent Experiment Design Service for ResearchMind Manuscript Studio (Step 5).

Synthesizes structured, reproducible experiment designs strictly from
researcher-approved hypotheses, research questions, objectives, accepted
gaps/contributions, methodology, and verified literature context. Enforces
non-fabrication rules, design awareness (non-ML designs never forced into ML),
configuration editing, dataset/model curation, and approval gating.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any

import requests

from backend.agents.gap_analyzer import GapAnalyzer
from backend.manuscript.citation_manager import CitationManager
from backend.manuscript.dataset_recommender import DatasetRecommender
from backend.manuscript.experiment_recommender import (
    build_experimental_configuration,
    classify_experiment_research_design,
    generate_experiment_protocol,
    normalize_model_recommendations,
    plan_statistical_analysis,
    recommend_evaluation_metrics,
)
from backend.manuscript.gap_analysis_service import ManuscriptLiteratureContext

QWEN_URL = "http://127.0.0.1:8100/v1/chat/completions"
QWEN_MODEL = "qwen-research"
TIMEOUT_SECONDS = 120
MAX_OUTPUT_TOKENS = 3800


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class ExperimentDesignService:
    """Orchestrates Step 5 Experiment Design, Recommendations, Configuration & Approvals."""

    def __init__(
        self,
        api_url: str = QWEN_URL,
        model: str = QWEN_MODEL,
        literature_context: ManuscriptLiteratureContext | None = None,
    ):
        self.api_url = api_url
        self.model = model
        self.literature_context = literature_context or ManuscriptLiteratureContext()

    def _call_llm(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        resp = requests.post(
            self.api_url,
            json={
                "model": self.model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                "temperature": 0.15,
                "max_tokens": MAX_OUTPUT_TOKENS,
            },
            timeout=TIMEOUT_SECONDS,
        )
        resp.raise_for_status()
        raw = resp.json()["choices"][0]["message"]["content"]
        parsed = GapAnalyzer._parse_json(raw)
        if not isinstance(parsed, dict) or parsed.get("summary") == "Parsing error occurred while processing model output.":
            raise ValueError("LLM returned invalid JSON for experiment design.")
        return parsed

    def design_experiments(
        self,
        manuscript: dict[str, Any],
        citation_manager: CitationManager | None = None,
        context_override: dict[str, Any] | None = None,
        hypothesis_ids: list[str] | None = None,
    ) -> dict[str, Any]:
        """Generate structured experiment designs strictly from researcher-approved hypotheses."""
        manuscript_id = manuscript.get("manuscript_id") or ""
        now = _now_iso()

        # 1. Strictly enforce researcher-approved hypotheses
        all_hyps = manuscript.get("hypotheses") or []
        approved_hyps = [h for h in all_hyps if h.get("approval_status") == "accepted"]
        if not approved_hyps:
            approved_hyps = manuscript.get("accepted_hypotheses") or []

        if hypothesis_ids:
            id_set = set(hypothesis_ids)
            approved_hyps = [h for h in approved_hyps if h.get("hypothesis_id") in id_set]

        if not approved_hyps:
            return {
                "status": "missing_approved_hypotheses",
                "manuscript_id": manuscript_id,
                "retrieval_status": "not_run",
                "llm_status": "not_run",
                "message": (
                    "At least one researcher-approved hypothesis is required before designing experiments. "
                    "Accept a validated hypothesis in Step 4 first."
                ),
                "experiments": [],
                "generated_at": now,
            }

        # 2. Gather grounded literature & evidence (reuse cached Step 3/4 verified records or retrieve)
        stored_lit = (manuscript.get("gap_analysis_report") or {}).get("supporting_literature") or []
        if context_override is not None:
            ctx = context_override
        elif stored_lit:
            ctx = {
                "retrieval_status": "cached_verified",
                "papers": stored_lit,
            }
        else:
            ctx = self.literature_context.gather(manuscript, citation_manager=citation_manager, candidate_k=20, final_k=6)

        if ctx.get("retrieval_status") == "failed":
            return {
                "status": "retrieval_failed",
                "manuscript_id": manuscript_id,
                "retrieval_status": "failed",
                "retrieval_error": ctx.get("retrieval_error"),
                "llm_status": "not_run",
                "message": f"Literature retrieval failed ({ctx.get('retrieval_error')}); experiment design aborted without fabrication.",
                "experiments": [],
                "generated_at": now,
            }

        papers = ctx.get("papers") or []
        design_info = classify_experiment_research_design(manuscript)
        accepted_gaps = manuscript.get("accepted_research_gaps") or [
            g for g in (manuscript.get("research_gaps") or []) if g.get("decision") == "accepted"
        ]
        accepted_contribs = manuscript.get("accepted_contributions") or [
            c for c in (manuscript.get("candidate_contributions") or []) if c.get("decision") == "accepted"
        ]
        rqs = (manuscript.get("refined_rq_objectives") or {}).get("research_questions") or manuscript.get("research_questions") or []
        objs = (manuscript.get("refined_rq_objectives") or {}).get("research_objectives") or manuscript.get("research_objectives") or []

        hyps_text = "\n".join(
            f"- {h.get('hypothesis_id')}: [{h.get('hypothesis_type')}] {h.get('hypothesis_statement')}"
            for h in approved_hyps[:6]
        )
        lit_text = "\n".join(
            f"[{i}] {p.get('title')} (DOI: {p.get('doi') or 'Missing'}, Datasets: {', '.join(p.get('datasets') or ['None reported'])}, Methods: {', '.join(p.get('methods') or ['None reported'])})"
            for i, p in enumerate(papers[:8], start=1)
        ) or "No external papers retrieved."

        system_prompt = (
            "You are the Principal Experimental Methodologist for ResearchMind. "
            "Design rigorous, reproducible experiments grounded strictly in the researcher's approved hypotheses, "
            "objectives, methodology, and verified literature.\n"
            "STRICT INTEGRITY RULES:\n"
            "1. NEVER invent experimental results, benchmark scores, or p-values.\n"
            "2. NEVER invent dataset URLs, licenses, or sample sizes; mark unverified dataset metadata clearly.\n"
            "3. NEVER claim any recommended model has been trained or evaluated.\n"
            "4. If is_ml_appropriate is false (qualitative, survey, observational, or simulation design), do NOT force neural network training pipelines.\n"
            "5. If multiple approved hypotheses share overlapping methodology/metrics, group them coherently or design linked sub-experiments.\n"
            "Return ONLY valid JSON."
        )

        user_prompt = f"""MANUSCRIPT CONTEXT:
- Title: {manuscript.get('title')}
- Domain: {manuscript.get('domain')}
- Research Design: {design_info['research_design']} (is_ml_appropriate={design_info['is_ml_appropriate']}, task_family={design_info['task_family']})
- Methodology: {manuscript.get('proposed_methodology') or 'Not specified'}
- Dataset Info: {manuscript.get('dataset_info') or 'Not specified (flag researcher input needed)'}
- Research Objectives: {json.dumps(objs[:4])}
- Research Questions: {json.dumps(rqs[:4])}
- Accepted Gaps: {json.dumps([g.get('title') for g in accepted_gaps[:4]])}
- Approved Contributions: {json.dumps([c.get('contribution_statement') for c in accepted_contribs[:4]])}

APPROVED HYPOTHESES:
{hyps_text}

SUPPORTING VERIFIED LITERATURE:
{lit_text}

Return ONLY valid JSON:
{{
  "summary": "Overview of experiment design strategy",
  "experiments": [
    {{
      "experiment_title": "Specific descriptive experiment title",
      "experiment_objective": "Clear evaluation objective",
      "related_hypothesis_ids": ["hyp_id_1"],
      "experimental_approach": "{design_info['research_design']}",
      "required_materials_and_resources": ["Compute/software/instrument resources required"],
      "dataset_requirements": "Target dataset/sample requirements",
      "model_or_algorithm_requirements": "Model, baseline, or analytical method requirements",
      "experimental_conditions": ["Baseline vs Proposed condition 1", "Ablation condition 2"],
      "reproducibility_requirements": ["Seed pinning", "Environment lockfile", "Data split checksum"],
      "expected_observations": "Observable outcomes that would support or refute the hypothesis (explicitly untested)",
      "limitations": ["Key threats to validity or constraints"],
      "dataset_candidates": [
        {{
          "dataset_name": "Candidate dataset name",
          "description": "What it contains",
          "suitability_explanation": "Why suitable for this hypothesis",
          "advantages": ["..."],
          "limitations": ["..."]
        }}
      ],
      "model_or_method_candidates": [
        {{
          "name": "Model or method name",
          "category": "Proposed Model | Baseline | Pretrained Model | Analytical Method",
          "purpose": "Role in experiment",
          "suitability_explanation": "Why aligned with research design",
          "computational_requirements": "Estimated requirement",
          "potential_limitations": ["..."],
          "alternative_approaches": ["..."]
        }}
      ],
      "configuration": {{
        "hyperparameters": {{}},
        "training_configuration": "...",
        "validation_strategy": "...",
        "test_configuration": "...",
        "random_seeds": [42, 123, 456],
        "hardware_requirements": "...",
        "number_of_experimental_runs": 3
      }},
      "recommended_metrics": [],
      "statistical_analysis_plan": {{}},
      "protocol_steps": []
    }}
  ]
}}"""

        try:
            llm_res = self._call_llm(system_prompt, user_prompt)
            raw_exps = llm_res.get("experiments") or []
            if not isinstance(raw_exps, list) or len(raw_exps) == 0:
                raise ValueError("LLM returned zero experiment designs.")
        except Exception as exc:
            # Fail closed on LLM error — never fabricate fake successful experiment designs
            return {
                "status": "llm_failed",
                "manuscript_id": manuscript_id,
                "retrieval_status": ctx.get("retrieval_status", "unknown"),
                "llm_status": "failed",
                "llm_error": str(exc),
                "message": f"Experiment design generation failed due to LLM service error: {exc}",
                "experiments": [],
                "generated_at": now,
            }

        hyps_by_id = {h.get("hypothesis_id"): h for h in approved_hyps if h.get("hypothesis_id")}
        built_experiments: list[dict[str, Any]] = []

        for rexp in raw_exps:
            if not isinstance(rexp, dict):
                continue

            req_hids = [hid for hid in (rexp.get("related_hypothesis_ids") or []) if hid in hyps_by_id]
            linked_hyps = [hyps_by_id[hid] for hid in req_hids] if req_hids else list(approved_hyps)
            linked_hids = [h["hypothesis_id"] for h in linked_hyps if h.get("hypothesis_id")]

            ds_bundle = DatasetRecommender.build_recommendations(
                manuscript=manuscript,
                literature_papers=papers,
                llm_datasets=rexp.get("dataset_candidates"),
            )
            models = normalize_model_recommendations(
                design_info=design_info,
                literature_papers=papers,
                llm_models=rexp.get("model_or_method_candidates"),
            )
            config = build_experimental_configuration(
                manuscript=manuscript,
                hypotheses=linked_hyps,
                design_info=design_info,
                llm_config=rexp.get("configuration"),
            )
            metrics = recommend_evaluation_metrics(
                design_info=design_info,
                hypotheses=linked_hyps,
                llm_metrics=rexp.get("recommended_metrics"),
            )
            stat_plan = plan_statistical_analysis(
                design_info=design_info,
                hypotheses=linked_hyps,
                llm_plan=rexp.get("statistical_analysis_plan"),
            )
            protocol_steps = generate_experiment_protocol(
                manuscript=manuscript,
                hypotheses=linked_hyps,
                design_info=design_info,
                config=config,
                datasets=ds_bundle["recommendations"],
                models=models,
                metrics=metrics,
                stat_plan=stat_plan,
                llm_steps=rexp.get("protocol_steps"),
            )

            linked_rqs = []
            for h in linked_hyps:
                rq_txt = (h.get("related_research_question") or {}).get("question_text")
                if rq_txt and rq_txt not in linked_rqs:
                    linked_rqs.append(rq_txt)
            if not linked_rqs:
                linked_rqs = [str(r.get("question_text") if isinstance(r, dict) else r) for r in rqs[:3]]

            selected_ds_names = [
                d["dataset_name"] for d in ds_bundle["recommendations"] if d.get("selected_by_researcher")
            ]

            exp_rec = {
                "experiment_id": f"exp_{uuid.uuid4().hex[:8]}",
                "experiment_title": str(rexp.get("experiment_title") or f"{design_info['research_design']} for {manuscript.get('topic')}").strip(),
                "experiment_objective": str(rexp.get("experiment_objective") or f"Empirically evaluate {len(linked_hyps)} approved hypothesis/hypotheses.").strip(),
                "related_hypothesis_ids": linked_hids,
                "related_gap_ids": list({(h.get("related_research_gap") or {}).get("gap_id") for h in linked_hyps if (h.get("related_research_gap") or {}).get("gap_id")}),
                "related_contribution_ids": list({(h.get("related_contribution") or {}).get("contribution_id") for h in linked_hyps if (h.get("related_contribution") or {}).get("contribution_id")}),
                "research_questions": linked_rqs,
                "research_methodology": str(manuscript.get("proposed_methodology") or "").strip(),
                "experimental_approach": design_info["research_design"],
                "task_family": design_info["task_family"],
                "is_ml_appropriate": design_info["is_ml_appropriate"],
                "required_materials_and_resources": rexp.get("required_materials_and_resources") or [],
                "dataset_requirements": str(rexp.get("dataset_requirements") or manuscript.get("dataset_info") or "Needs researcher dataset specification").strip(),
                "missing_dataset_info": ds_bundle["missing_dataset_info"],
                "missing_dataset_warning": ds_bundle["missing_dataset_warning"],
                "dataset_recommendations": ds_bundle["recommendations"],
                "selected_datasets": selected_ds_names,
                "model_or_algorithm_requirements": str(rexp.get("model_or_algorithm_requirements") or "").strip(),
                "model_recommendations": models,
                "selected_models": [],
                "independent_variables": config["independent_variables"],
                "dependent_variables": config["dependent_variables"],
                "control_variables": config["control_variables"],
                "experimental_configuration": config,
                "experimental_conditions": rexp.get("experimental_conditions") or ["Baseline Condition", "Proposed Condition"],
                "evaluation_metrics": metrics,
                "statistical_analysis_plan": stat_plan,
                "protocol_steps": protocol_steps,
                "reproducibility_requirements": rexp.get("reproducibility_requirements") or [
                    "Fix random seeds and document splits",
                    "Record commit hash, hardware specs, and dependency versions",
                ],
                "expected_observations": str(rexp.get("expected_observations") or "Untested proposal — awaiting genuine execution results.").strip(),
                "limitations": rexp.get("limitations") or ["Pending empirical verification."],
                "supporting_literature": [
                    {
                        "document_id": p.get("document_id"),
                        "title": p.get("title"),
                        "doi": p.get("doi"),
                        "publication_year": p.get("publication_year"),
                    }
                    for p in papers[:6]
                ],
                "approval_status": "pending",  # Strictly requires researcher approval
                "approval_note": "",
                "approved_by": None,
                "approved_at": None,
                "execution_status": "not_executed",
                "is_executed": False,
                "created_at": now,
                "updated_at": now,
            }
            built_experiments.append(exp_rec)

        return {
            "status": "success",
            "manuscript_id": manuscript_id,
            "retrieval_status": ctx.get("retrieval_status", "cached_verified"),
            "llm_status": "success",
            "research_design": design_info["research_design"],
            "is_ml_appropriate": design_info["is_ml_appropriate"],
            "summary": str(llm_res.get("summary") or "Generated structured experiment design recommendations.").strip(),
            "experiments": built_experiments,
            "generated_at": now,
        }

    @staticmethod
    def update_experiment(
        manuscript: dict[str, Any],
        experiment_id: str,
        updates: dict[str, Any],
    ) -> dict[str, Any]:
        """Edit configuration/variables/parameters or curate datasets/models/metrics cleanly."""
        designs = manuscript.get("experiment_designs") or []
        exp = next((e for e in designs if e.get("experiment_id") == experiment_id), None)
        if not exp:
            raise ValueError(f"Experiment '{experiment_id}' not found.")

        for field in (
            "experiment_title",
            "experiment_objective",
            "dataset_requirements",
            "model_or_algorithm_requirements",
            "experimental_conditions",
            "expected_observations",
            "limitations",
            "reproducibility_requirements",
        ):
            if field in updates and updates[field] is not None:
                exp[field] = updates[field]

        # Configuration updates mark researcher customization cleanly
        if isinstance(updates.get("experimental_configuration"), dict):
            cfg = exp.setdefault("experimental_configuration", {})
            cfg.update(updates["experimental_configuration"])
            cfg["configuration_status"] = "researcher_customized"
            for vkey in ("independent_variables", "dependent_variables", "control_variables"):
                if vkey in cfg:
                    exp[vkey] = cfg[vkey]

        for vkey in ("independent_variables", "dependent_variables", "control_variables"):
            if isinstance(updates.get(vkey), list):
                exp[vkey] = updates[vkey]
                exp.setdefault("experimental_configuration", {})[vkey] = updates[vkey]

        # Accept/reject a dataset recommendation by ID
        if updates.get("dataset_decision") and isinstance(updates["dataset_decision"], dict):
            ds_id = updates["dataset_decision"].get("dataset_id")
            dec = str(updates["dataset_decision"].get("decision") or "").lower()
            if dec not in ("accepted", "rejected", "recommended"):
                raise ValueError("Invalid dataset decision.")
            for ds in exp.get("dataset_recommendations") or []:
                if ds.get("dataset_id") == ds_id:
                    ds["selection_status"] = dec
                    ds["selected_by_researcher"] = dec == "accepted"
            exp["selected_datasets"] = [
                d["dataset_name"] for d in (exp.get("dataset_recommendations") or [])
                if d.get("selection_status") == "accepted"
            ]

        # Add custom researcher dataset
        if updates.get("custom_dataset") and isinstance(updates["custom_dataset"], dict):
            DatasetRecommender.add_custom_dataset(exp, updates["custom_dataset"])

        # Accept/reject/select a model recommendation
        if updates.get("model_decision") and isinstance(updates["model_decision"], dict):
            mod_id = updates["model_decision"].get("recommendation_id")
            dec = str(updates["model_decision"].get("decision") or "").lower()
            if dec not in ("accepted", "rejected", "pending"):
                raise ValueError("Invalid model decision.")
            for m in exp.get("model_recommendations") or []:
                if m.get("recommendation_id") == mod_id:
                    m["approval_status"] = dec
            exp["selected_models"] = [
                m["name"] for m in (exp.get("model_recommendations") or [])
                if m.get("approval_status") == "accepted"
            ]

        # Accept/reject a metric recommendation
        if updates.get("metric_decision") and isinstance(updates["metric_decision"], dict):
            met_id = updates["metric_decision"].get("metric_id")
            dec = str(updates["metric_decision"].get("decision") or "").lower()
            for met in exp.get("evaluation_metrics") or []:
                if met.get("metric_id") == met_id:
                    met["selection_status"] = dec

        exp["updated_at"] = _now_iso()
        return exp

    @staticmethod
    def approve_experiment(
        manuscript: dict[str, Any],
        experiment_id: str,
        decision: str = "approved",
        note: str = "",
        approved_by: str = "researcher",
    ) -> dict[str, Any]:
        """Record explicit researcher approval/rejection of an experiment design & parameters."""
        dec = (decision or "").strip().lower()
        if dec not in ("approved", "rejected", "pending"):
            raise ValueError("decision must be 'approved', 'rejected', or 'pending'.")

        designs = manuscript.get("experiment_designs") or []
        exp = next((e for e in designs if e.get("experiment_id") == experiment_id), None)
        if not exp:
            raise ValueError(f"Experiment '{experiment_id}' not found.")

        now = _now_iso()
        exp["approval_status"] = dec
        exp["approval_note"] = note
        exp["approved_by"] = approved_by
        exp["approved_at"] = now
        if dec == "approved" and isinstance(exp.get("experimental_configuration"), dict):
            exp["experimental_configuration"]["configuration_status"] = "researcher_approved"
        exp["updated_at"] = now
        return exp
