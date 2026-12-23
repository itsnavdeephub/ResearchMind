"""Section Generator for ResearchMind Manuscript Studio (Step 6).

Generates, refines, and improves individual academic manuscript sections using local Qwen,
strictly grounded in retrieved literature evidence and approved Steps 1–5 manuscript records.
Enforces fail-closed LLM/retrieval handling, zero fabricated experimental results,
numeric preservation during academic polishing, and paragraph-level regeneration.
"""

from __future__ import annotations

import re
import sys
from datetime import datetime, timezone
from typing import Any

import requests

from backend.manuscript.citation_manager import CitationManager
from backend.manuscript.evidence_collector import EvidenceCollector
from backend.manuscript.journal_formatter import format_section_heading
from backend.manuscript.manuscript_validator import ManuscriptValidator
from backend.manuscript.quality_auditor import (
    _get_corpus_ngram_index,
    _is_informative_ngram,
    _normalize_words,
)
from backend.manuscript.writing_engine import (
    RESULTS_PENDING_BANNER,
    AcademicWritingEngine,
    build_claim_evidence_provenance,
    build_section_context_pack,
)

QWEN_URL = "http://127.0.0.1:8100/v1/chat/completions"
QWEN_MODEL = "qwen-research"
MAX_TOKENS = 3200
TIMEOUT_SECONDS = 90


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class SectionGenerator:
    """Generates and refines academic paper sections with grounding and integrity checks."""

    def __init__(self, api_url: str = QWEN_URL, model: str = QWEN_MODEL):
        self.api_url = api_url
        self.model = model
        self.evidence_collector = EvidenceCollector()
        self.last_llm_error: str | None = None
        self._session = requests.Session()

    def _call_qwen(self, system_prompt: str, user_prompt: str, max_tokens: int = MAX_TOKENS) -> str:
        """Call local Qwen chat completions and record any transport/HTTP failure."""
        self.last_llm_error = None
        try:
            resp = self._session.post(
                self.api_url,
                json={
                    "model": self.model,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    "temperature": 0.25,
                    "max_tokens": max_tokens,
                },
                timeout=TIMEOUT_SECONDS,
            )
            if resp.ok:
                result = resp.json()
                content = result["choices"][0]["message"]["content"]
                return content.strip()
            self.last_llm_error = f"Qwen HTTP error: {resp.status_code}"
            print(f"[SectionGenerator] {self.last_llm_error} {resp.text}", file=sys.stderr)
        except Exception as exc:
            self.last_llm_error = str(exc)
            print(f"[SectionGenerator] Qwen request exception: {exc}", file=sys.stderr)
        return ""

    @staticmethod
    def _section_rigor_directive(clean_title: str, has_actual_results: bool) -> str:
        """Return conference-grade structural and rhetorical expectations for each section type."""
        if "method" in clean_title or "architecture" in clean_title or "approach" in clean_title:
            return (
                "CONFERENCE RIGOR (Methodology): Present concrete problem formulation with explicit formal notation/equations "
                "($...$/$$...$$), stepwise algorithm pipeline, and architectural justification tied to the stated research gap. "
                + ("Do NOT emit any 'Results pending' disclaimer inside Methodology because experimental results are recorded." if has_actual_results else "")
            )
        if "related" in clean_title or "literature" in clean_title:
            return (
                "CONFERENCE RIGOR (Related Work): Synthesize prior studies thematically and compare tradeoffs concisely; "
                "never copy phrasing from source abstracts—paraphrase every technical point originally."
            )
        if "result" in clean_title or "experimental" in clean_title:
            if has_actual_results:
                return (
                    "CONFERENCE RIGOR (Results): Clearly state dataset scope, baseline configurations, ablation comparisons, and variance/"
                    "significance framing strictly from the verified experiment records without repeating Abstract phrasing verbatim."
                )
            return f"CONFERENCE RIGOR (Results): State '{RESULTS_PENDING_BANNER}' and outline the planned evaluation protocol with zero synthetic metrics."
        if "discussion" in clean_title:
            return (
                "CONFERENCE RIGOR (Discussion): Analyze why architectural mechanisms help or fail on edge cases rather than repeating Result tables verbatim."
            )
        if "limitation" in clean_title:
            return (
                "CONFERENCE RIGOR (Limitations): Provide concrete scope boundaries, failure modes, and compute/evidence threats to validity in clean prose without unresolved placeholder tags."
            )
        if "abstract" in clean_title or "conclusion" in clean_title:
            return (
                f"CONFERENCE RIGOR ({clean_title.title()}): Use distinct phrasing tailored to this section's rhetorical function—never copy sentences verbatim from other sections."
            )
        return ""

    def _find_verbatim_overlaps(
        self,
        draft: str,
        evidence_items: list[dict[str, Any]],
        prior_context: str,
    ) -> list[str]:
        """Detect verbatim 6-gram source overlaps or 8-gram self/corpus overlaps in draft prose."""
        words = _normalize_words(draft)
        if len(words) < 12:
            return []

        overlaps: list[str] = []
        # 1. Source excerpt 6-gram overlap
        src_6grams: set[tuple[str, ...]] = set()
        for ev in evidence_items or []:
            ew = _normalize_words(ev.get("snippet") or "")
            for i in range(max(0, len(ew) - 5)):
                ng = tuple(ew[i:i + 6])
                if _is_informative_ngram(ng):
                    src_6grams.add(ng)
        for i in range(max(0, len(words) - 5)):
            ng = tuple(words[i:i + 6])
            if ng in src_6grams:
                phrase = " ".join(ng)
                if phrase not in overlaps:
                    overlaps.append(phrase)
                if len(overlaps) >= 5:
                    return overlaps

        # 2. Prior-section 8-gram self-repetition
        prior_words = _normalize_words(prior_context or "")
        prior_8grams = {
            tuple(prior_words[i:i + 8])
            for i in range(max(0, len(prior_words) - 7))
            if _is_informative_ngram(tuple(prior_words[i:i + 8]))
        }
        corpus_idx, _ = _get_corpus_ngram_index()
        for i in range(max(0, len(words) - 7)):
            ng = tuple(words[i:i + 8])
            if ng in prior_8grams or ng in corpus_idx:
                phrase = " ".join(ng)
                if phrase not in overlaps:
                    overlaps.append(phrase)
                if len(overlaps) >= 5:
                    break
        return overlaps

    def _ensure_original_prose(
        self,
        raw_out: str,
        evidence_items: list[dict[str, Any]],
        prior_context: str,
        clean_title: str,
        system_prompt: str,
        max_tokens: int,
    ) -> str:
        """If generated prose overlaps sources/corpus/prior sections, trigger one safe paraphrasing pass."""
        if clean_title in ("title", "keywords") or len(raw_out.split()) < 40:
            return raw_out
        overlaps = self._find_verbatim_overlaps(raw_out, evidence_items, prior_context)
        if not overlaps:
            return raw_out

        orig_cites = set(CitationManager.extract_cited_indices(raw_out))
        rewrite_prompt = (
            "ORIGINALITY & ANTI-REDUNDANCY REFINEMENT PASS:\n"
            "The draft below shares verbatim multi-word sequences with source excerpts, corpus papers, or earlier sections:\n"
            + "\n".join(f'- "{p}"' for p in overlaps)
            + "\n\nRewrite ONLY the overlapping sentences into fresh, original scholarly prose while STRICTLY preserving:\n"
            "1. Every inline citation tag [N] exactly as placed.\n"
            "2. Every numerical value, table cell, equation ($...$/$$...$$), and technical meaning.\n"
            "3. Existing markdown headings.\n\n"
            f"DRAFT TO REFINE:\n{raw_out}"
        )
        refined = self._call_qwen(system_prompt, rewrite_prompt, max_tokens=max_tokens)
        if not refined:
            return raw_out
        num_ok = AcademicWritingEngine.check_numeric_preservation(raw_out, refined).get("preserved", True)
        refined_cites = set(CitationManager.extract_cited_indices(refined))
        if not num_ok or not orig_cites.issubset(refined_cites):
            return raw_out
        return refined

    def generate_section_structured(
        self,
        manuscript_profile: dict[str, Any],
        section: dict[str, Any],
        prior_context: str,
        citation_manager: CitationManager,
        custom_instructions: str = "",
        action: str = "generate",
        paragraph_index: int | None = None,
    ) -> dict[str, Any]:
        """Generate, refine, polish, or paragraph-regenerate a manuscript section with full provenance."""
        title = section.get("section_title") or "Section"
        sec_order = section.get("section_order") or 1
        subsections = section.get("subsections") or []
        publisher_name = manuscript_profile.get("target_publisher") or "Generic Academic Format"
        journal_name = manuscript_profile.get("target_journal") or ""
        paper_type = manuscript_profile.get("paper_type") or "Original Research Paper"
        clean_title = re.sub(r"^\d+[\.\s]+", "", title).lower().strip()
        clean_title = re.sub(r"^[ivx]+[\.\s]+", "", clean_title).strip()
        heading = format_section_heading(title, sec_order, publisher_name)

        # 1. Context-aware approved manuscript pack (Steps 1–5)
        ctx_pack = build_section_context_pack(manuscript_profile, clean_title)
        has_actual_results = ctx_pack["has_actual_results"]

        # 2. Retrieve grounded evidence with explicit failure tracking
        is_lit_dep = EvidenceCollector.is_literature_dependent(title)
        if action in ("improve_academic_writing", "shorten") and paragraph_index is None:
            ev_res = {"retrieval_status": "not_required", "retrieval_error": None, "evidence_items": [], "evidence_prompt_text": ""}
        else:
            ev_res = self.evidence_collector.collect_for_section_with_status(
                profile=manuscript_profile,
                section_title=title,
                citation_manager=citation_manager,
                final_k=5,
            )

        if is_lit_dep and ev_res["retrieval_status"] == "failed":
            return {
                "status": "retrieval_failed",
                "message": f"Evidence retrieval failed ({ev_res['retrieval_error']}); aborted to prevent ungrounded generation.",
                "content": "",
                "used_citations": [],
                "evidence_items": [],
                "evidence_provenance": [],
                "generation_metadata": {
                    "action": action,
                    "retrieval_status": "failed",
                    "retrieval_error": ev_res["retrieval_error"],
                    "llm_status": "not_run",
                    "generated_at": _now_iso(),
                },
            }

        evidence_items = ev_res["evidence_items"]
        evidence_text = ev_res["evidence_prompt_text"]

        # Special strict rule for Results without genuine execution/researcher records
        is_results_section = any(k in clean_title for k in ("result", "experimental analysis", "preliminary experiments"))
        if is_results_section and not has_actual_results and action in ("generate", "regenerate"):
            exp_list = manuscript_profile.get("experiment_designs") or []
            metrics_names = []
            for e in exp_list[:2]:
                metrics_names.extend([m.get("metric_name") for m in (e.get("evaluation_metrics") or [])[:4] if m.get("metric_name")])
            metrics_str = ", ".join(metrics_names) if metrics_names else "designated benchmark metrics"
            pending_content = (
                f"## {heading}\n\n"
                f"{RESULTS_PENDING_BANNER}\n\n"
                f"### Planned Empirical Evaluation Scope\n"
                f"Experimental execution has not yet been completed or logged by the researcher. "
                f"No performance figures, accuracy scores, or p-values are reported to preserve scientific integrity.\n\n"
                f"### Scheduled Measurement Protocol\n"
                f"Once the approved Step 5 experiment design is executed or researcher measurements are recorded, "
                f"outcomes will be reported across: {metrics_str}."
            )
            return {
                "status": "success",
                "message": RESULTS_PENDING_BANNER,
                "content": pending_content,
                "used_citations": [],
                "evidence_items": evidence_items,
                "evidence_provenance": [],
                "generation_metadata": {
                    "action": action,
                    "retrieval_status": ev_res["retrieval_status"],
                    "llm_status": "skipped_no_experimental_results",
                    "used_context_sources": ctx_pack["used_sources"],
                    "has_actual_results": False,
                    "generated_at": _now_iso(),
                },
            }

        # 3. Build Prompts (supporting whole section, Academic Writing Engine, or single paragraph)
        current_content = (section.get("content") or "").strip()
        target_paragraph = None
        if paragraph_index is not None:
            paras = AcademicWritingEngine.split_paragraphs(current_content)
            if not paras:
                raise ValueError("Cannot regenerate paragraph because section content is empty.")
            if paragraph_index < 0 or paragraph_index >= len(paras):
                raise ValueError(f"paragraph_index {paragraph_index} out of range (0..{len(paras) - 1}).")
            target_paragraph = paras[paragraph_index]

        system_prompt = f"""You are the Principal Academic Paper Writer for ResearchMind ({publisher_name}).
CRITICAL SCIENTIFIC INTEGRITY & CONFERENCE QUALITY INSTRUCTIONS:
1. NEVER invent empirical metrics, accuracy percentages, F1-scores, AUC, sample sizes, or p-values.
2. When no actual experimental results are available, NEVER report observed quantitative outcomes; state "{RESULTS_PENDING_BANNER}".
3. In literature-dependent sections, cite ONLY from the supplied GROUNDED LITERATURE EVIDENCE using bracketed indices [N].
4. If retrieved evidence is insufficient for any claim, explicitly flag it with `[Requires researcher verification / additional evidence]`.
5. ORIGINALITY: Synthesize concepts in fresh, original academic prose; NEVER reuse 5 or more consecutive words from supplied source snippets unless marked as an explicit short quotation.
6. NON-REDUNDANCY: Vary sentence phrasing and analytical focus across Abstract, Results, Discussion, and Conclusion so sections never duplicate verbatim multi-word clauses.
7. During academic writing improvement or paragraph regeneration, preserve the exact numerical results, technical terminology, equations ($...$), and citation tags [N].
8. Return ONLY the clean markdown text without conversational preamble."""

        rigor_directive = self._section_rigor_directive(clean_title, has_actual_results)

        action_directive = ""
        if target_paragraph is not None:
            action_directive = (
                f"PARAGRAPH REGENERATION ONLY (Paragraph #{paragraph_index + 1}): "
                f"Rewrite and strengthen ONLY this paragraph while maintaining full coherence with the section. {custom_instructions}\n\n"
                f"TARGET PARAGRAPH:\n{target_paragraph}"
            )
        elif clean_title == "title":
            action_directive = "Return ONE concise academic paper title line `# Title` (8-20 words)."
        elif clean_title == "keywords":
            action_directive = "Return ONLY 4-7 comma-separated keywords as `**Keywords:** k1, k2, ...`."
        elif action == "improve_academic_writing":
            action_directive = (
                "ACADEMIC WRITING IMPROVEMENT: Improve grammar, academic tone, clarity, logical transitions, "
                "terminology consistency, and remove redundancy. Preserve ALL numerical values, citations [N], and core scientific meaning."
            )
        elif action == "expand":
            action_directive = "Expand technical depth and methodological rigor without inventing unverified metrics."
        elif action == "shorten":
            action_directive = "Condense redundant prose cleanly while preserving core claims, numbers, and citations."
        elif action == "add_citations":
            action_directive = "Anchor factual background statements with inline citations [N] from the grounded evidence."
        elif action == "regenerate":
            action_directive = f"Regenerate this section with rigorous grounding. {custom_instructions}"

        existing_draft_block = ""
        if current_content and target_paragraph is None and action in ("improve_academic_writing", "expand", "shorten", "add_citations", "regenerate"):
            existing_draft_block = f"\nEXISTING SECTION DRAFT TO REFINE:\n{current_content[:4500]}\n"

        missing_ev_note = ""
        if is_lit_dep and not evidence_items:
            missing_ev_note = (
                "INSUFFICIENT LITERATURE EVIDENCE WARNING: No grounded literature chunks were retrieved for this section. "
                "Do NOT invent citations [N]. Mark empirical statements requiring citations as `[Requires researcher verification / additional evidence]`."
            )

        section_max_tokens = 120 if clean_title == "title" else (150 if clean_title == "keywords" else (500 if clean_title == "abstract" else MAX_TOKENS))
        subtopics_block = ""
        if subsections:
            subsections_str = "\n".join(f"- {s}" for s in subsections)
            subtopics_block = f"THEMATIC GUIDELINES (integrate organically without forcing rigid headings or artificial boundaries):\n{subsections_str}\n\n"

        user_prompt = f"""MANUSCRIPT PROFILE:
- Title: {manuscript_profile.get('title')}
- Topic: {manuscript_profile.get('topic')}
- Domain: {manuscript_profile.get('domain')}
- Paper Type: {paper_type}
- Target Publisher: {publisher_name} {f'({journal_name})' if journal_name else ''}

TARGET SECTION: ### {heading}
{rigor_directive + chr(10) + chr(10) if rigor_directive else ''}{subtopics_block}APPROVED CONTEXT FROM STEPS 1-5:
{ctx_pack['context_text'] or 'Use manuscript profile fields.'}

{f'ACTION DIRECTIVE: {action_directive}' if action_directive else ''}
{existing_draft_block}
PREVIOUS SECTIONS CONTEXT:
{prior_context}

{evidence_text if evidence_text else missing_ev_note}
{f'CUSTOM INSTRUCTIONS: {custom_instructions}' if custom_instructions and target_paragraph is None else ''}"""

        raw_out = self._call_qwen(system_prompt, user_prompt, max_tokens=section_max_tokens)

        # Fail closed on LLM error — never fabricate or silently overwrite content
        if not raw_out and self.last_llm_error:
            return {
                "status": "llm_failed",
                "message": f"Section generation failed due to LLM service error: {self.last_llm_error}",
                "content": "",
                "used_citations": [],
                "evidence_items": evidence_items,
                "evidence_provenance": [],
                "generation_metadata": {
                    "action": action,
                    "retrieval_status": ev_res["retrieval_status"],
                    "llm_status": "failed",
                    "llm_error": self.last_llm_error,
                    "generated_at": _now_iso(),
                },
            }

        if not raw_out:
            return {
                "status": "llm_failed",
                "message": "LLM returned empty content for section generation.",
                "content": "",
                "used_citations": [],
                "evidence_items": evidence_items,
                "evidence_provenance": [],
                "generation_metadata": {
                    "action": action,
                    "retrieval_status": ev_res["retrieval_status"],
                    "llm_status": "empty_response",
                    "generated_at": _now_iso(),
                },
            }

        # Run automatic anti-overlap & anti-redundancy paraphrase pass when needed
        if target_paragraph is None:
            raw_out = self._ensure_original_prose(
                raw_out,
                evidence_items=evidence_items,
                prior_context=prior_context,
                clean_title=clean_title,
                system_prompt=system_prompt,
                max_tokens=section_max_tokens,
            )

        # Apply paragraph replacement or whole-section formatting
        if target_paragraph is not None:
            content = AcademicWritingEngine.replace_paragraph(current_content, paragraph_index, raw_out)
        else:
            content = self._enforce_section_format(clean_title, raw_out, manuscript_profile)

        # Guard numeric integrity when polishing existing content
        numeric_check = None
        if current_content and action == "improve_academic_writing":
            numeric_check = AcademicWritingEngine.check_numeric_preservation(current_content, content)

        # Guard Results & Discussion against unverified numeric claims when no actual results exist
        if (is_results_section or "discussion" in clean_title) and not has_actual_results:
            found_fake = []
            for pat in ManuscriptValidator.METRIC_PATTERNS:
                found_fake.extend(re.findall(pat, content, re.I))
            if found_fake and is_results_section:
                content = (
                    f"## {heading}\n\n"
                    f"{RESULTS_PENDING_BANNER}\n\n"
                    f"*(AI draft suppressed unverified numerical claims `{', '.join(found_fake[:3])}` because zero executed experiment records exist.)*"
                )

        # Strip unregistered citations if LLM invented citation indices outside citation_manager
        used_citations = citation_manager.extract_cited_indices(content)
        valid_citations = [idx for idx in used_citations if citation_manager.get_by_index(idx) is not None]
        provenance = build_claim_evidence_provenance(content, evidence_items, citation_manager)

        return {
            "status": "success",
            "message": "Section generated successfully.",
            "content": content,
            "used_citations": valid_citations,
            "evidence_items": evidence_items,
            "evidence_provenance": provenance,
            "generation_metadata": {
                "action": action,
                "paragraph_index": paragraph_index,
                "retrieval_status": ev_res["retrieval_status"],
                "llm_status": "success",
                "used_context_sources": ctx_pack["used_sources"],
                "has_actual_results": has_actual_results,
                "numeric_preservation": numeric_check,
                "evidence_count": len(evidence_items),
                "generated_at": _now_iso(),
            },
        }

    def generate_section(
        self,
        manuscript_profile: dict[str, Any],
        section: dict[str, Any],
        prior_context: str,
        citation_manager: CitationManager,
        custom_instructions: str = "",
        action: str = "generate",
    ) -> tuple[str, list[int]]:
        """Backward-compatible helper returning (content, used_citations)."""
        res = self.generate_section_structured(
            manuscript_profile=manuscript_profile,
            section=section,
            prior_context=prior_context,
            citation_manager=citation_manager,
            custom_instructions=custom_instructions,
            action=action,
        )
        return res["content"], res["used_citations"]

    @staticmethod
    def _enforce_section_format(clean_title: str, content: str, profile: dict[str, Any]) -> str:
        """Guard short structural sections (title, keywords) against bloated paragraph output."""
        text = (content or "").strip()
        if clean_title == "title":
            lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
            chosen = ""
            for ln in lines:
                low = ln.lower()
                if low.startswith(("here is", "sure", "polished title", "title:")):
                    after_colon = ln.split(":", 1)[1].strip() if ":" in ln else ""
                    if after_colon:
                        chosen = after_colon
                        break
                    continue
                chosen = ln
                break
            chosen = re.sub(r"^#+\s*", "", chosen).strip(" \"'*")
            if not chosen or len(chosen.split()) > 32:
                chosen = (chosen.split(".")[0] if chosen else "") or (profile.get("title") or "Research Manuscript")
                words = chosen.split()
                if len(words) > 25:
                    chosen = " ".join(words[:25])
            return f"# {chosen}"

        if clean_title == "keywords":
            lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
            kw_line = next((ln for ln in lines if "keyword" in ln.lower() or "," in ln), lines[0] if lines else "")
            kw_line = re.sub(r"^\*\*keywords?:\*\*\s*", "", kw_line, flags=re.IGNORECASE)
            kw_line = re.sub(r"^keywords?:\s*", "", kw_line, flags=re.IGNORECASE)
            kw_line = re.sub(r"^#+\s*", "", kw_line).strip()
            if kw_line:
                return f"**Keywords:** {kw_line}"

        return text
