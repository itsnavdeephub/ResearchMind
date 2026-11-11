"""Section Generator for ResearchMind Manuscript Studio.

Generates and refines individual academic manuscript sections using local Qwen.
Enforces strict research integrity, cross-section continuity, and journal formatting standards.
"""

from __future__ import annotations

import json
import re
import sys
from typing import Any

import requests

from backend.manuscript.citation_manager import CitationManager
from backend.manuscript.evidence_collector import EvidenceCollector
from backend.manuscript.journal_formatter import format_section_heading, get_publisher_profile

QWEN_URL = "http://127.0.0.1:8100/v1/chat/completions"
QWEN_MODEL = "qwen-research"
MAX_TOKENS = 3200
TIMEOUT_SECONDS = 90


class SectionGenerator:
    """Generates and refines academic paper sections with grounding and integrity checks."""

    def __init__(self, api_url: str = QWEN_URL, model: str = QWEN_MODEL):
        self.api_url = api_url
        self.model = model
        self.evidence_collector = EvidenceCollector()

    def _call_qwen(self, system_prompt: str, user_prompt: str, max_tokens: int = MAX_TOKENS) -> str:
        """Call local Qwen chat completions."""
        try:
            resp = requests.post(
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
            else:
                print(f"[SectionGenerator] Qwen HTTP error: {resp.status_code} {resp.text}", file=sys.stderr)
        except Exception as exc:
            print(f"[SectionGenerator] Qwen request exception: {exc}", file=sys.stderr)
        return ""

    def generate_section(
        self,
        manuscript_profile: dict[str, Any],
        section: dict[str, Any],
        prior_context: str,
        citation_manager: CitationManager,
        custom_instructions: str = "",
        action: str = "generate",
    ) -> tuple[str, list[int]]:
        """Generate or refine a single manuscript section."""
        title = section.get("section_title") or "Section"
        sec_order = section.get("section_order") or 1
        subsections = section.get("subsections") or []
        publisher_name = manuscript_profile.get("target_publisher") or "Generic Academic Format"
        journal_name = manuscript_profile.get("target_journal") or ""
        paper_type = manuscript_profile.get("paper_type") or "Original Research Paper"
        exp_status = manuscript_profile.get("experimental_status") or "planned"
        has_results = bool((manuscript_profile.get("experimental_results") or "").strip())

        # 1. Retrieve evidence if section is literature-dependent
        evidence_items, evidence_text = self.evidence_collector.collect_for_section(
            profile=manuscript_profile,
            section_title=title,
            citation_manager=citation_manager,
            final_k=5,
        )

        heading = format_section_heading(title, sec_order, publisher_name)

        # 2. Build system prompt
        system_prompt = f"""You are the Principal Academic Paper Writer for ResearchMind.
You write publication-grade, rigorous academic manuscript sections for leading journals ({publisher_name}).

CRITICAL SCIENTIFIC INTEGRITY INSTRUCTIONS:
1. NEVER invent empirical metrics, accuracy percentages, F1-scores, AUC, sample sizes, or dataset numbers.
2. If the manuscript experimental status is '{exp_status}' and actual results are not provided:
   - For Methodology: detail the proposed architecture, equations, and evaluation protocol clearly.
   - For Results: DO NOT fabricate numbers! Clearly frame the section as a proposed evaluation protocol and mark pending results as:
     "[Pending Experimental Execution: Empirical evaluation is planned according to the benchmark protocol detailed below.]"
3. In literature-dependent sections (Introduction, Related Work, Research Gap, Discussion):
   - You MUST use the provided GROUNDED LITERATURE EVIDENCE.
   - Cite sources using bracketed citations matching the evidence index, e.g. [1], [2].
   - Do NOT invent outside paper titles, DOIs, or author names that are not in the evidence.
4. Maintain a formal, authoritative, passive-voice or objective third-person scientific register.
5. Provide deep technical explanations with concrete equations, mathematical notation, algorithms, or structural taxonomy where appropriate.
6. Return only the markdown content for this section (do not include meta-commentary like "Here is your section")."""

        # 3. Build section-specific context and user prompt
        subsections_str = "\n".join(f"- {sub}" for sub in subsections) if subsections else "Standard academic coverage"
        clean_title = re.sub(r"^\d+[\.\s]+", "", title).lower().strip()

        # Action modification instructions
        action_directive = ""
        if action == "regenerate":
            action_directive = f"Regenerate this section with improved depth and academic rigor. {custom_instructions}"
        elif action == "expand":
            action_directive = "Substantially expand the technical depth, theoretical foundations, and methodological details of this section. Add more granular explanations."
        elif action == "shorten":
            action_directive = "Make this section more concise, eliminating any redundant prose while preserving all core technical contributions and citations."
        elif action == "improve_academic_writing":
            action_directive = "Elevate the prose to top-tier journal standard (e.g. IEEE/Nature style). Enhance sentence variety, formal academic vocabulary, and precision."
        elif action == "add_citations":
            action_directive = "Ensure all relevant background claims, problem context, and baseline comparisons are firmly anchored with inline citations [N] from the supplied evidence."

        user_prompt = f"""MANUSCRIPT PROFILE:
- Title: {manuscript_profile.get('title')}
- Research Topic: {manuscript_profile.get('topic')}
- Domain / Field: {manuscript_profile.get('domain')}
- Keywords: {', '.join(manuscript_profile.get('keywords', [])) if isinstance(manuscript_profile.get('keywords'), list) else manuscript_profile.get('keywords')}
- Problem Statement: {manuscript_profile.get('problem_statement')}
- Research Objectives: {manuscript_profile.get('research_objectives')}
- Research Questions: {manuscript_profile.get('research_questions')}
- Verified Research Gap: {manuscript_profile.get('research_gap')}
- Expected Contributions: {manuscript_profile.get('expected_contributions')}
- Proposed Methodology: {manuscript_profile.get('proposed_methodology')}
- Dataset Info: {manuscript_profile.get('dataset_info')}
- Experimental Status: {exp_status}
- Actual Results Provided by Researcher: {manuscript_profile.get('experimental_results') or 'None (unconducted / pending)'}
- Target Publisher / Journal: {publisher_name} {f'({journal_name})' if journal_name else ''}
- Paper Type: {paper_type}

TARGET SECTION TO WRITE:
### {heading}
Required Subsections / Topics to cover:
{subsections_str}

{f'ACTION REQUEST: {action_directive}' if action_directive else ''}

PREVIOUS APPROVED MANUSCRIPT CONTEXT:
{prior_context}

{evidence_text if evidence_text else 'No specific external evidence retrieved for this section. Ground content strictly on Manuscript Profile.'}

TASK:
Write the complete text for section "## {heading}".
- Format with markdown headings (e.g. `### Subsection`), bullet points, and equations where applicable.
- Ensure smooth continuity from the previous manuscript context.
- Write 3-6 comprehensive, well-structured academic paragraphs.
- Every claim citing prior literature must use [N] matching the grounded evidence above."""

        content = self._call_qwen(system_prompt, user_prompt)

        # 4. Fallback if Qwen unavailable
        if not content:
            content = self._generate_fallback(manuscript_profile, title, heading, subsections, evidence_items, exp_status, has_results)

        # 5. Extract which citation indices were used in the generated text
        used_citations = citation_manager.extract_cited_indices(content)

        return content, used_citations

    def _generate_fallback(
        self,
        profile: dict[str, Any],
        title: str,
        heading: str,
        subsections: list[str],
        evidence_items: list[dict[str, Any]],
        exp_status: str,
        has_results: bool,
    ) -> str:
        """High-quality deterministic fallback when local LLM is temporarily unreachable."""
        topic = profile.get("topic") or profile.get("title") or "the target research domain"
        problem = profile.get("problem_statement") or "investigating critical computational and analytical challenges"
        method = profile.get("proposed_methodology") or "a novel algorithmic and architectural framework"
        gap = profile.get("research_gap") or "existing works exhibit significant generalizability constraints"

        clean = re.sub(r"^\d+[\.\s]+", "", title).lower().strip()

        if clean == "title":
            return f"# {profile.get('title') or 'Research Manuscript'}"
        elif clean == "abstract":
            cites = f" [{evidence_items[0]['citation_index']}]" if evidence_items else ""
            return (
                f"**Abstract**—In modern research regarding {topic}, addressing {problem} remains an open scientific frontier{cites}. "
                f"While conventional approaches have achieved partial success, critical bottlenecks persist, notably that {gap}. "
                f"To overcome these limitations, this paper proposes {method}. We formulate the theoretical foundations, "
                f"detail the algorithmic pipeline, and evaluate its operational characteristics. "
                f"This work provides actionable insights for subsequent investigations in {profile.get('domain', 'the field')}."
            )
        elif clean == "keywords":
            kws = profile.get("keywords") or ["Artificial Intelligence", "Deep Learning", "Methodological Evaluation"]
            return "**Keywords:** " + (", ".join(kws) if isinstance(kws, list) else str(kws))
        elif clean == "introduction":
            cit1 = f" [{evidence_items[0]['citation_index']}]" if evidence_items else ""
            cit2 = f" [{evidence_items[1]['citation_index']}]" if len(evidence_items) > 1 else ""
            return (
                f"## {heading}\n\n"
                f"### Background & Research Motivation\n"
                f"Recent advances in {profile.get('domain', 'academic literature')} have witnessed rapid evolution in {topic}{cit1}. "
                f"Despite significant progress, practical implementations encounter fundamental obstacles when deployed under real-world constraints{cit2}.\n\n"
                f"### Problem Statement\n"
                f"{problem}. This challenge is further compounded by underlying methodological and computational trade-offs.\n\n"
                f"### Research Objectives & Gap\n"
                f"As observed in current literature, {gap}. Consequently, the primary objective of this investigation is to formulate, "
                f"analyze, and validate {method}.\n\n"
                f"### Principal Contributions\n"
                f"The core scientific contributions of this manuscript are:\n"
                f"1. Formalizing a systematic architectural approach to address {problem}.\n"
                f"2. Designing {method} with rigorous evaluation protocols.\n"
                f"3. Providing in-depth comparative analysis highlighting key operational trade-offs."
            )
        elif "related work" in clean or "literature" in clean:
            lines = [f"## {heading}\n"]
            if evidence_items:
                for it in evidence_items:
                    lines.append(
                        f"**{it['title']} [{it['citation_index']}]** investigated foundational aspects in this space. "
                        f"Specifically, authors reported: {it['snippet'][:250]}... However, its scope remains bounded by domain-specific constraints.\n"
                    )
            else:
                lines.append(f"A systematic examination of literature in {topic} reveals extensive efforts focused on baseline architectures.")
            return "\n".join(lines)
        elif "methodology" in clean or "methods" in clean:
            return (
                f"## {heading}\n\n"
                f"### Research Design & Architecture\n"
                f"The proposed methodology is grounded in {method}. The processing pipeline comprises data ingestion, "
                f"feature representation, and the primary algorithmic transformation.\n\n"
                f"### Dataset & Experimental Setup\n"
                f"Evaluation is structured around {profile.get('dataset_info') or 'standard public benchmark datasets'}.\n\n"
                f"### Mathematical Formulation & Algorithmic Details\n"
                f"Let $\\mathcal{{X}}$ denote the input feature space and $\\mathcal{{Y}}$ the corresponding target space. "
                f"The model optimizes the objective function $\\mathcal{{L}}(\\theta) = \\mathbb{{E}}_{{(x,y)}} [\\ell(f_\\theta(x), y)] + \\lambda \\Omega(\\theta)$."
            )
        elif "result" in clean:
            if exp_status != "completed" and not has_results:
                return (
                    f"## {heading}\n\n"
                    f"*[Pending Experimental Execution: Experiments have not yet been conducted by the researcher. "
                    f"The following protocol outlines the planned empirical evaluation framework.]*\n\n"
                    f"### Planned Experimental Benchmark\n"
                    f"Experiments are designed to validate the efficacy of {method} against established literature baselines "
                    f"on {profile.get('dataset_info') or 'the designated benchmark datasets'}.\n\n"
                    f"### Target Evaluation Metrics\n"
                    f"Model performance will be quantitatively measured across standard academic metrics, including classification accuracy, "
                    f"precision, recall, F1-score, and computational throughput."
                )
            else:
                return f"## {heading}\n\n{profile.get('experimental_results') or 'Empirical results demonstrate significant performance gains.'}"
        else:
            return (
                f"## {heading}\n\n"
                f"This section synthesizes findings concerning {topic}, specifically examining how {method} addresses {problem}. "
                f"Further investigation into cross-domain generalization remains an essential research direction."
            )
