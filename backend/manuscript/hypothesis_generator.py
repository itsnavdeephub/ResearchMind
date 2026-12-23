"""Intelligent Research Hypothesis Generation Service for ResearchMind Manuscript Studio (Step 4).

Generates logically structured, falsifiable research hypotheses grounded in accepted
research gaps, researcher-approved contributions, research questions/objectives,
proposed methodology, and verified literature. Enforces variable operationalization,
paradigm awareness (statistical H0/H1 vs qualitative/exploratory), quality validation,
experiment mapping recommendations, and strict researcher-approval gating.
"""

from __future__ import annotations

import json
import re
import sys
import uuid
from datetime import datetime, timezone
from typing import Any

import requests

from backend.agents.gap_analyzer import GapAnalyzer
from backend.manuscript.citation_manager import CitationManager
from backend.manuscript.gap_analysis_service import ManuscriptLiteratureContext
from backend.manuscript.hypothesis_validator import (
    HypothesisValidator,
    detect_conflicting_hypotheses,
)

QWEN_URL = "http://127.0.0.1:8100/v1/chat/completions"
QWEN_MODEL = "qwen-research"
TIMEOUT_SECONDS = 120
MAX_OUTPUT_TOKENS = 3500

HYPOTHESIS_TYPES = [
    "Null hypothesis (H0)",
    "Alternative hypothesis (H1)",
    "Directional hypothesis",
    "Non-directional hypothesis",
    "Research hypothesis",
    "Comparative hypothesis",
    "Relationship hypothesis",
]

QUALITATIVE_INDICATORS = (
    "qualitative",
    "exploratory",
    "conceptual",
    "phenomenolog",
    "grounded theory",
    "ethnograph",
    "thematic analysis",
    "review paper",
    "systematic literature review",
    "philosophical",
    "interpretive",
)

STATISTICAL_INDICATORS = (
    "experiment",
    "dataset",
    "benchmark",
    "statistical",
    "ablation",
    "classifier",
    "regression",
    "neural network",
    "randomized",
    "controlled trial",
    "accuracy",
    "auc",
    "f1",
    "latency",
    "compare",
    "evaluate",
)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def normalize_hypothesis_type(raw_type: str, allow_statistical: bool = True) -> str:
    """Normalize hypothesis type strictly into one of the 7 supported types."""
    low = (raw_type or "").strip().lower()
    for ht in HYPOTHESIS_TYPES:
        if low == ht.lower():
            if not allow_statistical and ht in ("Null hypothesis (H0)", "Alternative hypothesis (H1)"):
                return "Research hypothesis"
            return ht

    if allow_statistical:
        if "null" in low or "h0" in low:
            return "Null hypothesis (H0)"
        if "alternative" in low or "h1" in low:
            return "Alternative hypothesis (H1)"
    if "directional" in low and "non" not in low:
        return "Directional hypothesis"
    if "non-directional" in low or "nondirectional" in low:
        return "Non-directional hypothesis"
    if "compar" in low:
        return "Comparative hypothesis"
    if "relation" in low or "correlat" in low or "associat" in low:
        return "Relationship hypothesis"
    return "Research hypothesis"


def classify_research_paradigm(manuscript: dict[str, Any]) -> dict[str, Any]:
    """Determine whether the research design supports statistical hypothesis testing (H0/H1) or is qualitative/exploratory."""
    paper_type = str(manuscript.get("paper_type") or "").lower()
    methodology = str(manuscript.get("proposed_methodology") or "").lower()
    domain = str(manuscript.get("domain") or "").lower()
    dataset = str(manuscript.get("dataset_info") or "").lower()
    design_pref = str((manuscript.get("writing_preferences") or {}).get("research_design", "")).lower()

    combined = f"{paper_type} {methodology} {domain} {design_pref}".strip()

    has_qual = any(ind in combined for ind in QUALITATIVE_INDICATORS)
    has_stat = any(ind in (combined + " " + dataset) for ind in STATISTICAL_INDICATORS)

    # Purely conceptual/qualitative/review without explicit statistical testing setup
    if has_qual and ("statistical" not in design_pref and "quantitative" not in design_pref):
        return {
            "paradigm": "qualitative_exploratory_conceptual",
            "statistical_hypotheses_applicable": False,
            "reason": (
                "Research design is identified as qualitative, exploratory, conceptual, or review-based. "
                "Statistical Null (H0) / Alternative (H1) hypotheses are NOT forced on non-statistical designs."
            ),
        }
    if not has_stat and not dataset and "qualitative" in combined:
        return {
            "paradigm": "qualitative_exploratory_conceptual",
            "statistical_hypotheses_applicable": False,
            "reason": "Qualitative or exploratory methodology detected without quantitative hypothesis testing.",
        }

    return {
        "paradigm": "quantitative_statistical",
        "statistical_hypotheses_applicable": True,
        "reason": "Research methodology and evaluation setting support testable statistical H0/H1 hypotheses.",
    }


class HypothesisGenerator:
    """Generates, validates, edits, and persists research hypotheses for Manuscript Studio."""

    def __init__(
        self,
        api_url: str = QWEN_URL,
        model: str = QWEN_MODEL,
        literature_context: ManuscriptLiteratureContext | None = None,
        validator: HypothesisValidator | None = None,
    ):
        self.api_url = api_url
        self.model = model
        self.literature_context = literature_context or ManuscriptLiteratureContext()
        self.validator = validator or HypothesisValidator(api_url=api_url, model=model)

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
            raise ValueError("LLM returned invalid JSON for hypothesis generation.")
        return parsed

    def generate_hypotheses(
        self,
        manuscript: dict[str, Any],
        citation_manager: CitationManager | None = None,
        context_override: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Generate grounded hypotheses, variables, H0/H1 pairs, validations, and experiment mappings."""
        manuscript_id = manuscript.get("manuscript_id") or ""
        now = _now_iso()

        # 1. Inspect Gaps (prefer researcher-accepted gaps; fail safely if NO gaps exist)
        accepted_gaps = manuscript.get("accepted_research_gaps") or [
            g for g in (manuscript.get("research_gaps") or []) if g.get("decision") == "accepted"
        ]
        pending_gaps = [
            g for g in (manuscript.get("research_gaps") or [])
            if g.get("decision") != "rejected"
        ]
        profile_gap = (manuscript.get("research_gap") or "").strip()

        target_gaps = accepted_gaps if accepted_gaps else pending_gaps
        if not target_gaps and profile_gap:
            target_gaps = [{"gap_id": "gap_profile", "title": profile_gap[:120], "explanation": profile_gap, "decision": "profile"}]

        if not target_gaps:
            return {
                "status": "missing_gaps",
                "manuscript_id": manuscript_id,
                "llm_status": "not_run",
                "retrieval_status": "not_run",
                "message": "Missing research gaps: identify or accept at least one potential research gap before generating hypotheses.",
                "hypotheses": [],
                "generated_at": now,
            }

        # 2. Inspect Research Objectives (fail safely if missing)
        refined_rq_obj = manuscript.get("refined_rq_objectives") or {}
        refined_objs = refined_rq_obj.get("research_objectives") or []
        profile_objs = [o for o in (manuscript.get("research_objectives") or []) if str(o).strip()]
        if not refined_objs and not profile_objs:
            return {
                "status": "missing_objectives",
                "manuscript_id": manuscript_id,
                "llm_status": "not_run",
                "retrieval_status": "not_run",
                "message": "Missing research objectives: provide or refine research objectives before generating aligned hypotheses.",
                "hypotheses": [],
                "generated_at": now,
            }

        # 3. Inspect Research Questions & Contributions
        refined_rqs = refined_rq_obj.get("research_questions") or []
        profile_rqs = [q for q in (manuscript.get("research_questions") or []) if str(q).strip()]

        accepted_contribs = manuscript.get("accepted_contributions") or [
            c for c in (manuscript.get("candidate_contributions") or []) if c.get("decision") == "accepted"
        ]
        if not accepted_contribs:
            profile_contribs = [c for c in (manuscript.get("expected_contributions") or []) if str(c).strip()]
            target_contribs = [
                {"contribution_id": f"contrib_prof_{i+1}", "contribution_statement": str(c)}
                for i, c in enumerate(profile_contribs)
            ]
        else:
            target_contribs = accepted_contribs

        # 4. Classify Research Paradigm (Quantitative Statistical vs Qualitative / Exploratory / Conceptual)
        paradigm_info = classify_research_paradigm(manuscript)
        stat_applicable = paradigm_info["statistical_hypotheses_applicable"]

        # 5. Gather Literature & Evidence Context (reusing Step 2/3 records or retrieval)
        stored_lit = (manuscript.get("gap_analysis_report") or {}).get("supporting_literature") or []
        if context_override is not None:
            ctx = context_override
        elif stored_lit:
            ctx = {
                "retrieval_status": "cached_verified",
                "papers": stored_lit,
                "evidence_passages": (manuscript.get("gap_analysis_report") or {}).get("evidence_passages", []),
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
                "message": f"Literature retrieval failed ({ctx.get('retrieval_error')}); hypotheses cannot be grounded reliably.",
                "hypotheses": [],
                "generated_at": now,
            }

        papers = ctx.get("papers", [])
        dataset_info = str(manuscript.get("dataset_info") or "").strip()
        methodology = str(manuscript.get("proposed_methodology") or "").strip()

        # Build concise grounded prompt blocks
        gaps_text = "\n".join(
            f"- Gap ID: {g.get('gap_id')} | Title: {g.get('title')} | Explanation: {str(g.get('explanation', ''))[:260]}"
            for g in target_gaps[:6]
        )
        contribs_text = "\n".join(
            f"- Contribution ID: {c.get('contribution_id')} | Statement: {c.get('contribution_statement')}"
            for c in target_contribs[:6]
        ) or "None explicitly approved yet."
        objs_text = "\n".join(
            [f"- Objective ID: {o.get('objective_id')} | {o.get('objective_text')}" for o in refined_objs[:5]]
            or [f"- Objective {i+1}: {o}" for i, o in enumerate(profile_objs[:5])]
        )
        rqs_text = "\n".join(
            [f"- Question ID: {q.get('question_id')} | {q.get('question_text')}" for q in refined_rqs[:5]]
            or [f"- Question {i+1}: {q}" for i, q in enumerate(profile_rqs[:5])]
        ) or "Derive aligned research questions from objectives."
        lit_text = "\n".join(
            f"[{i}] {p.get('title')} (DOI: {p.get('doi') or 'Missing'}, Year: {p.get('publication_year') or 'Unknown'})"
            for i, p in enumerate(papers[:8], start=1)
        ) or "No external papers retrieved; rely conservatively on profile and mark insufficient evidence."

        system_prompt = (
            "You are the Principal Research Hypothesis Architect for ResearchMind. "
            "Formulate rigorous, testable, falsifiable research hypotheses strictly grounded in the manuscript's "
            "accepted research gaps, objectives, contributions, methodology, and verified literature. "
            "INTEGRITY RULES:\n"
            "1. NEVER invent measurement instruments, datasets, or experimental results.\n"
            "2. If dataset/instrument details are missing, set needs_researcher_input=true and note it clearly.\n"
            "3. Literature rationale supports plausibility only; NEVER state that a hypothesis is empirically proven.\n"
            "4. If statistical_hypotheses_applicable is false (qualitative/exploratory/conceptual design), DO NOT force statistical Null (H0) / Alternative (H1) hypotheses; formulate exploratory/conceptual Research hypotheses with null_alternative_pair=null.\n"
            "Return valid JSON only."
        )

        h0_h1_instruction = (
            'Include a logically mutually exclusive `null_alternative_pair`: {"h0_statement": "...", "h1_statement": "...", "is_statistically_testable": true, "pair_consistency_note": "..."} for every quantitative/comparative hypothesis.'
            if stat_applicable
            else 'Research is qualitative/exploratory/conceptual: set `null_alternative_pair` strictly to `null` and do NOT emit statistical Null (H0) or Alternative (H1) hypotheses.'
        )

        user_prompt = f"""MANUSCRIPT PROFILE:
- Title: {manuscript.get('title')}
- Topic: {manuscript.get('topic')}
- Domain: {manuscript.get('domain')}
- Research Paradigm: {paradigm_info['paradigm']} (statistical_hypotheses_applicable={stat_applicable})
- Proposed Methodology: {methodology or 'Not specified'}
- Dataset Info: {dataset_info or 'Not specified (mark variables needing researcher input)'}

ACCEPTED / TARGET RESEARCH GAPS:
{gaps_text}

RESEARCHER-APPROVED CONTRIBUTIONS:
{contribs_text}

RESEARCH OBJECTIVES:
{objs_text}

RESEARCH QUESTIONS:
{rqs_text}

SUPPORTING VERIFIED LITERATURE:
{lit_text}

INSTRUCTIONS:
Generate 2 to 4 logically consistent, non-conflicting hypotheses using these types:
{json.dumps(HYPOTHESIS_TYPES if stat_applicable else ["Research hypothesis", "Comparative hypothesis", "Relationship hypothesis"])}
{h0_h1_instruction}

Return ONLY valid JSON:
{{
  "summary": "Overview of how generated hypotheses address the accepted gaps and objectives.",
  "hypotheses": [
    {{
      "hypothesis_statement": "Clear, falsifiable, specific hypothesis statement",
      "hypothesis_type": "One of the allowed types above",
      "null_alternative_pair": null or {{"h0_statement": "...", "h1_statement": "...", "is_statistically_testable": true, "pair_consistency_note": "..."}},
      "related_question_id": "id or empty",
      "related_question_text": "...",
      "related_objective_id": "id or empty",
      "related_objective_text": "...",
      "related_gap_id": "exact gap_id",
      "related_gap_title": "...",
      "related_contribution_id": "exact contribution_id or empty",
      "related_contribution_statement": "...",
      "supporting_paper_indices": [1],
      "research_rationale": "Literature-grounded plausibility rationale (explicitly NOT empirical proof)",
      "variables_involved": [
        {{
          "variable_name": "...",
          "variable_type": "Independent Variable" | "Dependent Variable" | "Control Variable" | "Mediating Variable" | "Moderating Variable",
          "operational_definition": "Exact operationalization within the proposed methodology",
          "measurement_method": "Exact metric/protocol (or 'Needs Researcher Input: ...' if unspecified)",
          "possible_values_or_scale": "e.g. Continuous [0, 1] | Categorical | Ordinal",
          "relationship_with_hypothesis": "Role in predicting or evaluating the outcome",
          "needs_researcher_input": false
        }}
      ],
      "suggested_measurement_approach": "How dependent outcomes are measured",
      "testability_explanation": "Why and how this hypothesis can be refuted or supported under the methodology"
    }}
  ]
}}"""

        try:
            llm_res = self._call_llm(system_prompt, user_prompt)
            raw_hyps = llm_res.get("hypotheses", [])
            if not isinstance(raw_hyps, list):
                raw_hyps = []
        except Exception as exc:
            # Fail-closed on LLM failure: zero invented or auto-approved hypotheses
            return {
                "status": "llm_failed",
                "manuscript_id": manuscript_id,
                "retrieval_status": ctx.get("retrieval_status", "unknown"),
                "llm_status": "failed",
                "llm_error": str(exc),
                "research_paradigm": paradigm_info["paradigm"],
                "statistical_hypotheses_applicable": stat_applicable,
                "message": f"Hypothesis generation failed due to LLM service error: {exc}",
                "hypotheses": [],
                "generated_at": now,
            }

        gaps_by_id = {g.get("gap_id"): g for g in target_gaps if g.get("gap_id")}
        contribs_by_id = {c.get("contribution_id"): c for c in target_contribs if c.get("contribution_id")}
        default_gap = target_gaps[0]
        default_contrib = target_contribs[0] if target_contribs else None
        default_obj = (
            {"objective_id": refined_objs[0].get("objective_id"), "objective_text": refined_objs[0].get("objective_text")}
            if refined_objs
            else {"objective_id": "obj_profile_1", "objective_text": profile_objs[0]}
        )
        default_rq = (
            {"question_id": refined_rqs[0].get("question_id"), "question_text": refined_rqs[0].get("question_text")}
            if refined_rqs
            else (
                {"question_id": "rq_profile_1", "question_text": profile_rqs[0]}
                if profile_rqs
                else {"question_id": "", "question_text": ""}
            )
        )

        built_hypotheses: list[dict[str, Any]] = []
        for rh in raw_hyps:
            if not isinstance(rh, dict):
                continue
            stmt = str(rh.get("hypothesis_statement") or "").strip()
            if not stmt:
                continue

            h_type = normalize_hypothesis_type(rh.get("hypothesis_type", ""), allow_statistical=stat_applicable)

            # Handle H0 / H1 pairing strictly according to research paradigm
            raw_pair = rh.get("null_alternative_pair")
            if not stat_applicable:
                pair_obj = None
            elif isinstance(raw_pair, dict) and (raw_pair.get("h0_statement") or raw_pair.get("h1_statement")):
                pair_obj = {
                    "h0_statement": str(raw_pair.get("h0_statement") or "").strip(),
                    "h1_statement": str(raw_pair.get("h1_statement") or stmt).strip(),
                    "is_statistically_testable": True,
                    "pair_consistency_note": str(raw_pair.get("pair_consistency_note") or "Mutually exclusive null and alternative pair.").strip(),
                }
            else:
                pair_obj = None

            matched_gap = gaps_by_id.get(rh.get("related_gap_id")) or default_gap
            matched_contrib = contribs_by_id.get(rh.get("related_contribution_id")) or default_contrib

            # Supporting literature strictly from retrieved/verified sources (never fabricated DOIs)
            sup_lit: list[dict[str, Any]] = []
            for pi in (rh.get("supporting_paper_indices") or []):
                try:
                    p_idx = int(pi)
                    if 1 <= p_idx <= len(papers):
                        po = papers[p_idx - 1]
                        sup_lit.append({
                            "document_id": po.get("document_id"),
                            "title": po.get("title"),
                            "doi": po.get("doi"),
                            "excerpt": ((po.get("passages") or [{}])[0].get("excerpt")
                                        or (po.get("passages") or [{}])[0].get("text") or "")[:300],
                        })
                except (TypeError, ValueError):
                    continue

            # Normalize variables without inventing missing instruments
            raw_vars = rh.get("variables_involved") if isinstance(rh.get("variables_involved"), list) else []
            norm_vars: list[dict[str, Any]] = []
            for rv in raw_vars:
                if not isinstance(rv, dict):
                    continue
                meas = str(rv.get("measurement_method") or "").strip()
                needs_inp = bool(rv.get("needs_researcher_input", False))
                if not dataset_info and ("dataset" in meas.lower() or not meas):
                    needs_inp = True
                norm_vars.append({
                    "variable_name": str(rv.get("variable_name") or "").strip(),
                    "variable_type": str(rv.get("variable_type") or "").strip(),
                    "operational_definition": str(rv.get("operational_definition") or "").strip(),
                    "measurement_method": meas,
                    "possible_values_or_scale": str(rv.get("possible_values_or_scale") or "").strip(),
                    "relationship_with_hypothesis": str(rv.get("relationship_with_hypothesis") or "").strip(),
                    "needs_researcher_input": needs_inp,
                })

            hid = f"hyp_{uuid.uuid4().hex[:8]}"
            hyp_rec = {
                "hypothesis_id": hid,
                "hypothesis_statement": stmt,
                "hypothesis_type": h_type,
                "null_alternative_pair": pair_obj,
                "related_research_question": {
                    "question_id": str(rh.get("related_question_id") or default_rq["question_id"]),
                    "question_text": str(rh.get("related_question_text") or default_rq["question_text"]),
                },
                "related_research_objective": {
                    "objective_id": str(rh.get("related_objective_id") or default_obj["objective_id"]),
                    "objective_text": str(rh.get("related_objective_text") or default_obj["objective_text"]),
                },
                "related_research_gap": {
                    "gap_id": matched_gap.get("gap_id"),
                    "gap_title": str(rh.get("related_gap_title") or matched_gap.get("title") or ""),
                },
                "related_contribution": {
                    "contribution_id": matched_contrib.get("contribution_id") if matched_contrib else None,
                    "contribution_statement": (
                        str(rh.get("related_contribution_statement") or "")
                        or (matched_contrib.get("contribution_statement") if matched_contrib else "")
                    ),
                },
                "supporting_literature": sup_lit,
                "research_rationale": str(rh.get("research_rationale") or "").strip(),
                "variables_involved": norm_vars,
                "suggested_measurement_approach": str(rh.get("suggested_measurement_approach") or "").strip(),
                "testability_explanation": str(rh.get("testability_explanation") or "").strip(),
                "empirical_status": "Proposed (Untested)",
                "approval_status": "pending",  # Never automatically approved
                "added_to_manuscript": False,
                "edited": False,
                "original_statement": stmt,
                "decision_note": "",
                "decided_at": None,
                "decided_by": None,
                "experiment_mapping": None,
            }
            built_hypotheses.append(hyp_rec)

        # 6. Validate entire hypothesis set (enabling cross-hypothesis conflict detection)
        conflicting_pairs = detect_conflicting_hypotheses(built_hypotheses)
        for h in built_hypotheses:
            v_rep = self.validator.validate_hypothesis(h, manuscript, all_hypotheses=built_hypotheses)
            h["validation_report"] = v_rep
            h["validation_status"] = v_rep["validation_status"]
            # Generate deterministic-fast experiment mapping recommendations on generation (non-blocking)
            h["experiment_mapping"] = {
                "status": "recommendation",
                "is_recommendation_only": True,
                "actual_results_available": False,
                "experiment_procedure": (
                    f"Design controlled evaluation using {methodology or 'proposed methodology'} "
                    f"to measure {', '.join(v['variable_name'] for v in h['variables_involved'][:2]) or 'target outcomes'}."
                ),
                "independent_variables": [v["variable_name"] for v in h["variables_involved"] if "independent" in v.get("variable_type", "").lower()],
                "dependent_variables": [v["variable_name"] for v in h["variables_involved"] if "dependent" in v.get("variable_type", "").lower()],
                "control_conditions": [v["variable_name"] for v in h["variables_involved"] if "control" in v.get("variable_type", "").lower()] or ["Baseline comparison under matched dataset splits"],
                "evaluation_metrics": [h["suggested_measurement_approach"]] if h["suggested_measurement_approach"] else ["Needs Researcher Input"],
                "data_requirements": dataset_info or "Needs Researcher Input: specify target dataset and sample size.",
                "statistical_tests": (
                    ["Paired statistical test across evaluation folds (alpha = 0.05)"]
                    if stat_applicable else ["Not applicable (qualitative/exploratory research design)"]
                ),
                "evidence_needed": "Reproducible empirical measurements verifying or refuting the predicted relationship.",
                "recommendation_notice": "Recommended protocol only — NOT experimental evidence or proof.",
            }

        return {
            "status": "success",
            "manuscript_id": manuscript_id,
            "retrieval_status": ctx.get("retrieval_status", "cached_verified"),
            "llm_status": "success",
            "research_paradigm": paradigm_info["paradigm"],
            "statistical_hypotheses_applicable": stat_applicable,
            "paradigm_note": paradigm_info["reason"],
            "summary": str(llm_res.get("summary") or "Candidate research hypotheses synthesized and validated."),
            "conflicting_pairs": conflicting_pairs,
            "supporting_paper_ids": [p.get("document_id") or p.get("title") for p in papers],
            "hypotheses": built_hypotheses,
            "generated_at": now,
        }

    def edit_hypothesis(
        self,
        manuscript: dict[str, Any],
        hypothesis_id: str,
        updates: dict[str, Any],
    ) -> dict[str, Any]:
        """Allow researcher editing of hypothesis fields and re-run full validation."""
        hyps = manuscript.get("hypotheses") or []
        target = next((h for h in hyps if h.get("hypothesis_id") == hypothesis_id), None)
        if not target:
            raise ValueError(f"Hypothesis '{hypothesis_id}' not found in manuscript.")

        paradigm_info = classify_research_paradigm(manuscript)
        editable_fields = {
            "hypothesis_statement",
            "hypothesis_type",
            "null_alternative_pair",
            "variables_involved",
            "suggested_measurement_approach",
            "research_rationale",
            "testability_explanation",
        }

        changed = False
        for k, v in updates.items():
            if k in editable_fields and v is not None:
                if k == "hypothesis_type":
                    v = normalize_hypothesis_type(str(v), allow_statistical=paradigm_info["statistical_hypotheses_applicable"])
                target[k] = v
                changed = True

        if changed:
            target["edited"] = True
            target["edited_at"] = _now_iso()

        # Re-validate across full hypothesis list
        for h in hyps:
            rep = self.validator.validate_hypothesis(h, manuscript, all_hypotheses=hyps)
            h["validation_report"] = rep
            h["validation_status"] = rep["validation_status"]

        # Keep accepted_hypotheses in sync if edited
        manuscript["accepted_hypotheses"] = [
            h for h in hyps if h.get("approval_status") == "accepted"
        ]
        return target

    @staticmethod
    def apply_hypothesis_decision(
        manuscript: dict[str, Any],
        hypothesis_id: str,
        decision: str,
        note: str = "",
        decided_by: str = "researcher",
        add_to_manuscript: bool | None = None,
    ) -> dict[str, Any]:
        """Record researcher accept/reject/pending decision and enforce approval before adding to manuscript."""
        dec = (decision or "").strip().lower()
        if dec not in ("accepted", "rejected", "pending"):
            raise ValueError(f"Invalid hypothesis decision '{decision}'. Must be accepted, rejected, or pending.")

        hyps = manuscript.get("hypotheses") or []
        target = next((h for h in hyps if h.get("hypothesis_id") == hypothesis_id), None)
        if not target:
            raise ValueError(f"Hypothesis '{hypothesis_id}' not found in manuscript.")

        if add_to_manuscript is True and dec != "accepted":
            raise ValueError("Researcher approval ('accepted') is strictly required before adding a hypothesis to the manuscript.")

        now = _now_iso()
        target["approval_status"] = dec
        target["decision_note"] = note
        target["decided_at"] = now
        target["decided_by"] = decided_by

        if dec != "accepted":
            target["added_to_manuscript"] = False
        elif add_to_manuscript is not None:
            target["added_to_manuscript"] = bool(add_to_manuscript)

        manuscript["accepted_hypotheses"] = [
            h for h in hyps if h.get("approval_status") == "accepted"
        ]
        manuscript["manuscript_hypotheses_added"] = [
            {
                "hypothesis_id": h["hypothesis_id"],
                "hypothesis_statement": h["hypothesis_statement"],
                "hypothesis_type": h.get("hypothesis_type"),
                "null_alternative_pair": h.get("null_alternative_pair"),
                "empirical_status": h.get("empirical_status", "Proposed (Untested)"),
            }
            for h in hyps
            if h.get("approval_status") == "accepted" and h.get("added_to_manuscript") is True
        ]
        return target
