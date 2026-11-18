"""Research Contribution Generator & RQ/Objective Refiner (Step 3).

Generates candidate research contributions and refines research questions, objectives,
scope, assumptions, and methodological directions grounded in potential gaps,
verified literature, and proposed methodology. Requires explicit researcher approval
before promoting contributions to accepted manuscript status.
"""

from __future__ import annotations

import json
import re
import uuid
from datetime import datetime, timezone
from typing import Any

import requests

from backend.agents.gap_analyzer import GapAnalyzer
from backend.manuscript.citation_manager import CitationManager
from backend.manuscript.gap_analysis_service import ManuscriptLiteratureContext

QWEN_URL = "http://127.0.0.1:8100/v1/chat/completions"
QWEN_MODEL = "qwen-research"
TIMEOUT_SECONDS = 120
MAX_OUTPUT_TOKENS = 3500

PREMATURE_CLAIM_PATTERNS = [
    (r"\bwe (?:proved|demonstrated|established|confirmed) that\b", "we propose to investigate whether"),
    (r"\bachieved superior accuracy\b", "aims to evaluate potential accuracy improvements"),
    (r"\boutperforms all baselines\b", "is designed to be benchmarked against baseline models"),
]


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _sanitize_unconducted_framing(text: str, experimental_status: str) -> str:
    """Prevent claiming a contribution is already empirically demonstrated when experiments are unconducted."""
    out = (text or "").strip()
    if (experimental_status or "planned").lower() != "completed":
        for pat, repl in PREMATURE_CLAIM_PATTERNS:
            out = re.sub(pat, repl, out, flags=re.IGNORECASE)
    return out


class ContributionGenerator:
    """Generates candidate contributions and maintains linked RQ/Objective/Gap/Contribution traces."""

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
                "temperature": 0.2,
                "max_tokens": MAX_OUTPUT_TOKENS,
            },
            timeout=TIMEOUT_SECONDS,
        )
        resp.raise_for_status()
        raw = resp.json()["choices"][0]["message"]["content"]
        parsed = GapAnalyzer._parse_json(raw)
        if not isinstance(parsed, dict) or parsed.get("summary") == "Parsing error occurred while processing model output.":
            raise ValueError("LLM returned invalid JSON for contribution generation.")
        return parsed

    def generate_contributions_and_refinements(
        self,
        manuscript: dict[str, Any],
        citation_manager: CitationManager | None = None,
        context_override: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Generate candidate contributions and linked research questions/objectives."""
        manuscript_id = manuscript.get("manuscript_id") or ""
        exp_status = (manuscript.get("experimental_status") or "planned").lower()
        now = _now_iso()

        # Gather gaps (prioritizing researcher-accepted gaps; fallback to pending grounded gaps)
        all_gaps = manuscript.get("research_gaps") or manuscript.get("gap_analysis_report", {}).get("gaps") or []
        accepted_gaps = [g for g in all_gaps if g.get("decision") == "accepted"]
        pending_grounded_gaps = [
            g for g in all_gaps
            if g.get("decision") != "rejected" and g.get("evidence_coverage") != "insufficient"
        ]
        target_gaps = accepted_gaps if accepted_gaps else pending_grounded_gaps

        if not target_gaps and not all_gaps:
            return {
                "status": "no_gaps_available",
                "manuscript_id": manuscript_id,
                "llm_status": "not_run",
                "message": "Run Research Gap Analysis first before generating contributions.",
                "contributions": [],
                "refined_rq_objectives": {},
                "generated_at": now,
            }

        if not target_gaps:
            return {
                "status": "no_valid_gaps",
                "manuscript_id": manuscript_id,
                "llm_status": "not_run",
                "message": "All identified gaps were rejected or lacked sufficient evidence. Accept or regenerate grounded gaps first.",
                "contributions": [],
                "refined_rq_objectives": {},
                "generated_at": now,
            }

        # Gather verified literature context (or reuse stored supporting literature)
        stored_lit = manuscript.get("gap_analysis_report", {}).get("supporting_literature") or []
        if context_override is not None:
            ctx = context_override
        elif stored_lit:
            ctx = {
                "papers": stored_lit,
                "evidence_passages": manuscript.get("gap_analysis_report", {}).get("evidence_passages", []),
                "retrieval_status": "cached_from_gap_analysis",
            }
        else:
            ctx = self.literature_context.gather(manuscript, citation_manager=citation_manager, candidate_k=20, final_k=6)

        if ctx.get("retrieval_status") == "failed":
            return {
                "status": "retrieval_failed",
                "manuscript_id": manuscript_id,
                "llm_status": "not_run",
                "message": f"Literature retrieval failed ({ctx.get('retrieval_error')}); contributions cannot be grounded safely.",
                "contributions": [],
                "refined_rq_objectives": {},
                "generated_at": now,
            }

        papers = ctx.get("papers", [])
        gap_blocks = []
        for g in target_gaps[:8]:
            sup_titles = [sp.get("title") for sp in g.get("supporting_papers", []) if sp.get("title")]
            gap_blocks.append(
                f"Gap ID: {g.get('gap_id')} | Decision: {g.get('decision', 'pending')} | Category: {g.get('category')}\n"
                f"  Title: {g.get('title')}\n"
                f"  Explanation: {g.get('explanation')}\n"
                f"  Supporting Papers: {', '.join(sup_titles) or 'See evidence passages'}\n"
                f"  Opportunity: {g.get('potential_research_opportunity')}"
            )

        lit_blocks = [
            f"[{i}] {p.get('title')} (DOI: {p.get('doi') or 'Missing'}, Methods: {'; '.join(p.get('methods', [])[:3])})"
            for i, p in enumerate(papers[:10], start=1)
        ]

        novelty_summary = manuscript.get("novelty_report", {}).get("summary") or "Not yet assessed."

        system_prompt = (
            "You are the Academic Contribution & Research Design Advisor for ResearchMind. "
            "Propose candidate research contributions strictly anchored in the supplied gaps, "
            "problem statement, and proposed methodology. "
            "CRITICAL INTEGRITY RULE: NEVER invent experimental numbers (accuracy, F1, AUC) or claim a contribution "
            "has already been demonstrated when experimental status is uncompleted. Specify exact validation required. "
            "Output valid JSON only."
        )

        user_prompt = f"""MANUSCRIPT PROFILE:
- Title: {manuscript.get('title')}
- Problem Statement: {manuscript.get('problem_statement')}
- Current Research Objectives: {manuscript.get('research_objectives')}
- Current Research Questions: {manuscript.get('research_questions')}
- Proposed Methodology: {manuscript.get('proposed_methodology')}
- Dataset Info: {manuscript.get('dataset_info')}
- Experimental Status: {exp_status}
- Actual Experimental Results: {manuscript.get('experimental_results') or 'None (pending validation)'}
- Novelty Context: {novelty_summary}

TARGET RESEARCH GAPS:
{chr(10).join(gap_blocks)}

VERIFIED LITERATURE CONTEXT:
{chr(10).join(lit_blocks)}

Return ONLY valid JSON:
{{
  "contributions": [
    {{
      "contribution_statement": "Clear statement of proposed contribution (no fabricated results)",
      "explanation": "Why this addresses the research problem and gap",
      "related_gap_id": "exact gap_id from TARGET RESEARCH GAPS",
      "supporting_paper_indices": [1],
      "difference_from_existing_work": "Specific methodological or evaluation distinction relative to [1]",
      "validation_required": "Exact experiments, baselines, ablations, and metrics needed to validate this contribution"
    }}
  ],
  "refined_research_questions": [
    {{
      "question_text": "Refined testable research question",
      "related_gap_id": "gap_id",
      "related_contribution_index": 0,
      "rationale": "How answering this question resolves the gap"
    }}
  ],
  "refined_research_objectives": [
    {{
      "objective_text": "Measurable research objective",
      "related_gap_id": "gap_id",
      "related_contribution_index": 0,
      "success_criteria": "Concrete technical criterion"
    }}
  ],
  "research_scope": "Clear statement of scope boundaries (datasets, architectures, tasks)",
  "research_assumptions": ["Explicit technical or empirical assumption"],
  "methodological_directions": [
    {{
      "direction": "Actionable methodological direction",
      "target_gap_id": "gap_id",
      "validation_strategy": "Protocol to test this direction"
    }}
  ]
}}"""

        try:
            llm_res = self._call_llm(system_prompt, user_prompt)
            raw_contribs = llm_res.get("contributions", [])
            if not isinstance(raw_contribs, list):
                raw_contribs = []
        except Exception as exc:
            return {
                "status": "llm_failed",
                "manuscript_id": manuscript_id,
                "llm_status": "failed",
                "llm_error": str(exc),
                "message": f"Contribution generation failed due to LLM service error: {exc}",
                "contributions": [],
                "refined_rq_objectives": {},
                "generated_at": now,
            }

        gaps_by_id = {g.get("gap_id"): g for g in target_gaps if g.get("gap_id")}
        default_gap = target_gaps[0]

        contributions: list[dict[str, Any]] = []
        for idx, rc in enumerate(raw_contribs):
            if not isinstance(rc, dict):
                continue
            stmt = _sanitize_unconducted_framing(rc.get("contribution_statement", ""), exp_status)
            expl = _sanitize_unconducted_framing(rc.get("explanation", ""), exp_status)
            if not stmt:
                continue

            req_gid = rc.get("related_gap_id")
            matched_gap = gaps_by_id.get(req_gid) or default_gap

            sup_ev: list[dict[str, Any]] = []
            for pi in (rc.get("supporting_paper_indices") or []):
                try:
                    p_idx = int(pi)
                    if 1 <= p_idx <= len(papers):
                        p_obj = papers[p_idx - 1]
                        sup_ev.append({
                            "document_id": p_obj.get("document_id"),
                            "title": p_obj.get("title"),
                            "doi": p_obj.get("doi"),
                            "chunk_id": (p_obj.get("chunk_ids") or [None])[0],
                            "excerpt": ((p_obj.get("passages") or [{}])[0].get("excerpt")
                                        or (p_obj.get("passages") or [{}])[0].get("text") or "")[:300],
                        })
                except (TypeError, ValueError):
                    continue

            # Fall back to gap's supporting papers if indices omitted
            if not sup_ev:
                for sp in matched_gap.get("supporting_papers", [])[:2]:
                    sup_ev.append({
                        "document_id": sp.get("document_id"),
                        "title": sp.get("title"),
                        "doi": sp.get("doi"),
                        "chunk_id": None,
                        "excerpt": "",
                    })

            contrib_id = f"contrib_{uuid.uuid4().hex[:8]}"
            contributions.append({
                "contribution_id": contrib_id,
                "contribution_statement": stmt,
                "explanation": expl,
                "related_research_gap": {
                    "gap_id": matched_gap.get("gap_id"),
                    "gap_title": matched_gap.get("title"),
                    "gap_decision": matched_gap.get("decision", "pending"),
                },
                "supporting_evidence": sup_ev,
                "difference_from_existing_work": (rc.get("difference_from_existing_work") or "").strip(),
                "validation_required": (
                    rc.get("validation_required")
                    or "Requires empirical ablation study and baseline comparison."
                ).strip(),
                "decision": "pending",  # Requires explicit researcher acceptance
                "edited": False,
                "original_statement": stmt,
                "decision_note": "",
                "decided_at": None,
                "decided_by": None,
            })

        # Link Research Objectives first
        raw_objs = llm_res.get("refined_research_objectives") or []
        refined_objectives: list[dict[str, Any]] = []
        for idx, ro in enumerate(raw_objs if isinstance(raw_objs, list) else []):
            if not isinstance(ro, dict) or not ro.get("objective_text"):
                continue
            c_idx = ro.get("related_contribution_index", 0)
            c_obj = contributions[c_idx] if isinstance(c_idx, int) and 0 <= c_idx < len(contributions) else (contributions[0] if contributions else None)
            gid = ro.get("related_gap_id") if ro.get("related_gap_id") in gaps_by_id else (c_obj["related_research_gap"]["gap_id"] if c_obj else default_gap.get("gap_id"))
            refined_objectives.append({
                "objective_id": f"obj_{uuid.uuid4().hex[:6]}",
                "objective_text": str(ro["objective_text"]).strip(),
                "related_gap_id": gid,
                "related_contribution_id": c_obj["contribution_id"] if c_obj else None,
                "success_criteria": str(ro.get("success_criteria") or "").strip(),
            })

        # Link Research Questions -> Objectives -> Gaps -> Contributions
        raw_rqs = llm_res.get("refined_research_questions") or []
        refined_questions: list[dict[str, Any]] = []
        for idx, rq in enumerate(raw_rqs if isinstance(raw_rqs, list) else []):
            if not isinstance(rq, dict) or not rq.get("question_text"):
                continue
            c_idx = rq.get("related_contribution_index", 0)
            c_obj = contributions[c_idx] if isinstance(c_idx, int) and 0 <= c_idx < len(contributions) else (contributions[0] if contributions else None)
            gid = rq.get("related_gap_id") if rq.get("related_gap_id") in gaps_by_id else (c_obj["related_research_gap"]["gap_id"] if c_obj else default_gap.get("gap_id"))
            matching_obj = next((o for o in refined_objectives if o["related_gap_id"] == gid), refined_objectives[0] if refined_objectives else None)
            refined_questions.append({
                "question_id": f"rq_{uuid.uuid4().hex[:6]}",
                "question_text": str(rq["question_text"]).strip(),
                "related_objective_id": matching_obj["objective_id"] if matching_obj else None,
                "related_gap_id": gid,
                "related_contribution_id": c_obj["contribution_id"] if c_obj else None,
                "rationale": str(rq.get("rationale") or "").strip(),
            })

        refined_rq_objectives = {
            "research_questions": refined_questions,
            "research_objectives": refined_objectives,
            "research_scope": str(llm_res.get("research_scope") or "").strip(),
            "research_assumptions": [
                str(a).strip() for a in (llm_res.get("research_assumptions") or []) if a
            ] if isinstance(llm_res.get("research_assumptions"), list) else [],
            "methodological_directions": [
                d for d in (llm_res.get("methodological_directions") or []) if isinstance(d, dict)
            ] if isinstance(llm_res.get("methodological_directions"), list) else [],
            "generated_at": now,
        }

        return {
            "status": "success",
            "manuscript_id": manuscript_id,
            "llm_status": "success",
            "used_accepted_gaps_only": bool(accepted_gaps),
            "contributions": contributions,
            "refined_rq_objectives": refined_rq_objectives,
            "generated_at": now,
        }

    @staticmethod
    def apply_gap_decision(
        manuscript: dict[str, Any],
        gap_id: str,
        decision: str,
        note: str = "",
        decided_by: str = "researcher",
    ) -> dict[str, Any]:
        """Record researcher accept/reject/pending decision on a potential research gap."""
        dec = (decision or "").strip().lower()
        if dec not in ("accepted", "rejected", "pending"):
            raise ValueError(f"Invalid gap decision '{decision}'. Must be accepted, rejected, or pending.")

        gaps = manuscript.get("research_gaps") or []
        target = next((g for g in gaps if g.get("gap_id") == gap_id), None)
        if not target:
            raise ValueError(f"Research gap '{gap_id}' not found in manuscript.")

        now = _now_iso()
        target["decision"] = dec
        target["decision_note"] = note
        target["decided_at"] = now
        target["decided_by"] = decided_by

        # Keep gap_analysis_report synced if present
        report_gaps = manuscript.get("gap_analysis_report", {}).get("gaps")
        if isinstance(report_gaps, list):
            for rg in report_gaps:
                if rg.get("gap_id") == gap_id:
                    rg.update({
                        "decision": dec,
                        "decision_note": note,
                        "decided_at": now,
                        "decided_by": decided_by,
                    })

        # Update accepted_research_gaps summary list strictly from accepted gaps
        manuscript["accepted_research_gaps"] = [
            {
                "gap_id": g["gap_id"],
                "title": g["title"],
                "category": g.get("category"),
                "explanation": g.get("explanation"),
            }
            for g in gaps
            if g.get("decision") == "accepted"
        ]
        return target

    @staticmethod
    def apply_contribution_decision(
        manuscript: dict[str, Any],
        contribution_id: str,
        decision: str,
        edited_statement: str | None = None,
        edited_explanation: str | None = None,
        note: str = "",
        decided_by: str = "researcher",
    ) -> dict[str, Any]:
        """Record researcher accept/reject/edit decision and sync accepted manuscript contributions."""
        dec = (decision or "").strip().lower()
        if dec not in ("accepted", "rejected", "pending"):
            raise ValueError(f"Invalid contribution decision '{decision}'. Must be accepted, rejected, or pending.")

        contribs = manuscript.get("candidate_contributions") or []
        target = next((c for c in contribs if c.get("contribution_id") == contribution_id), None)
        if not target:
            raise ValueError(f"Contribution '{contribution_id}' not found in manuscript.")

        exp_status = (manuscript.get("experimental_status") or "planned").lower()
        now = _now_iso()

        if edited_statement is not None and edited_statement.strip():
            clean_stmt = _sanitize_unconducted_framing(edited_statement.strip(), exp_status)
            if clean_stmt != target.get("contribution_statement"):
                target["contribution_statement"] = clean_stmt
                target["edited"] = True
                target["edited_at"] = now

        if edited_explanation is not None and edited_explanation.strip():
            clean_expl = _sanitize_unconducted_framing(edited_explanation.strip(), exp_status)
            if clean_expl != target.get("explanation"):
                target["explanation"] = clean_expl
                target["edited"] = True
                target["edited_at"] = now

        target["decision"] = dec
        target["decision_note"] = note
        target["decided_at"] = now
        target["decided_by"] = decided_by

        # Strictly require researcher approval before updating accepted contributions
        accepted_list = [
            c["contribution_statement"]
            for c in contribs
            if c.get("decision") == "accepted" and c.get("contribution_statement")
        ]
        manuscript["accepted_contributions"] = [
            c for c in contribs if c.get("decision") == "accepted"
        ]
        # Update expected_contributions ONLY with accepted ones (preserving initial expected_contributions if none accepted yet)
        if accepted_list:
            manuscript["expected_contributions"] = accepted_list

        return target
