"""Context-Aware Section Synthesis & Academic Writing Engine (Step 6).

Connects approved Steps 1–5 records (Gaps, Contributions, Hypotheses,
Experiment Designs, Actual Recorded Results) into section generation,
builds claim-to-evidence provenance traces, enforces strict non-fabrication
on Results sections, and provides number-preserving academic polishing and
paragraph-level regeneration.
"""

from __future__ import annotations

import json
import re
from typing import Any

RESULTS_PENDING_BANNER = "Results pending — no verified experimental results available."


def extract_actual_results_records(manuscript: dict[str, Any]) -> list[dict[str, Any]]:
    """Collect ONLY genuine executed/researcher-recorded experimental results from Step 5 or profile."""
    records: list[dict[str, Any]] = []

    res_list = (manuscript.get("experiment_results") or []) + (
        manuscript.get("experimental_results")
        if isinstance(manuscript.get("experimental_results"), list)
        else []
    )
    for r in res_list:
        if isinstance(r, dict) and r.get("metrics"):
            records.append({
                "source": r.get("result_origin") or "researcher_recorded",
                "result_id": r.get("result_id"),
                "experiment_id": r.get("experiment_id"),
                "dataset_version": r.get("dataset_version"),
                "model_version": r.get("model_version"),
                "random_seed": r.get("random_seed"),
                "metrics": r.get("metrics"),
                "notes": r.get("notes") or "",
                "recorded_at": r.get("recorded_at"),
            })

    for ex in manuscript.get("experiment_executions") or []:
        if isinstance(ex, dict) and ex.get("actual_results"):
            records.append({
                "source": ex.get("result_origin") or "executed_runner",
                "execution_id": ex.get("execution_id"),
                "experiment_id": ex.get("experiment_id"),
                "dataset_version": ex.get("dataset_version"),
                "model_version": ex.get("model_version"),
                "random_seed": ex.get("random_seed"),
                "metrics": ex.get("actual_results"),
                "recorded_at": ex.get("execution_timestamp"),
            })

    raw_prof_results = str(manuscript.get("experimental_results") or "").strip()
    if raw_prof_results and not records:
        records.append({
            "source": "researcher_manuscript_profile",
            "metrics_text": raw_prof_results,
        })

    return records


def build_section_context_pack(manuscript: dict[str, Any], clean_section_title: str) -> dict[str, Any]:
    """Build section-specific grounded context strictly from approved Steps 1–5 records."""
    accepted_gaps = manuscript.get("accepted_research_gaps") or [
        g for g in (manuscript.get("research_gaps") or []) if g.get("decision") == "accepted"
    ]
    accepted_contribs = manuscript.get("accepted_contributions") or [
        c for c in (manuscript.get("candidate_contributions") or []) if c.get("decision") == "accepted"
    ]
    approved_hyps = manuscript.get("accepted_hypotheses") or [
        h for h in (manuscript.get("hypotheses") or []) if h.get("approval_status") == "accepted"
    ]
    all_exps = manuscript.get("experiment_designs") or []
    approved_exps = [e for e in all_exps if e.get("approval_status") == "approved"]
    target_exps = approved_exps if approved_exps else all_exps
    actual_results = extract_actual_results_records(manuscript)
    has_actual_results = len(actual_results) > 0

    rqs = (manuscript.get("refined_rq_objectives") or {}).get("research_questions") or manuscript.get("research_questions") or []
    objs = (manuscript.get("refined_rq_objectives") or {}).get("research_objectives") or manuscript.get("research_objectives") or []

    blocks: list[str] = []
    used_sources: list[str] = []

    if any(k in clean_section_title for k in ("introduction", "problem statement", "abstract")):
        blocks.append(f"PROBLEM STATEMENT: {manuscript.get('problem_statement') or 'Not specified'}")
        blocks.append(f"RESEARCH OBJECTIVES: {json.dumps(objs, ensure_ascii=False)}")
        blocks.append(f"RESEARCH QUESTIONS: {json.dumps(rqs, ensure_ascii=False)}")
        used_sources.extend(["problem_statement", "research_objectives", "research_questions"])

    if "gap" in clean_section_title:
        gap_lines = [
            f"- [{g.get('gap_id')}] {g.get('title')}: {g.get('explanation', '')}"
            for g in accepted_gaps
        ]
        blocks.append(
            "RESEARCHER-APPROVED GAPS (STEP 3):\n"
            + ("\n".join(gap_lines) if gap_lines else f"Profile Gap: {manuscript.get('research_gap') or 'None approved yet — require researcher input.'}")
        )
        used_sources.append("accepted_research_gaps")

    if "contribution" in clean_section_title or "introduction" in clean_section_title:
        c_lines = [
            f"- [{c.get('contribution_id')}] {c.get('contribution_statement')}"
            for c in accepted_contribs
        ]
        blocks.append(
            "RESEARCHER-APPROVED CONTRIBUTIONS (STEP 3):\n"
            + ("\n".join(c_lines) if c_lines else f"Expected: {json.dumps(manuscript.get('expected_contributions') or [])}")
        )
        used_sources.append("accepted_contributions")

    if "hypothes" in clean_section_title or "method" in clean_section_title or "experimental setup" in clean_section_title:
        h_lines = [
            f"- [{h.get('hypothesis_id')} | {h.get('hypothesis_type')}] {h.get('hypothesis_statement')}"
            for h in approved_hyps
        ]
        blocks.append(
            "APPROVED HYPOTHESES (STEP 4):\n"
            + ("\n".join(h_lines) if h_lines else "No researcher-approved hypotheses recorded yet.")
        )
        used_sources.append("approved_hypotheses")

    if any(k in clean_section_title for k in ("method", "experimental setup", "proposed technique", "empirical evaluation", "protocol")):
        if target_exps:
            exp_summaries = []
            for e in target_exps[:3]:
                cfg = e.get("experimental_configuration") or {}
                exp_summaries.append({
                    "experiment_id": e.get("experiment_id"),
                    "experiment_title": e.get("experiment_title"),
                    "approval_status": e.get("approval_status"),
                    "experimental_approach": e.get("experimental_approach"),
                    "selected_datasets": e.get("selected_datasets") or [d.get("dataset_name") for d in (e.get("dataset_recommendations") or [])[:3]],
                    "selected_models": e.get("selected_models") or [m.get("name") for m in (e.get("model_recommendations") or [])[:3]],
                    "independent_variables": [v.get("variable_name") for v in (e.get("independent_variables") or [])],
                    "dependent_variables": [v.get("variable_name") for v in (e.get("dependent_variables") or [])],
                    "control_variables": [v.get("variable_name") for v in (e.get("control_variables") or [])],
                    "evaluation_metrics": [m.get("metric_name") for m in (e.get("evaluation_metrics") or [])[:5]],
                    "validation_strategy": cfg.get("validation_strategy"),
                    "random_seeds": cfg.get("random_seeds"),
                    "statistical_plan": (e.get("statistical_analysis_plan") or {}).get("hypothesis_tests", []),
                })
            blocks.append("APPROVED EXPERIMENT DESIGNS & CONFIGURATIONS (STEP 5):\n" + json.dumps(exp_summaries, ensure_ascii=False))
            used_sources.append("experiment_designs")

    if any(k in clean_section_title for k in ("result", "discussion", "conclusion", "abstract", "limitation")):
        if has_actual_results:
            blocks.append("ACTUAL VERIFIED EXPERIMENTAL RESULTS ONLY:\n" + json.dumps(actual_results, ensure_ascii=False))
        else:
            blocks.append(f"EXPERIMENTAL RESULTS STATUS: {RESULTS_PENDING_BANNER} Do NOT fabricate metrics, scores, or p-values.")
        used_sources.append("actual_experimental_results")

    return {
        "context_text": "\n\n".join(blocks),
        "used_sources": used_sources,
        "has_actual_results": has_actual_results,
        "actual_results": actual_results,
        "approved_hypotheses_count": len(approved_hyps),
        "approved_gaps_count": len(accepted_gaps),
        "approved_experiments_count": len(approved_exps),
    }


def build_claim_evidence_provenance(
    content: str,
    evidence_items: list[dict[str, Any]],
    citation_manager: Any,
) -> list[dict[str, Any]]:
    """Build explicit claim-to-evidence provenance records for factual/cited statements in content."""
    ev_by_idx = {int(e["citation_index"]): e for e in evidence_items if e.get("citation_index")}
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", content or "") if len(s.strip()) > 20]
    provenance: list[dict[str, Any]] = []

    for s_idx, sent in enumerate(sentences, start=1):
        cited = [int(n) for n in re.findall(r"\[(\d+)\]", sent)]
        has_empirical_marker = bool(re.search(r"\b(?:prior|studies|show|demonstrate|outperform|et al\.|percent|%|\d+\.\d+)\b", sent, re.I))
        if not cited and not has_empirical_marker:
            continue

        if not cited:
            provenance.append({
                "statement_index": s_idx,
                "statement_text": sent,
                "citation_identifier": None,
                "source_paper_id": None,
                "evidence_id": None,
                "doi": None,
                "page_or_section": None,
                "supporting_passage": None,
                "claim_to_evidence_relationship": "requires_researcher_evidence",
                "requires_additional_sources": True,
            })
            continue

        for c_num in cited:
            ev = ev_by_idx.get(c_num)
            src = citation_manager.get_by_index(c_num) if citation_manager else None
            provenance.append({
                "statement_index": s_idx,
                "statement_text": sent,
                "citation_identifier": f"[{c_num}]",
                "source_paper_id": (ev or src or {}).get("source_paper_id") or (ev or src or {}).get("document_id"),
                "evidence_id": (ev or {}).get("evidence_id"),
                "doi": (ev or src or {}).get("doi"),
                "page_or_section": (ev or {}).get("page_or_section"),
                "supporting_passage": (ev or {}).get("supporting_passage") or (ev or {}).get("snippet"),
                "claim_to_evidence_relationship": "supported_by_retrieved_evidence" if ev else ("linked_registered_citation_no_passage" if src else "unregistered_citation_error"),
                "requires_additional_sources": ev is None,
            })

    return provenance


class AcademicWritingEngine:
    """Provides scholarly prose improvement and individual paragraph regeneration safely."""

    @staticmethod
    def _extract_numeric_tokens(text: str) -> list[str]:
        return re.findall(r"(?<!\[)\b\d+(?:\.\d+)?%?\b(?!\])", text or "")

    @classmethod
    def check_numeric_preservation(cls, original_text: str, revised_text: str) -> dict[str, Any]:
        """Verify that academic polishing did not silently invent or mutate numeric results."""
        orig_nums = set(cls._extract_numeric_tokens(original_text))
        new_nums = set(cls._extract_numeric_tokens(revised_text))
        added_nums = sorted(list(new_nums - orig_nums))
        removed_nums = sorted(list(orig_nums - new_nums))
        return {
            "preserved": len(added_nums) == 0 and len(removed_nums) == 0,
            "added_numbers": added_nums,
            "removed_numbers": removed_nums,
        }

    @staticmethod
    def split_paragraphs(content: str) -> list[str]:
        """Split markdown section into editable paragraphs preserving order."""
        return [p.strip() for p in re.split(r"\n\s*\n", (content or "").strip()) if p.strip()]

    @staticmethod
    def replace_paragraph(content: str, paragraph_index: int, new_paragraph: str) -> str:
        """Replace a single paragraph cleanly by 0-based index without touching sibling paragraphs."""
        paras = AcademicWritingEngine.split_paragraphs(content)
        if paragraph_index < 0 or paragraph_index >= len(paras):
            raise IndexError(f"paragraph_index {paragraph_index} out of range (0..{max(0, len(paras)-1)}).")
        paras[paragraph_index] = new_paragraph.strip()
        return "\n\n".join(paras)
