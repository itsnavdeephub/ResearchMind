"""Novelty Analysis Service for ResearchMind Manuscript Studio (Step 3).

Compares the proposed manuscript (objectives, research questions, methods, datasets,
experimental settings, metrics, results, contributions) against retrieved literature and
ComparisonAgent profiles. Strictly avoids claiming originality is proven or acting as
a plagiarism detector.
"""

from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timezone
from typing import Any

import requests

from backend.agents.comparison import ComparisonAgent
from backend.agents.gap_analyzer import GapAnalyzer
from backend.manuscript.citation_manager import CitationManager
from backend.manuscript.gap_analysis_service import ManuscriptLiteratureContext

QWEN_URL = "http://127.0.0.1:8100/v1/chat/completions"
QWEN_MODEL = "qwen-research"
TIMEOUT_SECONDS = 120
MAX_OUTPUT_TOKENS = 3500

NOVELTY_LABELS = (
    "Potentially Distinct",
    "Similar Existing Work Found",
    "Significant Overlap Detected",
    "Insufficient Evidence to Assess",
)

NOT_A_PLAGIARISM_DISCLAIMER = (
    "This novelty assessment compares research objectives, methodologies, datasets, and proposed "
    "contributions against indexed literature to highlight overlaps and potential distinctions. "
    "It does not guarantee scientific originality and is not a plagiarism or text-similarity detector."
)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _tokenize(text: str) -> set[str]:
    stop = {
        "the", "and", "for", "with", "using", "based", "from", "into", "that", "this",
        "our", "we", "propose", "proposed", "approach", "method", "methodology",
        "model", "paper", "study", "research", "analysis", "system", "framework",
        "novel", "new", "improved", "evaluate", "evaluation", "dataset", "datasets",
    }
    return {
        w.lower() for w in re.findall(r"[a-zA-Z0-9_-]{3,}", text or "")
        if w.lower() not in stop
    }


def normalize_novelty_label(raw_label: str) -> str:
    """Force label strictly into one of the 4 sanctioned academic novelty labels."""
    low = (raw_label or "").strip().lower()
    for lbl in NOVELTY_LABELS:
        if low == lbl.lower():
            return lbl
    if "significant" in low or "high overlap" in low or "duplicate" in low or "already explored" in low:
        return "Significant Overlap Detected"
    if "similar" in low or "partial" in low or "moderate" in low:
        return "Similar Existing Work Found"
    if "distinct" in low or "potentially" in low:
        return "Potentially Distinct"
    return "Insufficient Evidence to Assess"


class NoveltyAnalyzer:
    """Evaluates manuscript novelty relative to retrieved literature without overclaiming."""

    def __init__(
        self,
        api_url: str = QWEN_URL,
        model: str = QWEN_MODEL,
        literature_context: ManuscriptLiteratureContext | None = None,
        comparison_agent: ComparisonAgent | None = None,
    ):
        self.api_url = api_url
        self.model = model
        self.comparison_agent = comparison_agent or ComparisonAgent(api_url=api_url, model=model)
        self.literature_context = literature_context or ManuscriptLiteratureContext(
            comparison_agent=self.comparison_agent
        )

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
            raise ValueError("LLM returned invalid JSON for novelty analysis.")
        return parsed

    @staticmethod
    def _compute_overlap_signals(manuscript: dict[str, Any], papers: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Detect explicit lexical/method/dataset overlap with existing papers as grounding signals."""
        ms_method = str(manuscript.get("proposed_methodology") or "")
        ms_contrib = " ".join(
            str(c) for c in (manuscript.get("expected_contributions") or [])
        )
        ms_obj = " ".join(
            str(o) for o in (manuscript.get("research_objectives") or [])
        )
        ms_ds = str(manuscript.get("dataset_info") or "")

        method_tokens = _tokenize(ms_method)
        contrib_tokens = _tokenize(ms_contrib + " " + ms_obj)
        ds_tokens = _tokenize(ms_ds)

        signals = []
        for idx, p in enumerate(papers, start=1):
            p_methods_text = " ".join(p.get("methods", []))
            p_psg_text = " ".join(
                (ps.get("excerpt") or ps.get("text") or "") for ps in p.get("passages", [])
            )
            p_ds_text = " ".join(p.get("datasets", []))
            p_all_text = f"{p.get('title', '')} {p_methods_text} {p_psg_text}".lower()
            p_tokens = _tokenize(p_all_text)
            p_ds_tokens = _tokenize(p_ds_text + " " + p_psg_text)

            m_overlap = method_tokens & p_tokens
            c_overlap = contrib_tokens & p_tokens
            d_overlap = ds_tokens & p_ds_tokens

            m_ratio = len(m_overlap) / max(1, len(method_tokens)) if method_tokens else 0.0
            c_ratio = len(c_overlap) / max(1, len(contrib_tokens)) if contrib_tokens else 0.0

            if m_ratio >= 0.45 or c_ratio >= 0.45 or (m_overlap and len(m_overlap) >= 3):
                signals.append({
                    "paper_index": idx,
                    "document_id": p.get("document_id"),
                    "title": p.get("title"),
                    "doi": p.get("doi"),
                    "method_overlap_ratio": round(m_ratio, 2),
                    "contribution_overlap_ratio": round(c_ratio, 2),
                    "shared_method_terms": sorted(list(m_overlap))[:8],
                    "shared_contribution_terms": sorted(list(c_overlap))[:8],
                    "shared_datasets": sorted(list(d_overlap))[:5],
                })
        return signals

    def analyze_novelty(
        self,
        manuscript: dict[str, Any],
        citation_manager: CitationManager | None = None,
        context_override: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Compare manuscript against retrieved studies to assess potential novelty and overlaps."""
        manuscript_id = manuscript.get("manuscript_id") or ""
        now = _now_iso()

        # Check if manuscript itself has substantive research specs to compare
        has_manuscript_substance = any([
            bool((manuscript.get("proposed_methodology") or "").strip()),
            bool(manuscript.get("expected_contributions")),
            bool(manuscript.get("research_objectives")),
            bool((manuscript.get("problem_statement") or "").strip()),
        ])
        if not has_manuscript_substance:
            return {
                "status": "insufficient_manuscript_info",
                "manuscript_id": manuscript_id,
                "novelty_label": "Insufficient Evidence to Assess",
                "retrieval_status": "not_run",
                "llm_status": "not_run",
                "summary": "Manuscript profile lacks proposed methodology, objectives, or contributions to evaluate.",
                "similarities": [],
                "differences": [],
                "potentially_novel_aspects": [],
                "overlapping_contributions": [],
                "unestablished_novelty_areas": [
                    "Manuscript methodology and contribution statements have not been specified yet."
                ],
                "additional_literature_to_review": [],
                "dimensions_comparison": {},
                "supporting_literature": [],
                "metadata_warnings": [],
                "disclaimer": NOT_A_PLAGIARISM_DISCLAIMER,
                "generated_at": now,
            }

        ctx = context_override or self.literature_context.gather(
            manuscript, citation_manager=citation_manager, candidate_k=24, final_k=8
        )
        retrieval_status = ctx.get("retrieval_status", "empty")
        coverage = ctx.get("evidence_coverage", "insufficient")
        papers = ctx.get("papers", [])
        passages = ctx.get("evidence_passages", [])

        # Fail-safe 1: Retrieval failure
        if retrieval_status == "failed":
            return {
                "status": "retrieval_failed",
                "manuscript_id": manuscript_id,
                "novelty_label": "Insufficient Evidence to Assess",
                "retrieval_status": "failed",
                "llm_status": "not_run",
                "summary": f"Literature retrieval failed ({ctx.get('retrieval_error')}). Novelty cannot be assessed.",
                "similarities": [],
                "differences": [],
                "potentially_novel_aspects": [],
                "overlapping_contributions": [],
                "unestablished_novelty_areas": ["Retrieval failure prevented baseline comparison against prior art."],
                "additional_literature_to_review": [],
                "dimensions_comparison": {},
                "supporting_literature": [],
                "metadata_warnings": ctx.get("metadata_warnings", []),
                "disclaimer": NOT_A_PLAGIARISM_DISCLAIMER,
                "generated_at": now,
            }

        # Fail-safe 2: Empty retrieval / zero usable papers
        if retrieval_status == "empty" or len(papers) == 0 or len(passages) == 0:
            return {
                "status": "insufficient_evidence",
                "manuscript_id": manuscript_id,
                "novelty_label": "Insufficient Evidence to Assess",
                "retrieval_status": retrieval_status,
                "llm_status": "not_run",
                "summary": "Insufficient existing studies were retrieved to assess novelty or distinguish prior art.",
                "similarities": [],
                "differences": [],
                "potentially_novel_aspects": [],
                "overlapping_contributions": [],
                "unestablished_novelty_areas": ["No comparable literature passages were retrieved from the corpus."],
                "additional_literature_to_review": [
                    {"title": f"Search literature for: {ctx.get('query', '')}", "reason": "Expand indexed corpus before assessing novelty."}
                ],
                "dimensions_comparison": {},
                "supporting_literature": papers,
                "metadata_warnings": ctx.get("metadata_warnings", []),
                "disclaimer": NOT_A_PLAGIARISM_DISCLAIMER,
                "generated_at": now,
            }

        # Extract paper profiles using existing ComparisonAgent
        comparison_profiles = []
        for idx, p in enumerate(papers[:10], start=1):
            adapted = {
                "document_id": p.get("document_id") or "",
                "title": p.get("title") or f"Paper {idx}",
                "text_chunk": " ".join((ps.get("excerpt") or ps.get("text") or "") for ps in p.get("passages", [])[:2]),
                "extraction": {
                    "methods": [{"name": m} for m in p.get("methods", [])],
                    "datasets": [{"name": d} for d in p.get("datasets", [])],
                    "findings": [{"claim": r} for r in p.get("metrics_and_results", [])],
                    "explicit_limitations": [{"description": l} for l in p.get("limitations", [])],
                },
            }
            prof = self.comparison_agent.extract_paper_profile(adapted, idx)
            comparison_profiles.append(prof)

        overlap_signals = self._compute_overlap_signals(manuscript, papers[:10])

        paper_blocks = []
        for prof, p in zip(comparison_profiles, papers[:10]):
            passages_txt = " | ".join((ps.get("excerpt") or ps.get("text") or "")[:280] for ps in p.get("passages", [])[:2])
            paper_blocks.append(
                f"[{prof['index']}] {prof['title']} (DOI: {p.get('doi') or 'Missing'}, Year: {p.get('publication_year') or 'Unknown'})\n"
                f"  Methods: {prof['methodology']}\n"
                f"  Datasets: {prof['dataset']}\n"
                f"  Metrics/Results: {prof['evaluation_metrics']}\n"
                f"  Limitations: {prof['limitations']}\n"
                f"  Excerpts: {passages_txt}"
            )

        exp_status = manuscript.get("experimental_status") or "planned"
        exp_results = manuscript.get("experimental_results") or "None provided (experiments planned/unconducted)"

        system_prompt = (
            "You are a rigorous Academic Novelty Analyst for ResearchMind. "
            "Compare the proposed manuscript across all research dimensions against retrieved literature. "
            "NEVER guarantee originality or say novelty is 'proven'. NEVER act as a plagiarism detector. "
            "If an existing paper already explored the proposed methodology or contribution, flag Significant Overlap Detected "
            "or Similar Existing Work Found. Output valid JSON only."
        )

        user_prompt = f"""MANUSCRIPT UNDER REVIEW:
- Title: {manuscript.get('title')}
- Objectives: {manuscript.get('research_objectives')}
- Research Questions: {manuscript.get('research_questions')}
- Proposed Methodology: {manuscript.get('proposed_methodology')}
- Datasets & Experimental Settings: {manuscript.get('dataset_info')}
- Experimental Status: {exp_status}
- Reported Results: {exp_results}
- Proposed Contributions: {manuscript.get('expected_contributions')}

COMPUTED LEXICAL OVERLAP SIGNALS:
{json.dumps(overlap_signals, indent=2)}

EXISTING STUDIES FOR COMPARISON ({len(paper_blocks)} papers, coverage={coverage}):
{chr(10).join(paper_blocks)}

Return ONLY valid JSON:
{{
  "novelty_label": "Potentially Distinct" | "Similar Existing Work Found" | "Significant Overlap Detected" | "Insufficient Evidence to Assess",
  "summary": "Balanced comparison summarizing where the manuscript aligns with or differs from existing work.",
  "similarities": [{{"aspect": "method|dataset|objective|contribution", "description": "Specific similarity citing [N]", "paper_indices": [1]}}],
  "differences": [{{"aspect": "method|dataset|metric|setting", "description": "Specific technical difference citing [N]", "paper_indices": [1]}}],
  "potentially_novel_aspects": ["Aspect that appears distinct relative to retrieved studies (never claim proven novel)"],
  "overlapping_contributions": [{{"proposed_element": "...", "overlapping_paper_index": 1, "explanation": "..."}}],
  "unestablished_novelty_areas": ["Areas lacking empirical validation or baseline comparisons"],
  "additional_literature_to_review": [{{"title": "Real retrieved paper title or specific search direction", "reason": "Why it should be reviewed"}}],
  "dimensions_comparison": {{
    "objectives": "...",
    "research_questions": "...",
    "methods": "...",
    "datasets": "...",
    "experimental_settings": "...",
    "evaluation_metrics": "...",
    "results": "...",
    "contributions": "..."
  }}
}}"""

        try:
            llm_res = self._call_llm(system_prompt, user_prompt)
        except Exception as exc:
            # Fail-safe 3: LLM failure -> ALWAYS return Insufficient Evidence to Assess (never Potentially Distinct!)
            return {
                "status": "llm_failed",
                "manuscript_id": manuscript_id,
                "novelty_label": "Insufficient Evidence to Assess",
                "retrieval_status": retrieval_status,
                "llm_status": "failed",
                "llm_error": str(exc),
                "summary": f"Novelty analysis failed because the LLM service returned an error: {exc}",
                "similarities": [],
                "differences": [],
                "potentially_novel_aspects": [],
                "overlapping_contributions": [],
                "unestablished_novelty_areas": ["LLM analysis failed; manual novelty assessment required."],
                "additional_literature_to_review": [],
                "dimensions_comparison": {},
                "supporting_literature": papers,
                "metadata_warnings": ctx.get("metadata_warnings", []),
                "overlap_signals": overlap_signals,
                "disclaimer": NOT_A_PLAGIARISM_DISCLAIMER,
                "generated_at": now,
            }

        label = normalize_novelty_label(llm_res.get("novelty_label", ""))
        overlapping = llm_res.get("overlapping_contributions", [])
        if not isinstance(overlapping, list):
            overlapping = []
        similarities = llm_res.get("similarities", [])
        if not isinstance(similarities, list):
            similarities = []
        differences = llm_res.get("differences", [])
        if not isinstance(differences, list):
            differences = []
        pot_novel = llm_res.get("potentially_novel_aspects", [])
        if not isinstance(pot_novel, list):
            pot_novel = []
        unestablished = llm_res.get("unestablished_novelty_areas", [])
        if not isinstance(unestablished, list):
            unestablished = []

        # Deterministic integrity enforcement:
        # 1) Do not claim "Potentially Distinct" if coverage is insufficient
        if coverage == "insufficient" or len(papers) < 2:
            if label == "Potentially Distinct":
                label = "Insufficient Evidence to Assess"
                unestablished.append(
                    f"Only {len(papers)} paper(s) retrieved; insufficient comparative coverage to label manuscript Potentially Distinct."
                )

        # 2) Escalate label if strong empirical/methodological overlap detected
        high_overlap = any(
            s.get("method_overlap_ratio", 0) >= 0.65 or s.get("contribution_overlap_ratio", 0) >= 0.65
            for s in overlap_signals
        )
        moderate_overlap = any(
            s.get("method_overlap_ratio", 0) >= 0.45 or s.get("contribution_overlap_ratio", 0) >= 0.45
            for s in overlap_signals
        )
        if high_overlap and label == "Potentially Distinct":
            label = "Significant Overlap Detected"
        elif (moderate_overlap or len(overlapping) > 0) and label == "Potentially Distinct":
            label = "Similar Existing Work Found"

        # 3) If experimental status is not completed, explicitly flag results novelty as unestablished
        if exp_status.lower() != "completed":
            msg = f"Empirical performance gains are not yet established (experimental status: '{exp_status}')."
            if not any(exp_status.lower() in str(u).lower() or "unconducted" in str(u).lower() or "empirical" in str(u).lower() for u in unestablished):
                unestablished.append(msg)

        # Sanitize summary so it never guarantees originality
        summary_text = str(llm_res.get("summary") or "").strip()
        summary_text = re.sub(r"\bproven novel\b", "potentially distinct based on inspected literature", summary_text, flags=re.IGNORECASE)
        summary_text = re.sub(r"\bguaranteed original\b", "potentially distinct relative to retrieved papers", summary_text, flags=re.IGNORECASE)

        add_lit = llm_res.get("additional_literature_to_review", [])
        if not isinstance(add_lit, list):
            add_lit = []

        dims = llm_res.get("dimensions_comparison", {})
        if not isinstance(dims, dict):
            dims = {}

        return {
            "status": "success",
            "manuscript_id": manuscript_id,
            "novelty_label": label,
            "retrieval_status": retrieval_status,
            "evidence_coverage": coverage,
            "llm_status": "success",
            "summary": summary_text,
            "similarities": similarities,
            "differences": differences,
            "potentially_novel_aspects": pot_novel,
            "overlapping_contributions": overlapping,
            "unestablished_novelty_areas": unestablished,
            "additional_literature_to_review": add_lit,
            "dimensions_comparison": dims,
            "overlap_signals": overlap_signals,
            "supporting_literature": papers,
            "supporting_paper_ids": [p.get("document_id") or p.get("title") for p in papers],
            "supporting_evidence_ids": [ep.get("chunk_id") for ep in passages if ep.get("chunk_id")],
            "metadata_warnings": ctx.get("metadata_warnings", []),
            "disclaimer": NOT_A_PLAGIARISM_DISCLAIMER,
            "generated_at": now,
        }
