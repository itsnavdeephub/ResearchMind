"""Comprehensive Quality, Consistency, Completeness & Integrity Auditors (Step 7).

Provides structured, transparent, non-arbitrary audits for:
1. Scientific Consistency across all 9 cross-section relationships.
2. Citation & Reference checks (unused, duplicates, style, metadata vs. claim support).
3. Experimental Result Integrity (tracing numeric values strictly to Step 5 records).
4. Academic Writing Quality (mechanics, clarity, repetition, transitions, style vs. science).
5. Manuscript Completeness (adapted cleanly to manuscript type without forcing ML sections).
6. Research Integrity findings (without claiming conclusive plagiarism or misconduct).
"""

from __future__ import annotations

import glob
import json
import os
import re
import uuid
from pathlib import Path
from typing import Any

from backend.manuscript.citation_manager import CitationManager
from backend.manuscript.journal_formatter import get_publisher_profile
from backend.manuscript.writing_engine import RESULTS_PENDING_BANNER, extract_actual_results_records

_BASE_STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "using", "into", "their",
    "have", "been", "were", "which", "such", "also", "more", "than", "between",
    "through", "based", "these", "those", "when", "where", "while", "both", "each",
    "only", "over", "under", "across", "within", "without", "among", "during",
    "are", "was", "has", "had", "can", "may", "will", "would", "could", "should",
    "not", "but", "our", "its", "all", "any", "one", "two", "three",
}
_CORPUS_NGRAM_CACHE: dict[str, Any] = {"sig": None, "index": {}, "doc_titles": {}}
_ROMAN_RE = re.compile(r"^(?:X{0,3}(?:IX|IV|V?I{0,3}))$")


def _roman_to_int(token: str) -> int | None:
    tok = (token or "").strip().upper()
    if not tok:
        return None
    if tok.isdigit():
        return int(tok)
    if not _ROMAN_RE.match(tok):
        return None
    vals = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100}
    total = 0
    prev = 0
    for ch in reversed(tok):
        v = vals.get(ch, 0)
        if v < prev:
            total -= v
        else:
            total += v
            prev = v
    return total if total > 0 else None


def _normalize_words(text: str) -> list[str]:
    clean = re.sub(r"\$\$?[^$]+\$\$?", " ", text or "")
    return re.findall(r"(?:\d+(?:\.\d+)?|[a-z0-9]{2,})", clean.lower())


def _is_informative_ngram(words: tuple[str, ...]) -> bool:
    content_tokens = [
        w for w in words
        if w not in _BASE_STOPWORDS and not re.fullmatch(r"\d+(?:\.\d+)?", w)
    ]
    return len(content_tokens) >= 4


def _get_corpus_ngram_index() -> tuple[dict[tuple[str, ...], str], dict[str, str]]:
    """Build or return cached 8-gram index across ingested corpus embeddings."""
    root = Path(__file__).resolve().parents[2]
    emb_files = sorted(glob.glob(str(root / "data" / "embeddings" / "*_embeddings.json")))
    if not emb_files:
        return {}, {}
    sig = (len(emb_files), max(os.path.getmtime(f) for f in emb_files))
    if _CORPUS_NGRAM_CACHE["sig"] == sig:
        return _CORPUS_NGRAM_CACHE["index"], _CORPUS_NGRAM_CACHE["doc_titles"]

    index: dict[tuple[str, ...], str] = {}
    doc_titles: dict[str, str] = {}
    for fp in emb_files:
        try:
            with open(fp, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception:
            continue
        doc_id = Path(fp).stem.replace("_embeddings", "")
        chunks = data if isinstance(data, list) else (data.get("chunks") or [])
        title_hint = (data.get("title") if isinstance(data, dict) else None) or doc_id
        for ch in chunks:
            if not isinstance(ch, dict):
                continue
            if not title_hint or title_hint == doc_id:
                meta = ch.get("metadata") or {}
                if meta.get("title"):
                    title_hint = str(meta["title"])
            txt = ch.get("text") or ch.get("content") or ""
            words = _normalize_words(txt)
            for i in range(max(0, len(words) - 7)):
                ng = tuple(words[i:i + 8])
                if ng not in index and _is_informative_ngram(ng):
                    index[ng] = doc_id
        doc_titles[doc_id] = title_hint
    _CORPUS_NGRAM_CACHE["sig"] = sig
    _CORPUS_NGRAM_CACHE["index"] = index
    _CORPUS_NGRAM_CACHE["doc_titles"] = doc_titles
    return index, doc_titles


def check_section_numbering_sequence(sections: list[dict[str, Any]]) -> dict[str, Any]:
    """Verify body sections have sequential, non-duplicate Roman or Arabic prefixes when numbered."""
    skip_ids = {"title", "abstract", "keywords", "references"}
    seen_nums: list[tuple[str, int, str]] = []
    for sec in sections:
        sid = (sec.get("section_id") or "").strip().lower()
        if sid in skip_ids:
            continue
        content = (sec.get("content") or "").strip()
        first_line = content.splitlines()[0].strip() if content else ""
        stitle = (sec.get("section_title") or "").strip()
        num_val = None
        raw_label = ""
        for cand in (first_line, stitle):
            m = re.match(r"^(?:#{1,6}\s+)?([IVXLCDM]+|\d+)\.\s+", cand)
            if m:
                parsed = _roman_to_int(m.group(1))
                if parsed is not None:
                    num_val = parsed
                    raw_label = m.group(1)
                    break
        if num_val is not None:
            seen_nums.append((sid, num_val, raw_label))

    if not seen_nums:
        return {"valid": True, "numbered_count": 0, "problems": [], "affected_sections": []}

    problems: list[str] = []
    affected: list[str] = []
    freq: dict[int, list[str]] = {}
    for sid, val, raw in seen_nums:
        freq.setdefault(val, []).append(f"{sid} ({raw})")
    for val, sids in freq.items():
        if len(sids) > 1:
            problems.append(f"Duplicate section number {val}: {', '.join(sids)}")
            affected.extend(s.split()[0] for s in sids)

    expected = 1
    for sid, val, raw in seen_nums:
        if val != expected:
            problems.append(f"Section '{sid}' uses number '{raw}' ({val}) where {expected} was expected")
            if sid not in affected:
                affected.append(sid)
        expected += 1

    return {
        "valid": len(problems) == 0,
        "numbered_count": len(seen_nums),
        "sequence": [(sid, raw) for sid, _, raw in seen_nums],
        "problems": problems,
        "affected_sections": affected,
    }


def find_unresolved_placeholders(
    sections: list[dict[str, Any]],
    manuscript: dict[str, Any] | None = None,
) -> list[dict[str, str]]:
    """Detect verification placeholders, TBD/TODO tags, and Results-pending contradictions."""
    findings: list[dict[str, str]] = []
    actual_records = extract_actual_results_records(manuscript or {}) if manuscript else []
    results_sec = next(
        (s for s in sections if "result" in (s.get("section_id") or "").lower()),
        None,
    )
    results_has_tables_or_metrics = bool(
        results_sec
        and results_sec.get("content")
        and ("|" in results_sec["content"] or re.search(r"\b\d+(?:\.\d+)?%", results_sec["content"]))
    )

    for sec in sections:
        sid = sec.get("section_id") or ""
        if sid == "references":
            continue
        content = sec.get("content") or ""
        m_req = re.search(r"\[Requires researcher verification[^\]]*\]", content, re.I)
        if m_req:
            findings.append({
                "section_id": sid,
                "section_title": sec.get("section_title") or sid,
                "snippet": m_req.group(0),
                "reason": "Unresolved researcher verification placeholder remains in draft prose.",
            })
        m_todo = re.search(r"(\[Citation Needed\]|\b(?:TODO|TBD)\b)", content)
        if m_todo:
            findings.append({
                "section_id": sid,
                "section_title": sec.get("section_title") or sid,
                "snippet": m_todo.group(0),
                "reason": "Draft placeholder marker (TODO/TBD/[Citation Needed]) remains in manuscript.",
            })
        if (actual_records or results_has_tables_or_metrics) and RESULTS_PENDING_BANNER.lower() in content.lower():
            findings.append({
                "section_id": sid,
                "section_title": sec.get("section_title") or sid,
                "snippet": RESULTS_PENDING_BANNER,
                "reason": "Section states results are pending while experimental tables/metrics are present in the manuscript.",
            })
    return findings


def _tok(txt: str) -> set[str]:
    stop = {
        "the", "and", "for", "with", "that", "this", "from", "using", "into", "paper",
        "study", "research", "approach", "method", "based", "model", "data", "results",
        "analysis", "proposed", "across", "evaluate", "evaluation",
    }
    return {w.lower() for w in re.findall(r"[a-zA-Z0-9_-]{4,}", txt or "") if w.lower() not in stop}


def _make_issue(
    category: str,
    code: str,
    severity: str,
    affected_sections: list[str],
    problem_description: str,
    explanation: str,
    suggested_correction: str,
    affected_text: str = "",
    supporting_evidence: list[Any] | None = None,
    status: str = "failed",
    suggested_replacement: dict[str, str] | None = None,
) -> dict[str, Any]:
    return {
        "issue_id": f"iss_{uuid.uuid4().hex[:8]}",
        "category": category,
        "code": code,
        "severity": severity,  # critical | high | medium | low | info
        "status": status,      # failed | unresolved | passed | not_applicable
        "affected_sections": affected_sections,
        "affected_text": affected_text[:400],
        "problem_description": problem_description,
        "supporting_evidence": supporting_evidence or [],
        "explanation": explanation,
        "suggested_correction": suggested_correction,
        "suggested_replacement": suggested_replacement,
        "review_status": "pending",  # pending | reviewed | applied | dismissed
        "review_note": "",
        "reviewed_by": None,
        "reviewed_at": None,
    }


def _find_section_by_keywords(sections: list[dict[str, Any]], keywords: tuple[str, ...]) -> dict[str, Any] | None:
    for s in sections:
        sid = (s.get("section_id") or "").lower()
        title = (s.get("section_title") or "").lower()
        if any(k in sid or k in title for k in keywords):
            return s
    return None


def audit_scientific_consistency(manuscript: dict[str, Any]) -> dict[str, Any]:
    """Check all 9 cross-section scientific relationships and emit actionable issues."""
    sections = manuscript.get("sections") or []
    issues: list[dict[str, Any]] = []
    checks: list[dict[str, Any]] = []

    prob_sec = _find_section_by_keywords(sections, ("problem",))
    intro_sec = _find_section_by_keywords(sections, ("introduction",))
    abstract_sec = _find_section_by_keywords(sections, ("abstract",))
    meth_sec = _find_section_by_keywords(sections, ("methodology", "methods", "proposed technique"))
    res_sec = _find_section_by_keywords(sections, ("result", "findings", "preliminary experiments"))
    disc_sec = _find_section_by_keywords(sections, ("discussion",))
    conc_sec = _find_section_by_keywords(sections, ("conclusion",))

    prob_txt = (prob_sec.get("content") if prob_sec else "") or str(manuscript.get("problem_statement") or "")
    objs_list = (manuscript.get("refined_rq_objectives") or {}).get("research_objectives") or manuscript.get("research_objectives") or []
    objs_txt = " ".join(str(o.get("objective_text") if isinstance(o, dict) else o) for o in objs_list)
    rqs_list = (manuscript.get("refined_rq_objectives") or {}).get("research_questions") or manuscript.get("research_questions") or []
    rqs_txt = " ".join(str(r.get("question_text") if isinstance(r, dict) else r) for r in rqs_list)
    hyps = manuscript.get("accepted_hypotheses") or [
        h for h in (manuscript.get("hypotheses") or []) if h.get("approval_status") == "accepted"
    ]
    hyps_txt = " ".join(str(h.get("hypothesis_statement") or "") for h in hyps)
    meth_txt = (meth_sec.get("content") if meth_sec else "") or str(manuscript.get("proposed_methodology") or "")
    exps = manuscript.get("experiment_designs") or []
    exp_txt = " ".join(
        f"{e.get('experiment_title', '')} {e.get('experiment_objective', '')} {e.get('research_methodology', '')}"
        for e in exps
    )
    actual_results = extract_actual_results_records(manuscript)
    has_actual = len(actual_results) > 0
    res_txt = (res_sec.get("content") if res_sec else "") or ""
    disc_txt = (disc_sec.get("content") if disc_sec else "") or ""
    conc_txt = (conc_sec.get("content") if conc_sec else "") or ""
    abs_txt = (abstract_sec.get("content") if abstract_sec else "") or ""

    def _add_pair(name: str, t1: str, t2: str, sec_ids: list[str], code: str, desc: str, fix: str, allow_na: bool = False):
        if not t1.strip() or not t2.strip():
            checks.append({
                "relationship": name,
                "status": "not_applicable" if allow_na else "unresolved",
                "detail": "One or both artifacts are not yet drafted.",
            })
            return
        tok1, tok2 = _tok(t1), _tok(t2)
        ok = True if (not tok1 or not tok2 or bool(tok1 & tok2)) else False
        checks.append({"relationship": name, "status": "passed" if ok else "failed"})
        if not ok:
            issues.append(_make_issue(
                category="scientific_consistency",
                code=code,
                severity="high",
                affected_sections=sec_ids,
                affected_text=t2[:220],
                problem_description=desc,
                explanation=f"{name} exhibits minimal shared key terminology or objectives, indicating conceptual drift.",
                suggested_correction=fix,
            ))

    _add_pair(
        "Research Problem ↔ Objectives",
        prob_txt, objs_txt, ["problem-statement", "introduction"],
        "PROBLEM_OBJECTIVES_MISMATCH",
        "Research objectives do not align cleanly with the stated research problem.",
        "Revise the objectives or problem statement so each objective directly targets the core bottleneck.",
    )
    _add_pair(
        "Research Objectives ↔ Questions",
        objs_txt, rqs_txt, ["introduction", "research-questions"],
        "OBJECTIVES_RQ_MISMATCH",
        "Research questions appear disconnected from stated research objectives.",
        "Map each research question 1-to-1 to a manuscript objective.",
        allow_na=True,
    )
    _add_pair(
        "Questions ↔ Hypotheses",
        rqs_txt, hyps_txt, ["hypotheses"],
        "RQ_HYPOTHESIS_MISMATCH",
        "Approved hypotheses diverge conceptually from the manuscript research questions.",
        "Refine hypothesis statements in Step 4 so each directly operationalizes a stated research question.",
        allow_na=True,
    )
    _add_pair(
        "Hypotheses ↔ Methodology",
        hyps_txt, meth_txt, ["proposed-methodology"],
        "HYPOTHESIS_METHODOLOGY_MISMATCH",
        "Proposed methodology does not describe how the approved hypotheses are tested.",
        "Update the Methodology section to include the independent/dependent variables and design linked to your hypotheses.",
        allow_na=True,
    )
    _add_pair(
        "Methodology ↔ Experiment Configurations",
        meth_txt, exp_txt, ["proposed-methodology"],
        "METHODOLOGY_EXPCONFIG_MISMATCH",
        "Step 5 experiment configuration diverges from the Methodology section text.",
        "Synchronize datasets, models, and metrics between Step 5 Experiment Design and the Methodology section.",
        allow_na=True,
    )

    # 6. Experiment Configurations <-> Recorded Results
    metric_rx = re.compile(r"\b(?:accuracy|precision|recall|f1|f1-score|roc-auc|auc|qwk|kappa|rmse|mae)\b|\bp\s*<\s*0\.0\d+", re.I)
    if res_txt.strip() and not has_actual and re.search(r"\b\d+\.\d+%?|\bp\s*<\s*0\.0\d+", res_txt):
        if metric_rx.search(res_txt) and "results pending" not in res_txt.lower():
            checks.append({"relationship": "Experiment Configurations ↔ Recorded Results", "status": "failed"})
            issues.append(_make_issue(
                category="scientific_consistency",
                code="RESULTS_EXCEED_RECORDS",
                severity="critical",
                affected_sections=[res_sec.get("section_id") if res_sec else "results"],
                affected_text=res_txt[:220],
                problem_description="Results section reports quantitative values with zero corresponding Step 5 experiment execution records.",
                explanation="Scientific integrity requires all reported numbers to trace to executed or researcher-provided records.",
                suggested_correction="Record actual experiment results in Step 5 or replace unsupported numbers with 'Results pending — no verified experimental results available.'",
            ))
        else:
            checks.append({"relationship": "Experiment Configurations ↔ Recorded Results", "status": "passed"})
    elif has_actual and res_txt.strip():
        checks.append({"relationship": "Experiment Configurations ↔ Recorded Results", "status": "passed"})
    else:
        checks.append({"relationship": "Experiment Configurations ↔ Recorded Results", "status": "unresolved" if exps else "not_applicable"})

    # 7. Results <-> Discussion
    if disc_txt.strip() and not has_actual and re.search(r"\b\d+\.\d+%|\bp\s*<\s*0\.0\d+", disc_txt):
        checks.append({"relationship": "Results ↔ Discussion", "status": "failed"})
        issues.append(_make_issue(
            category="scientific_consistency",
            code="DISCUSSION_CONTRADICTS_PENDING_RESULTS",
            severity="high",
            affected_sections=[disc_sec.get("section_id") if disc_sec else "discussion"],
            affected_text=disc_txt[:220],
            problem_description="Discussion claims numerical empirical improvements even though Results contain no executed experiment data.",
            explanation="Discussion must only interpret findings that are actually present in Results.",
            suggested_correction="Reframe Discussion around expected theoretical implications and limitations until experiments execute.",
        ))
    else:
        _add_pair(
            "Results ↔ Discussion",
            res_txt, disc_txt, ["results-and-experimental-analysis", "discussion"],
            "RESULTS_DISCUSSION_DRIFT",
            "Discussion does not align with reported Results.",
            "Ensure Discussion directly interprets the findings and limitations of Results.",
            allow_na=True,
        )

    # 8. Discussion <-> Conclusion
    _add_pair(
        "Discussion ↔ Conclusion",
        disc_txt, conc_txt, ["discussion", "conclusion"],
        "DISCUSSION_CONCLUSION_MISMATCH",
        "Conclusion introduces claims not supported by Discussion.",
        "Align Conclusion strictly with substantiated Discussion takeaways and Research Objectives.",
        allow_na=True,
    )

    # 9. Abstract <-> Manuscript Findings / Objectives
    if abs_txt.strip() and not has_actual and re.search(r"\b\d+\.\d+%|\bachieved\s+\d+", abs_txt, re.I):
        checks.append({"relationship": "Abstract ↔ Manuscript Findings", "status": "failed"})
        issues.append(_make_issue(
            category="scientific_consistency",
            code="ABSTRACT_FABRICATED_FINDINGS",
            severity="critical",
            affected_sections=["abstract"],
            affected_text=abs_txt[:220],
            problem_description="Abstract reports numeric experimental outcomes while no verified experimental results exist.",
            explanation="Abstract summaries must remain consistent with manuscript experimental status.",
            suggested_correction="Replace numerical claims in Abstract with objective status summary until experiments complete.",
        ))
    else:
        _add_pair(
            "Abstract ↔ Manuscript Findings",
            abs_txt, (res_txt or meth_txt or objs_txt), ["abstract"],
            "ABSTRACT_FINDINGS_MISMATCH",
            "Abstract deviates from manuscript methodology/findings.",
            "Synchronize Abstract summary with core methodology and verified findings.",
            allow_na=True,
        )

    return {
        "status": "failed" if any(c["status"] == "failed" for c in checks) else (
            "unresolved" if any(c["status"] == "unresolved" for c in checks) else "passed"
        ),
        "checks": checks,
        "issues": issues,
    }


def audit_citations_and_references(
    manuscript: dict[str, Any],
    citation_manager: CitationManager,
    evidence_items_by_section: dict[str, list[dict[str, Any]]] | None = None,
) -> dict[str, Any]:
    """Audit citation usage, duplicates, unused refs, DOI authenticity, style, and claim-source relevance."""
    sections = manuscript.get("sections") or []
    sources = citation_manager.get_all_sources()
    issues: list[dict[str, Any]] = []

    pub_profile = get_publisher_profile(manuscript.get("target_publisher"), manuscript.get("target_journal"))
    expected_style = pub_profile.get("citation_style", "ieee")

    # Track cited indices across non-reference sections
    cited_anywhere: set[int] = set()
    author_year_detected = False
    for sec in sections:
        if sec.get("section_id") == "references":
            continue
        content = sec.get("content") or ""
        cited_anywhere.update(citation_manager.extract_cited_indices(content))
        if re.search(r"\([A-Z][a-z]+(?:\s+et al\.)?,\s*(?:19|20)\d{2}\)", content):
            author_year_detected = True

    # 1. Duplicate reference check
    seen_titles: dict[str, int] = {}
    seen_dois: dict[str, int] = {}
    duplicate_indices: list[int] = []
    for s in sources:
        idx = s.get("index")
        nt = re.sub(r"[^a-z0-9]", "", (s.get("title") or "").lower())
        doi = (s.get("doi") or "").strip().lower()
        if nt and nt in seen_titles:
            duplicate_indices.append(idx)
            issues.append(_make_issue(
                category="citation_reference",
                code="DUPLICATE_REFERENCE",
                severity="medium",
                affected_sections=["references"],
                affected_text=f"[{idx}] {s.get('title')}",
                problem_description=f"Reference [{idx}] duplicates Reference [{seen_titles[nt]}].",
                explanation="Duplicate bibliography entries violate academic citation hygiene.",
                suggested_correction=f"Merge citation [{idx}] into [{seen_titles[nt]}] and re-index in-text citations.",
            ))
        elif nt:
            seen_titles[nt] = idx
        if doi and doi in seen_dois:
            if idx not in duplicate_indices:
                duplicate_indices.append(idx)
                issues.append(_make_issue(
                    category="citation_reference",
                    code="DUPLICATE_DOI",
                    severity="medium",
                    affected_sections=["references"],
                    affected_text=f"[{idx}] DOI {doi}",
                    problem_description=f"Duplicate DOI '{doi}' shared by references [{seen_dois[doi]}] and [{idx}].",
                    explanation="Same DOI registered twice in manuscript bibliography.",
                    suggested_correction="Remove duplicate bibliographic record.",
                ))
        elif doi:
            seen_dois[doi] = idx

    # 2. Unused registered references
    unused_indices = [s["index"] for s in sources if s["index"] not in cited_anywhere]
    if unused_indices and any((s.get("content") or "").strip() for s in sections if s.get("section_id") != "references"):
        issues.append(_make_issue(
            category="citation_reference",
            code="UNUSED_REFERENCES",
            severity="low",
            affected_sections=["references"],
            affected_text=", ".join(f"[{i}]" for i in unused_indices),
            problem_description=f"Registered references {unused_indices} are never cited in any manuscript section.",
            explanation="Academic journals require every bibliography entry to appear in the body text.",
            suggested_correction="Either cite relevant sources inline where appropriate or prune unused entries from References.",
        ))

    # 3. Missing source for in-text citations (registry & rendered References list)
    missing_sources = [idx for idx in sorted(cited_anywhere) if citation_manager.get_by_index(idx) is None]
    if missing_sources:
        issues.append(_make_issue(
            category="citation_reference",
            code="MISSING_REFERENCE_FOR_CITATION",
            severity="critical",
            affected_sections=["references"],
            affected_text=", ".join(f"[{i}]" for i in missing_sources),
            problem_description=f"In-text citations {missing_sources} have no matching bibliographic record.",
            explanation="Unregistered numeric citations may reflect hallucinated or stripped references.",
            suggested_correction="Verify the intended literature source and register its DOI/metadata, or remove the dangling citation.",
        ))

    ref_sec = next((s for s in sections if (s.get("section_id") or "") == "references"), None)
    if ref_sec and (ref_sec.get("content") or "").strip():
        rendered_indices = {
            int(m) for m in re.findall(r"(?m)^\s*\[(\d+)\]\s+", ref_sec.get("content") or "")
        }
        dangling_rendered = sorted(cited_anywhere - rendered_indices) if rendered_indices else []
        if dangling_rendered:
            issues.append(_make_issue(
                category="citation_reference",
                code="DANGLING_RENDERED_REFERENCE",
                severity="critical",
                affected_sections=["references"],
                affected_text=", ".join(f"[{i}]" for i in dangling_rendered),
                problem_description=f"In-text citations {dangling_rendered} are missing from the rendered References section.",
                explanation="The body cites reference indices not present in the manuscript bibliography, creating unresolved dangling citations.",
                suggested_correction="Re-render the References section from verified sources or remove/re-index dangling body citations.",
            ))

    # 4. Distinguish Metadata Authenticity vs Claim Support & Relevance
    verified_metadata_refs = []
    unverified_refs = []
    invalid_doi_refs = []
    for s in sources:
        idx = s["index"]
        rv = citation_manager.get_reference_verification(idx)
        if not rv:
            unverified_refs.append(idx)
        elif rv.get("authentic") is True:
            verified_metadata_refs.append(idx)
        else:
            invalid_doi_refs.append(idx)
            issues.append(_make_issue(
                category="citation_reference",
                code="INVALID_OR_UNAUTHENTIC_REFERENCE",
                severity="critical",
                affected_sections=["references"],
                affected_text=f"[{idx}] {s.get('title')} (DOI: {s.get('doi') or 'None'})",
                problem_description=f"Reference [{idx}] failed registry authenticity verification ({rv.get('doi_status', 'unverified')}).",
                explanation="Real DOI/metadata could not be confirmed in academic registries (OpenAlex/CrossRef/local corpus).",
                suggested_correction="Correct the DOI/title/authors from publisher metadata or replace with a verified source.",
            ))

    # 5. Claim-to-source relevance check (a real paper does not automatically support unrelated claims)
    irrelevant_citations: list[dict[str, Any]] = []
    verified_claim_support = 0
    partially_supported_claims = 0
    unsupported_claims = 0
    unresolved_claims = 0

    for sec in sections:
        sid = sec.get("section_id") or ""
        for claim in sec.get("claims") or []:
            cid = claim.get("claim_id")
            c_txt = claim.get("claim_text") or ""
            rep = citation_manager.get_claim_verification(cid) if cid else None
            verdict = (rep.get("verdict") if rep else claim.get("verification_status") or "UNRESOLVED").upper()
            if verdict == "SUPPORTED":
                verified_claim_support += 1
            elif verdict == "PARTIALLY_SUPPORTED":
                partially_supported_claims += 1
            elif verdict == "CONTRADICTED":
                unsupported_claims += 1
            elif verdict in ("UNRESOLVED", "UNVERIFIED", "PENDING"):
                unresolved_claims += 1

            # Check topical/semantic overlap against cited source title + snippet even if reference metadata is authentic
            for cidx in claim.get("cited_indices") or []:
                src = citation_manager.get_by_index(cidx)
                if not src:
                    continue
                src_text = f"{src.get('title', '')} {src.get('snippet', '')}"
                c_toks = _tok(c_txt)
                s_toks = _tok(src_text)
                if len(c_toks) >= 3 and len(s_toks) >= 3 and len(c_toks & s_toks) == 0 and verdict != "SUPPORTED":
                    irrelevant_citations.append({"claim_id": cid, "citation_index": cidx, "section_id": sid})
                    issues.append(_make_issue(
                        category="citation_reference",
                        code="REAL_REFERENCE_IRRELEVANT_TO_CLAIM",
                        severity="high",
                        affected_sections=[sid],
                        affected_text=c_txt[:220],
                        supporting_evidence=[{"citation_index": cidx, "title": src.get("title"), "doi": src.get("doi")}],
                        problem_description=f"Cited reference [{cidx}] ('{src.get('title')}') shows zero conceptual overlap with this claim.",
                        explanation="An authentic reference record does NOT support an unrelated scientific claim.",
                        suggested_correction=f"Verify whether [{cidx}] actually supports this statement or replace with topically relevant evidence.",
                    ))

    # 6. Style consistency warning
    if expected_style == "ieee" and author_year_detected:
        issues.append(_make_issue(
            category="citation_reference",
            code="CITATION_STYLE_MIXED",
            severity="low",
            affected_sections=[],
            problem_description="Author-year citations detected while target publisher expects IEEE numeric style [N].",
            explanation="Mixed citation formats violate publisher formatting rules.",
            suggested_correction="Standardize all in-text citations to IEEE numbered brackets [1], [2].",
        ))

    status = "failed" if any(i["severity"] in ("critical", "high") for i in issues) else (
        "unresolved" if (unverified_refs and cited_anywhere) else "passed"
    )
    return {
        "status": status,
        "summary": {
            "total_references": len(sources),
            "cited_in_text": len(cited_anywhere),
            "unused_references": unused_indices,
            "duplicate_references": duplicate_indices,
            "verified_reference_metadata": verified_metadata_refs,
            "unverified_references": unverified_refs,
            "invalid_doi_references": invalid_doi_refs,
            "verified_claim_support_count": verified_claim_support,
            "partially_supported_claims_count": partially_supported_claims,
            "unsupported_or_contradicted_count": unsupported_claims,
            "unresolved_claims_count": unresolved_claims,
            "irrelevant_citation_links": irrelevant_citations,
        },
        "issues": issues,
    }


def audit_experimental_results_integrity(manuscript: dict[str, Any]) -> dict[str, Any]:
    """Verify every numerical/experimental claim in Results/Abstract/Discussion against Step 5 actual records."""
    actual_records = extract_actual_results_records(manuscript)
    has_actual = len(actual_records) > 0
    sections = manuscript.get("sections") or []
    issues: list[dict[str, Any]] = []

    # Collect all genuine recorded numbers as string tokens
    recorded_numbers: set[str] = set()
    for rec in actual_records:
        raw_str = (
            str(rec.get("metrics") or "") + " " +
            str(rec.get("metrics_text") or "") + " " +
            str(rec.get("notes") or "") + " " +
            str(rec.get("summary") or "")
        )
        recorded_numbers.update(re.findall(r"\b\d+(?:\.\d+)?%?\b", raw_str))

    metric_num_rx = re.compile(
        r"(?:accuracy|precision|recall|macro[\s-]f1|f1-score|f1|f-score|auc|roc-auc|pr-auc|mrr|ndcg|qwk|kappa|rmse|mae|r-squared|latency|hallucination[\s-]rate|p\s*[<>=])"
        r"[\s\*:]*(?:[:=]|of|is|was|reached?|scores?|values?\s*of|\*\*|\band\b|\bat\b)\s*"
        r"(\d+(?:\.\d+)?%?)",
        re.I,
    )
    exp_status = manuscript.get("experimental_status") or "planned"

    for sec in sections:
        sid = sec.get("section_id") or ""
        title = (sec.get("section_title") or "").lower()
        content = sec.get("content") or ""
        if not content.strip():
            continue

        if any(k in title for k in ("result", "abstract", "discussion", "conclusion")):
            # Sanitize parameter cutoffs (@5, @10), Table/Figure numbers, and citation brackets
            clean_content = re.sub(r"@[0-9]+", "", content)
            clean_content = re.sub(r"\bat\s+[0-9]+\b", "", clean_content, flags=re.I)
            clean_content = re.sub(r"\b(?:Table|Fig(?:ure)?\.?)\s+[0-9IVXLCDM]+", "", clean_content, flags=re.I)
            clean_content = re.sub(r"\[\d+\]", "", clean_content)

            found_vals = metric_num_rx.findall(clean_content)
            if found_vals and not has_actual and "results pending" not in content.lower():
                issues.append(_make_issue(
                    category="experimental_result_integrity",
                    code="UNVERIFIED_EXPERIMENTAL_NUMBERS",
                    severity="critical",
                    affected_sections=[sid],
                    affected_text=content[:240],
                    problem_description=f"Quantitative experimental numbers ({', '.join(found_vals[:4])}) appear in '{sec.get('section_title')}' with no genuine Step 5 experiment records.",
                    explanation="No executed runner output or researcher-recorded experiment metrics exist in this manuscript.",
                    suggested_correction="Record genuine experiment results in Step 5 or replace unverified values with 'Results pending — no verified experimental results available.'",
                ))
            elif found_vals and has_actual and recorded_numbers:
                untraced = [v for v in found_vals if v.rstrip("%") not in {n.rstrip("%") for n in recorded_numbers}]
                if untraced:
                    issues.append(_make_issue(
                        category="experimental_result_integrity",
                        code="RESULTS_INCONSISTENT_WITH_RECORDS",
                        severity="critical",
                        affected_sections=[sid],
                        affected_text=content[:240],
                        supporting_evidence=actual_records[:2],
                        problem_description=f"Reported metrics ({', '.join(untraced[:4])}) do not match recorded Step 5 experiment values ({', '.join(sorted(recorded_numbers)[:6])}).",
                        explanation="Manuscript numbers must strictly match logged execution outputs or researcher-provided records.",
                        suggested_correction="Reconcile manuscript figures strictly against Step 5 recorded metrics.",
                    ))

    if exp_status != "completed" and not has_actual:
        res_sec = _find_section_by_keywords(sections, ("result",))
        if res_sec and not (res_sec.get("content") or "").strip():
            issues.append(_make_issue(
                category="experimental_result_integrity",
                code="RESULTS_REQUIRES_EXECUTION_DATA",
                severity="info",
                affected_sections=[res_sec.get("section_id") or "results"],
                status="unresolved",
                problem_description="Experiments are marked incomplete; the Results section requires genuine experimental execution or researcher-supplied data.",
                explanation="Drafting quantitative Results is blocked until genuine metrics are recorded.",
                suggested_correction="Complete experiment execution and record actual results in Step 5.",
            ))

    status = "failed" if any(i["status"] == "failed" for i in issues) else (
        "unresolved" if any(i["status"] == "unresolved" for i in issues) else "passed"
    )
    return {
        "status": status,
        "has_actual_records": has_actual,
        "recorded_metrics_tokens": sorted(list(recorded_numbers)),
        "issues": issues,
    }


def audit_writing_quality(manuscript: dict[str, Any]) -> dict[str, Any]:
    """Check grammar/spelling/clarity/tone/transitions/repetition cleanly separated from scientific correctness."""
    sections = manuscript.get("sections") or []
    issues: list[dict[str, Any]] = []
    common_typos = {
        "teh": "the", "recieve": "receive", "seperate": "separate",
        "occured": "occurred", "definately": "definitely", "experiement": "experiment",
        "performace": "performance", "algoritm": "algorithm",
    }

    for sec in sections:
        sid = sec.get("section_id") or ""
        if sid in ("title", "keywords", "references"):
            continue
        content = sec.get("content") or ""
        if not content.strip():
            continue

        # 1. Informal / non-academic phrasing & contractions
        informal = re.findall(r"\b(?:don't|won't|can't|isn't|a lot of|very good|pretty good|kind of|sort of|stuff)\b", content, re.I)
        if informal:
            issues.append(_make_issue(
                category="academic_writing_quality",
                code="INFORMAL_ACADEMIC_TONE",
                severity="low",
                affected_sections=[sid],
                affected_text=", ".join(informal[:3]),
                problem_description=f"Informal phrasing or contractions ({', '.join(informal[:3])}) in '{sec.get('section_title')}'.",
                explanation="Academic journals expect formal phrasing without conversational contractions.",
                suggested_correction="Use Academic Writing Improvement (Step 6) to formalize phrasing while keeping scientific meaning identical.",
            ))

        # 2. Repeated consecutive words & common typos
        dup_words = re.findall(r"\b([a-zA-Z]+)\s+\1\b", content, re.I)
        found_typos = [t for t in common_typos if re.search(rf"\b{t}\b", content, re.I)]
        if dup_words or found_typos:
            issues.append(_make_issue(
                category="academic_writing_quality",
                code="SPELLING_OR_DUPLICATE_WORDS",
                severity="low",
                affected_sections=[sid],
                affected_text=", ".join(dup_words + found_typos),
                problem_description=f"Mechanical text issues detected: {', '.join(dup_words + found_typos)}.",
                explanation="Typographical or duplicated-word errors reduce readability.",
                suggested_correction="Fix misspelled words or remove repeated consecutive tokens.",
            ))

        # 3. Clarity: overly long sentences (> 55 words)
        prose_lines = [ln.strip() for ln in content.splitlines() if ln.strip() and not ln.strip().startswith(("|", "-", "*", "#", ">"))]
        clean_prose = " ".join(prose_lines)
        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", clean_prose) if s.strip()]
        long_sents = [s for s in sentences if len(s.split()) > 55]
        if long_sents:
            issues.append(_make_issue(
                category="academic_writing_quality",
                code="VERBOSE_LONG_SENTENCE",
                severity="low",
                affected_sections=[sid],
                affected_text=long_sents[0][:200],
                problem_description=f"{len(long_sents)} sentence(s) exceed 55 words in '{sec.get('section_title')}'.",
                explanation="Excessively long sentences hurt readability and logical transitions.",
                suggested_correction="Split long sentences and insert explicit logical transition markers.",
            ))

    return {
        "status": "failed" if any(i["severity"] in ("high", "critical") for i in issues) else ("passed" if not issues else "warnings_only"),
        "note": "Stylistic recommendations are separated from scientific correctness findings.",
        "issues": issues,
    }


def audit_completeness(manuscript: dict[str, Any]) -> dict[str, Any]:
    """Validate required sections according to manuscript type without forcing irrelevant ML sections."""
    paper_type = (manuscript.get("paper_type") or "Original Research Paper").lower()
    method_text = (manuscript.get("proposed_methodology") or "").lower()
    is_non_empirical_or_qual = any(
        k in (paper_type + " " + method_text)
        for k in ("review", "survey", "qualitative", "systematic literature")
    )

    sections = manuscript.get("sections") or []
    present_text = {s.get("section_id"): (s.get("content") or "").strip() for s in sections}

    required_groups: list[tuple[str, tuple[str, ...], bool]] = [
        ("Abstract", ("abstract",), True),
        ("Keywords", ("keywords",), True),
        ("Introduction", ("introduction",), True),
        ("Literature Review / Related Work", ("related-work", "literature", "thematic-analysis", "search-strategy"), True),
        ("Methodology / Review Method", ("methodology", "methods", "review-methodology", "proposed-technique", "mathematical"), True),
        ("Results", ("result", "preliminary-experiments"), not is_non_empirical_or_qual),
        ("Discussion", ("discussion",), True),
        ("Limitations", ("limitation",), True),
        ("Conclusion", ("conclusion",), True),
        ("References", ("references",), True),
    ]

    checks: list[dict[str, Any]] = []
    issues: list[dict[str, Any]] = []

    for label, id_keys, required in required_groups:
        if not required:
            checks.append({"section": label, "status": "not_applicable", "detail": f"Not forced for {manuscript.get('paper_type')}"})
            continue
        matched = [sid for sid, txt in present_text.items() if any(k in sid for k in id_keys)]
        if not matched:
            checks.append({"section": label, "status": "failed", "detail": "Section missing from paper structure"})
            issues.append(_make_issue(
                category="manuscript_completeness",
                code="MISSING_REQUIRED_SECTION",
                severity="high",
                affected_sections=[],
                problem_description=f"Required section '{label}' is missing for paper type '{manuscript.get('paper_type')}'.",
                explanation="Target manuscript structure expects this section.",
                suggested_correction=f"Regenerate structure or add section '{label}'.",
            ))
        elif not any(present_text[m] for m in matched):
            checks.append({"section": label, "status": "unresolved", "detail": "Section present in structure but content is empty"})
            issues.append(_make_issue(
                category="manuscript_completeness",
                code="EMPTY_REQUIRED_SECTION",
                severity="medium",
                affected_sections=matched,
                status="unresolved",
                problem_description=f"Section '{label}' ({matched[0]}) has not been drafted yet.",
                explanation="Manuscript cannot be considered complete while required sections remain blank.",
                suggested_correction=f"Draft '{label}' in Section Drafting Studio.",
            ))
        else:
            checks.append({"section": label, "status": "passed"})

    # Figure & Table caption cross-reference check
    full_body = "\n".join(txt for sid, txt in present_text.items() if sid != "references")
    fig_refs = set(re.findall(r"\bFigure\s+(\d+)\b", full_body, re.I))
    tab_refs = set(re.findall(r"\bTable\s+(\d+)\b", full_body, re.I))
    fig_caps = set(re.findall(r"(?:Figure|Fig\.?)\s+(\d+)\s*:", full_body, re.I))
    tab_caps = set(re.findall(r"Table\s+(\d+)\s*:", full_body, re.I))
    missing_caps = sorted([f"Figure {n}" for n in (fig_refs - fig_caps)] + [f"Table {n}" for n in (tab_refs - tab_caps)])
    if missing_caps:
        issues.append(_make_issue(
            category="manuscript_completeness",
            code="MISSING_FLOAT_CAPTIONS",
            severity="low",
            affected_sections=[],
            affected_text=", ".join(missing_caps),
            problem_description=f"In-text references ({', '.join(missing_caps)}) lack matching captions ('Figure N:' / 'Table N:').",
            explanation="Referenced figures and tables should include numbered captions.",
            suggested_correction="Add descriptive captions matching each referenced Figure/Table number.",
        ))

    # Section numbering sequence & duplicate check
    num_res = check_section_numbering_sequence(sections)
    if num_res.get("numbered_count", 0) > 0:
        if num_res["valid"]:
            checks.append({"section": "Section Numbering Sequence", "status": "passed"})
        else:
            checks.append({
                "section": "Section Numbering Sequence",
                "status": "failed",
                "detail": "; ".join(num_res["problems"][:3]),
            })
            issues.append(_make_issue(
                category="manuscript_completeness",
                code="SECTION_NUMBERING_DISORDER",
                severity="high",
                affected_sections=num_res["affected_sections"],
                affected_text="; ".join(num_res["problems"][:3]),
                problem_description=f"Section headings have out-of-order or duplicate numbering ({'; '.join(num_res['problems'][:2])}).",
                explanation="Conference and journal reviewers expect strictly sequential section numbering (I, II, III, ... or 1, 2, 3, ...).",
                suggested_correction="Renumber section headings sequentially from I/1 onward without gaps or duplicates.",
            ))

    status = "failed" if any(c["status"] == "failed" for c in checks) else (
        "unresolved" if any(c["status"] == "unresolved" for c in checks) else "passed"
    )
    return {
        "status": status,
        "checks": checks,
        "issues": issues,
    }


def audit_research_integrity(
    manuscript: dict[str, Any],
    citation_manager: CitationManager,
    citation_audit: dict[str, Any],
    results_audit: dict[str, Any],
) -> dict[str, Any]:
    """Run conservative integrity checks (overlap warnings, disclosures, provenance) without misconduct claims."""
    issues: list[dict[str, Any]] = []
    sections = manuscript.get("sections") or []
    sources = citation_manager.get_all_sources()

    # 1. Target journal disclosures
    pub_profile = get_publisher_profile(manuscript.get("target_publisher"), manuscript.get("target_journal"))
    req_secs = " ".join(pub_profile.get("required_sections") or []).lower()
    decls_text = " ".join(
        f"{dk.replace('_', ' ')} {dv}" for dk, dv in (manuscript.get("declarations") or {}).items() if dv
    ).lower()
    all_sec_text = (
        " ".join((s.get("section_title") or "") + " " + (s.get("content") or "") for s in sections).lower()
        + " " + decls_text
    )
    if any(d in req_secs for d in ("declaration", "competing interest", "data availability")) and not any(
        d in all_sec_text for d in ("data availability", "competing interest", "conflict of interest", "ethics")
    ):
        issues.append(_make_issue(
            category="research_integrity",
            code="MISSING_JOURNAL_DISCLOSURE",
            severity="medium",
            affected_sections=["conclusion"],
            problem_description=f"Target publisher '{pub_profile.get('name')}' requires disclosures (Data Availability / Competing Interest / Ethics) not found in the manuscript.",
            explanation="Publisher compliance requires explicit conflict/data statements prior to submission.",
            suggested_correction="Add Data Availability and Competing Interest declarations before References.",
        ))

    # 2. Potential high text overlap with source excerpts & corpus index (advisory human review ONLY — NEVER claims plagiarism)
    corpus_index, doc_titles = _get_corpus_ngram_index()
    sec_norm_tokens: dict[str, list[str]] = {}
    for sec in sections:
        sid = sec.get("section_id") or ""
        raw_content = sec.get("content") or ""
        if sid in ("title", "keywords", "references") or len(raw_content.split()) < 12:
            continue
        prose_only = "\n".join(
            ln for ln in raw_content.splitlines()
            if not ln.strip().startswith("|") and RESULTS_PENDING_BANNER.lower() not in ln.lower()
        )
        words = _normalize_words(prose_only)
        sec_norm_tokens[sid] = words

        # 2a. 6-gram check against linked bibliography snippets
        sec_6grams = {
            tuple(words[i:i + 6])
            for i in range(max(0, len(words) - 5))
            if _is_informative_ngram(tuple(words[i:i + 6]))
        }
        flagged_src_overlap = False
        for src in sources:
            snip_words = _normalize_words(src.get("snippet") or "")
            if len(snip_words) < 6:
                continue
            src_6grams = {tuple(snip_words[i:i + 6]) for i in range(len(snip_words) - 5)}
            overlap = sec_6grams & src_6grams
            if overlap:
                sample_phrase = " ".join(sorted(overlap)[0])
                issues.append(_make_issue(
                    category="research_integrity",
                    code="POTENTIAL_TEXT_OVERLAP_REVIEW",
                    severity="medium",
                    affected_sections=[sid],
                    affected_text=sample_phrase,
                    supporting_evidence=[{"citation_index": src.get("index"), "title": src.get("title")}],
                    problem_description=f"Potential verbatim overlap detected in '{sec.get('section_title')}' with source [{src.get('index')}]; requires researcher review.",
                    explanation="Exact multi-word sequence matches retrieved source snippet. This advisory flag does NOT constitute a plagiarism determination.",
                    suggested_correction="Paraphrase in original scholarly prose or format cleanly as an attributed quotation if verbatim phrasing is required.",
                ))
                flagged_src_overlap = True
                break

        # 2b. 8-gram corpus-wide scan across all ingested library papers
        if corpus_index and len(words) >= 8:
            matched_docs: dict[str, tuple[int, str]] = {}
            for i in range(len(words) - 7):
                ng = tuple(words[i:i + 8])
                if ng in corpus_index:
                    did = corpus_index[ng]
                    cnt, sample = matched_docs.get(did, (0, " ".join(ng)))
                    matched_docs[did] = (cnt + 1, sample)
            if matched_docs and not flagged_src_overlap:
                top_did, (hit_cnt, sample) = max(matched_docs.items(), key=lambda kv: kv[1][0])
                issues.append(_make_issue(
                    category="research_integrity",
                    code="POTENTIAL_TEXT_OVERLAP_REVIEW",
                    severity="medium",
                    affected_sections=[sid],
                    affected_text=sample,
                    supporting_evidence=[{"document_id": top_did, "title": doc_titles.get(top_did, top_did), "matching_8grams": hit_cnt}],
                    problem_description=f"Potential verbatim overlap ({hit_cnt} 8-gram(s)) in '{sec.get('section_title')}' with corpus document '{doc_titles.get(top_did, top_did)}'.",
                    explanation="Multi-word sequence matches an indexed corpus paper. This advisory flag does NOT constitute a plagiarism determination.",
                    suggested_correction="Rewrite in original academic prose synthesizing the finding in your own words with an explicit citation.",
                ))

    # 3. Cross-section self-repetition check (>= 8-gram verbatim overlap between distinct sections)
    sec_title_map = {s.get("section_id") or "": s.get("section_title") or (s.get("section_id") or "") for s in sections}
    body_sids = list(sec_norm_tokens.keys())
    reported_pairs: set[tuple[str, str]] = set()
    for i, sid_a in enumerate(body_sids):
        wa = sec_norm_tokens[sid_a]
        ng_a = {tuple(wa[k:k + 8]) for k in range(max(0, len(wa) - 7)) if _is_informative_ngram(tuple(wa[k:k + 8]))}
        if not ng_a:
            continue
        for sid_b in body_sids[i + 1:]:
            if (sid_a, sid_b) in reported_pairs:
                continue
            wb = sec_norm_tokens[sid_b]
            ng_b = {tuple(wb[k:k + 8]) for k in range(max(0, len(wb) - 7))}
            shared = ng_a & ng_b
            if shared:
                reported_pairs.add((sid_a, sid_b))
                sample = " ".join(sorted(shared)[0])
                issues.append(_make_issue(
                    category="research_integrity",
                    code="CROSS_SECTION_SELF_REPETITION",
                    severity="medium",
                    affected_sections=[sid_a, sid_b],
                    affected_text=sample,
                    problem_description=(
                        f"Cross-section self-repetition detected between '{sec_title_map[sid_a]}' and "
                        f"'{sec_title_map[sid_b]}' ({len(shared)} shared 8-gram(s))."
                    ),
                    explanation="Conference reviewers expect Abstract, Results, Discussion, and Conclusion to vary phrasing and analytical perspective rather than repeating verbatim sentences.",
                    suggested_correction="Rephrase repeated sentences to match each section's distinct rhetorical role (summary vs. interpretation vs. takeaway).",
                ))

    # 4. Unresolved verification placeholders or conflicting Results-pending banners
    for ph in find_unresolved_placeholders(sections, manuscript):
        issues.append(_make_issue(
            category="research_integrity",
            code="UNRESOLVED_VERIFICATION_PLACEHOLDER",
            severity="high",
            affected_sections=[ph["section_id"]],
            affected_text=ph["snippet"],
            problem_description=f"Section '{ph['section_title']}' contains '{ph['snippet']}'.",
            explanation=ph["reason"],
            suggested_correction="Verify the underlying evidence/results and replace the placeholder with grounded prose or remove the stale pending banner.",
        ))

    has_critical = bool(
        citation_audit["summary"]["invalid_doi_references"]
        or results_audit["status"] == "failed"
    )
    status = "failed" if has_critical else ("unresolved" if issues or citation_audit["summary"]["unverified_references"] else "passed")
    return {
        "status": status,
        "integrity_disclaimer": (
            "ResearchMind flags missing provenance, unverified citations, unsupported claims, and potential text overlap "
            "for human researcher review ONLY. Automated checks never declare plagiarism, misconduct, or AI authorship."
        ),
        "issues": issues,
    }
