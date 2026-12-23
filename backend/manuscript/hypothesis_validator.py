"""Hypothesis Quality Validator, Variable Checker & Experiment Mapper (Step 4).

Validates generated or edited research hypotheses across 9 scientific quality criteria:
clarity, specificity, testability, falsifiability, measurability, alignment with objectives,
alignment with accepted gaps, logical consistency (including H0/H1 and cross-hypothesis conflicts),
and methodology availability. Also provides structured experiment design recommendations
without fabricating metrics or marking untested hypotheses as proven.
"""

from __future__ import annotations

import json
import re
import sys
from typing import Any

import requests

from backend.agents.gap_analyzer import GapAnalyzer

QWEN_URL = "http://127.0.0.1:8100/v1/chat/completions"
QWEN_MODEL = "qwen-research"
TIMEOUT_SECONDS = 90

VALIDATION_STATUSES = (
    "Valid candidate",
    "Needs refinement",
    "Insufficient information",
    "Not testable with the proposed methodology",
)

VALID_VARIABLE_TYPES = {
    "independent variable",
    "dependent variable",
    "control variable",
    "mediating variable",
    "moderating variable",
}

UNFALSIFIABLE_PATTERNS = [
    r"\balways works\b",
    r"\b100%\s*(?:perfect|accurate|guarantee)\b",
    r"\bnever fails\b",
    r"\bproves beyond doubt\b",
    r"\bultimately better in all cases\b",
]

VAGUE_PHRASES = [
    "good results", "better performance in general", "some impact", "various factors",
    "improve things", "something happens", "makes a difference somehow",
]

UNMEASURABLE_PATTERNS = [
    r"\binternal\s+(?:soul|essence|spiritual\s+energy|aura)\b",
    r"\bsubjective\s+feeling\s+without\s+measurement\b",
    r"\bunobservable\b",
    r"\bimpossible\s+to\s+measure\b",
    r"\bcannot\s+be\s+(?:measured|quantified|observed)\b",
]


def _tokenize(text: str) -> set[str]:
    stop = {
        "the", "and", "for", "with", "that", "this", "from", "into", "will", "have",
        "does", "than", "more", "less", "using", "between", "across", "under", "when",
        "there", "null", "hypothesis", "alternative", "research", "paper", "study",
    }
    return {w.lower() for w in re.findall(r"[a-zA-Z0-9_-]{3,}", text or "") if w.lower() not in stop}


def validate_variables(variables: list[dict[str, Any]] | None, is_qualitative: bool = False) -> dict[str, Any]:
    """Validate structured variable definitions without inventing instruments or datasets."""
    if not variables or not isinstance(variables, list):
        return {
            "valid": False,
            "has_iv": False,
            "has_dv": False,
            "has_measurable_outcome": False,
            "invalid_variables": [{"variable_name": "(none)", "reason": "No variables identified for this hypothesis."}],
            "needs_researcher_input_count": 0,
        }

    invalid_vars = []
    has_iv = False
    has_dv = False
    has_measurable_outcome = False
    needs_input_count = 0

    for idx, var in enumerate(variables):
        if not isinstance(var, dict):
            invalid_vars.append({"variable_name": f"var_{idx+1}", "reason": "Variable entry is not a valid object."})
            continue

        vname = str(var.get("variable_name") or "").strip()
        vtype_raw = str(var.get("variable_type") or "").strip()
        vtype_low = vtype_raw.lower()
        op_def = str(var.get("operational_definition") or "").strip()
        meas = str(var.get("measurement_method") or "").strip()
        scale = str(var.get("possible_values_or_scale") or "").strip()

        issues = []
        if not vname or len(vname) < 2:
            issues.append("missing variable name")
        if vtype_low not in VALID_VARIABLE_TYPES:
            issues.append(f"invalid variable type '{vtype_raw}'")
        if not op_def or len(op_def) < 8 or op_def.lower() in ("n/a", "tbd", "none", "unknown"):
            issues.append("missing or vague operational definition")
        if not meas or len(meas) < 4 or meas.lower() in ("none", "unmeasurable", "cannot be measured"):
            issues.append("missing or unmeasurable measurement method")
        if not scale or scale.lower() in ("none", "n/a", "unmeasurable"):
            issues.append("missing possible values or measurement scale")

        if var.get("needs_researcher_input"):
            needs_input_count += 1

        if issues:
            invalid_vars.append({
                "variable_name": vname or f"Variable {idx+1}",
                "variable_type": vtype_raw,
                "issues": issues,
                "reason": "; ".join(issues),
            })
        else:
            if vtype_low == "independent variable":
                has_iv = True
            if vtype_low == "dependent variable":
                has_dv = True
                if not any(u in (meas + " " + scale).lower() for u in ("unmeasurable", "not measurable", "none")):
                    has_measurable_outcome = True

    # For qualitative/exploratory, DV may be an observable thematic/behavioral construct
    valid = len(invalid_vars) == 0 and (has_dv or is_qualitative)
    return {
        "valid": valid,
        "has_iv": has_iv,
        "has_dv": has_dv,
        "has_measurable_outcome": has_measurable_outcome,
        "invalid_variables": invalid_vars,
        "needs_researcher_input_count": needs_input_count,
    }


def detect_conflicting_hypotheses(hypotheses: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Detect logical contradictions between pairs of alternative/research hypotheses."""
    conflicts = []
    increase_terms = {"increase", "increases", "improve", "improves", "higher", "outperform", "outperforms", "faster", "positive"}
    decrease_terms = {"decrease", "decreases", "reduce", "reduces", "lower", "worse", "underperform", "slower", "negative"}

    for i in range(len(hypotheses)):
        h1 = hypotheses[i]
        stmt1 = str(h1.get("hypothesis_statement") or "").lower()
        t1 = _tokenize(stmt1)
        dir1_pos = bool(t1 & increase_terms)
        dir1_neg = bool(t1 & decrease_terms)
        core1 = t1 - increase_terms - decrease_terms

        for j in range(i + 1, len(hypotheses)):
            h2 = hypotheses[j]
            # Null vs its own Alternative are paired oppositions, not invalid conflicts
            if (
                h1.get("related_research_question", {}).get("question_id")
                and h1.get("related_research_question", {}).get("question_id") == h2.get("related_research_question", {}).get("question_id")
                and {"null hypothesis (h0)", "alternative hypothesis (h1)"} == {
                    str(h1.get("hypothesis_type") or "").lower(),
                    str(h2.get("hypothesis_type") or "").lower(),
                }
            ):
                continue

            stmt2 = str(h2.get("hypothesis_statement") or "").lower()
            t2 = _tokenize(stmt2)
            dir2_pos = bool(t2 & increase_terms)
            dir2_neg = bool(t2 & decrease_terms)
            core2 = t2 - increase_terms - decrease_terms

            shared_core = core1 & core2
            overlap_ratio = len(shared_core) / max(1, min(len(core1), len(core2))) if core1 and core2 else 0.0

            if overlap_ratio >= 0.55 and ((dir1_pos and dir2_neg) or (dir1_neg and dir2_pos)):
                conflicts.append({
                    "hypothesis_a_id": h1.get("hypothesis_id"),
                    "hypothesis_b_id": h2.get("hypothesis_id"),
                    "shared_concepts": sorted(list(shared_core))[:8],
                    "explanation": (
                        f"Hypotheses '{h1.get('hypothesis_id')}' and '{h2.get('hypothesis_id')}' predict opposite "
                        f"directions over overlapping constructs ({', '.join(sorted(list(shared_core))[:4])})."
                    ),
                })
    return conflicts


class HypothesisValidator:
    """Validates hypothesis quality, measurability, logical consistency, and suggests experiment mappings."""

    def __init__(self, api_url: str = QWEN_URL, model: str = QWEN_MODEL):
        self.api_url = api_url
        self.model = model

    def validate_hypothesis(
        self,
        hypothesis: dict[str, Any],
        manuscript: dict[str, Any],
        all_hypotheses: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Run comprehensive 9-point quality validation on a single hypothesis."""
        stmt = str(hypothesis.get("hypothesis_statement") or "").strip()
        h_type = str(hypothesis.get("hypothesis_type") or "Research hypothesis").strip()
        rationale = str(hypothesis.get("research_rationale") or "").strip()
        meas_approach = str(hypothesis.get("suggested_measurement_approach") or "").strip()
        testability_expl = str(hypothesis.get("testability_explanation") or "").strip()
        variables = hypothesis.get("variables_involved") or []
        pair = hypothesis.get("null_alternative_pair")

        methodology = str(manuscript.get("proposed_methodology") or "").strip()
        objectives = manuscript.get("research_objectives") or []
        refined_objs = (manuscript.get("refined_rq_objectives") or {}).get("research_objectives") or []
        gaps = manuscript.get("accepted_research_gaps") or manuscript.get("research_gaps") or []

        paper_type = str(manuscript.get("paper_type") or "").lower()
        is_qualitative = any(
            k in (paper_type + " " + methodology.lower())
            for k in ("qualitative", "exploratory", "conceptual", "phenomenolog", "review paper", "systematic literature")
        )

        # 1. Clarity & length
        word_count = len(stmt.split())
        has_vague = any(vp in stmt.lower() for vp in VAGUE_PHRASES)
        clarity_ok = word_count >= 7 and not has_vague

        # 2. Specificity
        stmt_tokens = _tokenize(stmt)
        specificity_ok = len(stmt_tokens) >= 4

        # 3. Falsifiability
        has_unfalsifiable = any(re.search(pat, stmt, flags=re.IGNORECASE) for pat in UNFALSIFIABLE_PATTERNS)
        falsifiability_ok = not has_unfalsifiable and len(stmt) > 15

        # 4. Measurability & Variable validation
        has_unmeasurable_phrase = any(
            re.search(pat, stmt + " " + meas_approach + " " + testability_expl, flags=re.IGNORECASE)
            for pat in UNMEASURABLE_PATTERNS
        )
        var_check = validate_variables(variables, is_qualitative=is_qualitative)
        measurability_ok = (
            not has_unmeasurable_phrase
            and (var_check["has_measurable_outcome"] or (is_qualitative and var_check["valid"]))
            and bool(meas_approach)
            and "cannot be measured" not in meas_approach.lower()
        )

        # 5. Testability & Method Availability
        method_available = bool(methodology) and len(methodology) >= 12
        # Check if statistical H0/H1 is mistakenly forced on purely conceptual/review design without empirical test
        not_testable_reason = None
        if not method_available:
            testability_ok = False
            not_testable_reason = "Proposed methodology is missing or too incomplete to empirically evaluate this hypothesis."
        elif "cannot be tested" in testability_expl.lower() or "not testable" in testability_expl.lower():
            testability_ok = False
            not_testable_reason = "Hypothesis is flagged as non-testable under the current research design."
        elif has_unmeasurable_phrase:
            testability_ok = False
            not_testable_reason = "Constructs referenced in the hypothesis lack an observable or measurable proxy."
        else:
            testability_ok = len(testability_expl) >= 10

        # 6. Alignment with Objectives
        all_obj_texts = [str(o) for o in objectives] + [str(ro.get("objective_text") or "") for ro in refined_objs if isinstance(ro, dict)]
        has_objectives = len([t for t in all_obj_texts if t.strip()]) > 0
        rel_obj = hypothesis.get("related_research_objective") or {}
        rel_obj_text = str(rel_obj.get("objective_text") or "") if isinstance(rel_obj, dict) else str(rel_obj)
        alignment_obj_ok = has_objectives and bool(rel_obj_text.strip() or any(stmt_tokens & _tokenize(ot) for ot in all_obj_texts))

        # 7. Alignment with Accepted Gaps
        has_gaps = len(gaps) > 0 or bool((manuscript.get("research_gap") or "").strip())
        rel_gap = hypothesis.get("related_research_gap") or {}
        rel_gap_id = rel_gap.get("gap_id") if isinstance(rel_gap, dict) else None
        rel_gap_title = rel_gap.get("gap_title") if isinstance(rel_gap, dict) else str(rel_gap)
        alignment_gap_ok = has_gaps and bool(rel_gap_id or rel_gap_title)

        # 8. Logical Consistency (H0 vs H1 + cross-hypothesis conflicts)
        pair_ok = True
        pair_issue = None
        if isinstance(pair, dict) and (pair.get("h0_statement") or pair.get("h1_statement")):
            h0_s = str(pair.get("h0_statement") or "").strip()
            h1_s = str(pair.get("h1_statement") or "").strip()
            if not h0_s or not h1_s:
                pair_ok = False
                pair_issue = "Both H0 and H1 statements must be populated when paired."
            elif h0_s.lower() == h1_s.lower():
                pair_ok = False
                pair_issue = "Null hypothesis (H0) and Alternative hypothesis (H1) are identical and not mutually exclusive."

        conflicts = []
        if all_hypotheses:
            all_conflicts = detect_conflicting_hypotheses(all_hypotheses)
            hid = hypothesis.get("hypothesis_id")
            conflicts = [c for c in all_conflicts if c["hypothesis_a_id"] == hid or c["hypothesis_b_id"] == hid]

        logical_consistency_ok = pair_ok and len(conflicts) == 0

        criteria = {
            "clarity": clarity_ok,
            "specificity": specificity_ok,
            "testability": testability_ok,
            "falsifiability": falsifiability_ok,
            "measurability": measurability_ok,
            "alignment_with_objectives": alignment_obj_ok,
            "alignment_with_gaps": alignment_gap_ok,
            "logical_consistency": logical_consistency_ok,
            "method_availability": method_available,
        }

        reasons = []
        if not clarity_ok:
            reasons.append("Hypothesis statement is too brief or contains vague phrasing.")
        if not specificity_ok:
            reasons.append("Hypothesis lacks specific technical constructs or directional/comparative scope.")
        if not falsifiability_ok:
            reasons.append("Hypothesis contains unfalsifiable or absolutist phrasing.")
        if var_check["invalid_variables"]:
            bad = "; ".join(f"{iv['variable_name']}: {iv['reason']}" for iv in var_check["invalid_variables"][:3])
            reasons.append(f"Invalid or incomplete variable definitions ({bad}).")
        if not measurability_ok:
            reasons.append("Lacks a measurable dependent variable or concrete measurement approach.")
        if not alignment_obj_ok:
            reasons.append("Missing alignment with defined research objectives.")
        if not alignment_gap_ok:
            reasons.append("Missing linkage to an accepted or grounded research gap.")
        if pair_issue:
            reasons.append(pair_issue)
        if conflicts:
            reasons.append(conflicts[0]["explanation"])
        if not_testable_reason:
            reasons.append(not_testable_reason)

        # Determine exact validation status
        if not has_gaps or not has_objectives or not stmt:
            status = "Insufficient information"
        elif not testability_ok or not method_available:
            status = "Not testable with the proposed methodology"
        elif all(criteria.values()) and var_check["valid"]:
            status = "Valid candidate"
        else:
            status = "Needs refinement"

        if not reasons:
            reasons.append("Hypothesis satisfies clarity, specificity, falsifiability, measurability, and gap/objective alignment criteria.")

        return {
            "validation_status": status,
            "passed": status == "Valid candidate",
            "criteria_checks": criteria,
            "variable_validation": var_check,
            "conflicting_hypotheses": conflicts,
            "reasons": reasons,
            "explanation": " ".join(reasons),
            "proof_disclaimer": (
                "Literature rationale and passing quality validation indicate testability only; "
                "this is NOT empirical proof that the hypothesis is true."
            ),
        }

    def generate_experiment_mapping(
        self,
        hypothesis: dict[str, Any],
        manuscript: dict[str, Any],
    ) -> dict[str, Any]:
        """Recommend an experiment/validation blueprint for a hypothesis (recommendations only)."""
        stmt = str(hypothesis.get("hypothesis_statement") or "").strip()
        methodology = str(manuscript.get("proposed_methodology") or "Proposed research methodology").strip()
        dataset_info = str(manuscript.get("dataset_info") or "").strip()
        paper_type = str(manuscript.get("paper_type") or "").lower()

        variables = hypothesis.get("variables_involved") or []
        ivs = [v.get("variable_name") for v in variables if "independent" in str(v.get("variable_type", "")).lower() and v.get("variable_name")]
        dvs = [v.get("variable_name") for v in variables if "dependent" in str(v.get("variable_type", "")).lower() and v.get("variable_name")]
        ctrls = [v.get("variable_name") for v in variables if "control" in str(v.get("variable_type", "")).lower() and v.get("variable_name")]

        is_qualitative = any(
            k in (paper_type + " " + methodology.lower())
            for k in ("qualitative", "exploratory", "conceptual", "phenomenolog", "review paper", "systematic literature")
        )

        prompt = f"""You are the Experimental Design Advisor for ResearchMind.
Design a concrete, realistic evaluation recommendation for this proposed hypothesis WITHOUT inventing any results.

HYPOTHESIS: {stmt}
TYPE: {hypothesis.get('hypothesis_type')}
VARIABLES: {json.dumps(variables)}
PROPOSED METHODOLOGY: {methodology}
DATASET INFO: {dataset_info or 'Not yet specified by researcher (mark Needs Researcher Input)'}
QUALITATIVE/EXPLORATORY MODE: {is_qualitative}

Return ONLY valid JSON:
{{
  "experiment_procedure": "Step-by-step protocol to evaluate the hypothesis",
  "independent_variables": ["..."],
  "dependent_variables": ["..."],
  "control_conditions": ["Baseline or control group conditions"],
  "evaluation_metrics": ["Recommended metrics appropriate for the DVs"],
  "data_requirements": "Dataset / sample requirements (explicitly flag researcher input needed if dataset_info is missing)",
  "statistical_tests": ["Appropriate statistical tests (or ['Not applicable — qualitative analytical framework'] if qualitative)"],
  "evidence_needed": "Observable empirical or analytical evidence required before researcher can accept/reject hypothesis"
}}"""

        try:
            resp = requests.post(
                self.api_url,
                json={
                    "model": self.model,
                    "messages": [
                        {"role": "system", "content": "You design rigorous scientific evaluation protocols. Return valid JSON only. Never invent empirical results."},
                        {"role": "user", "content": prompt},
                    ],
                    "temperature": 0.15,
                    "max_tokens": 1200,
                },
                timeout=TIMEOUT_SECONDS,
            )
            resp.raise_for_status()
            parsed = GapAnalyzer._parse_json(resp.json()["choices"][0]["message"]["content"])
            if isinstance(parsed, dict) and parsed.get("experiment_procedure"):
                parsed["status"] = "recommendation"
                parsed["is_recommendation_only"] = True
                parsed["actual_results_available"] = False
                parsed["recommendation_notice"] = (
                    "Recommended evaluation protocol only. No experiments have been executed or verified as accepted/rejected."
                )
                return parsed
        except Exception as exc:
            print(f"[HypothesisValidator] LLM experiment mapping unavailable ({exc}); using deterministic blueprint.", file=sys.stderr)

        # Deterministic safe fallback grounded strictly in manuscript profile and defined variables
        data_req = dataset_info if dataset_info else "Needs Researcher Input: specify benchmark datasets, cohort size, and split protocol."
        if is_qualitative:
            stat_tests = ["Not applicable (qualitative / exploratory thematic or comparative synthesis)"]
            metrics = ["Thematic saturation", "Analytical construct consistency", "Qualitative triangulation checks"]
        else:
            stat_tests = [
                "Paired t-test or Wilcoxon signed-rank test (for baseline vs. proposed architecture across folds)",
                "Bootstrap 95% confidence intervals (statistical significance alpha = 0.05)",
            ]
            metrics = [f"Measured scale of {dv}" for dv in dvs] if dvs else ["Needs Researcher Input: primary task evaluation metrics"]

        return {
            "status": "recommendation",
            "is_recommendation_only": True,
            "actual_results_available": False,
            "experiment_procedure": (
                f"Evaluate {methodology} under controlled settings comparing against established baseline conditions "
                f"to test: {stmt}"
            ),
            "independent_variables": ivs or ["Needs Researcher Input: Independent factor/architecture configuration"],
            "dependent_variables": dvs or ["Needs Researcher Input: Dependent outcome variable"],
            "control_conditions": ctrls or ["Fixed dataset split, random seed, and compute budget across baseline vs. proposed setup"],
            "evaluation_metrics": metrics,
            "data_requirements": data_req,
            "statistical_tests": stat_tests,
            "evidence_needed": "Controlled empirical measurements across baseline and proposed conditions demonstrating reproducible differences.",
            "recommendation_notice": (
                "Recommended evaluation protocol only. No experiments have been executed or verified as accepted/rejected."
            ),
        }
