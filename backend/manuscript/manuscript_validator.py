"""Research Integrity and Content Validator for ResearchMind Manuscript Studio.

Validates that academic drafts adhere to scientific integrity standards:
- Strictly prohibits fabricated empirical metrics (accuracy, F1, AUC) when experiments were unconducted.
- Checks in-text citation consistency against registered bibliographic records.
- Flags ungrounded novelty claims or missing structural subsections.
- Verifies publisher-specific word limits and structural requirements.
"""

from __future__ import annotations

import re
from typing import Any

from backend.manuscript.citation_manager import CitationManager
from backend.manuscript.journal_formatter import get_publisher_profile
from backend.manuscript.writing_engine import extract_actual_results_records


class ManuscriptValidator:
    """Rigorous scientific integrity, citation verification, and structure validator."""

    METRIC_PATTERNS = [
        r"\b\d+\.\d+%\s*(?:accuracy|precision|recall|f1|f-score|auc|qwk|kappa)\b",
        r"\b(?:accuracy|precision|recall|f1|f-score|auc|qwk|kappa)\s*(?:of|is|reached|achieved|=)\s*\d+\.?\d*%\b",
        r"\bp\s*<\s*0\.0\d+\b",
        r"\b\d+\.\d+\s*(?:auc|f1|kappa)\b",
    ]

    NOVELTY_WORDS = [
        "first ever", "unprecedented", "world's first", "revolutionary",
        "groundbreaking", "flawless", "completely eliminates error"
    ]

    def check_citation_index_consistency(
        self,
        content: str,
        citation_manager: CitationManager,
    ) -> dict[str, Any]:
        """Check whether every numeric citation in text maps to a registered source."""
        cited_indices = citation_manager.extract_cited_indices(content)
        unregistered = [idx for idx in cited_indices if citation_manager.get_by_index(idx) is None]
        passed = len(unregistered) == 0

        issues = []
        if not passed:
            issues.append({
                "severity": "high",
                "code": "UNREGISTERED_CITATIONS",
                "message": f"In-text citations {unregistered} do not correspond to any registered bibliographic source.",
            })

        return {
            "passed": passed,
            "cited_indices": cited_indices,
            "unregistered_indices": unregistered,
            "issues": issues,
            "message": "All citations registered." if passed else f"Unregistered citations: {unregistered}",
        }

    def check_reference_authenticity(
        self,
        cited_indices: list[int],
        citation_manager: CitationManager,
    ) -> dict[str, Any]:
        """Check authenticity of bibliographic sources against academic registries.

        Distinct from claim support: verifies publisher record existence and metadata.
        """
        authentic_indices = []
        unauthentic_indices = []
        pending_indices = []
        issues = []
        warnings = []

        for idx in cited_indices:
            auth_rec = citation_manager.get_reference_verification(idx)
            if not auth_rec:
                pending_indices.append(idx)
                warnings.append(f"Reference [{idx}] has not undergone authenticity verification against registries.")
            elif auth_rec.get("authentic") is True:
                authentic_indices.append(idx)
            else:
                unauthentic_indices.append(idx)
                doi_status = auth_rec.get("doi_status")
                discrepancies = auth_rec.get("discrepancies", [])
                disc_str = f" ({'; '.join(discrepancies)})" if discrepancies else ""
                issues.append({
                    "severity": "critical" if doi_status == "invalid" else "high",
                    "code": "UNAUTHENTIC_REFERENCE",
                    "message": f"Reference [{idx}] failed authenticity verification{disc_str}.",
                })

        passed = len(unauthentic_indices) == 0 and len(pending_indices) == 0
        return {
            "passed": passed,
            "authentic_indices": authentic_indices,
            "unauthentic_indices": unauthentic_indices,
            "pending_indices": pending_indices,
            "issues": issues,
            "warnings": warnings,
            "message": (
                "All cited references verified authentic in academic registries."
                if (passed and cited_indices)
                else f"Authenticity issues found for references: {unauthentic_indices + pending_indices}"
            ),
        }

    def check_evidence_availability(
        self,
        claims: list[dict[str, Any]],
        citation_manager: CitationManager,
    ) -> dict[str, Any]:
        """Check whether literature evidence passages were retrieved for claims requiring citation."""
        claims_with_evidence = 0
        lacking_evidence = []
        issues = []

        for c in claims:
            if not c.get("requires_citation", False):
                continue

            cid = c.get("claim_id")
            report = citation_manager.get_claim_verification(cid) if cid else None

            # Evidence is available if chunk_ids or source_paper_ids or excerpts exist
            has_evidence = False
            if report:
                has_evidence = bool(report.get("chunk_ids") or report.get("source_paper_ids") or report.get("excerpts"))

            if has_evidence:
                claims_with_evidence += 1
            else:
                text_snippet = (c.get("claim_text") or "")[:80]
                lacking_evidence.append(text_snippet)
                issues.append({
                    "severity": "high",
                    "code": "MISSING_EMPIRICAL_EVIDENCE",
                    "claim_id": cid,
                    "message": f"Claim lacking literature evidence: \"{text_snippet}\"",
                })

        passed = len(lacking_evidence) == 0
        return {
            "passed": passed,
            "claims_with_evidence": claims_with_evidence,
            "claims_lacking_evidence": lacking_evidence,
            "issues": issues,
            "message": (
                "Empirical evidence retrieved for all citation-dependent claims."
                if passed else f"{len(lacking_evidence)} claims lack retrieved evidence."
            ),
        }

    def check_claim_support(
        self,
        claims: list[dict[str, Any]],
        citation_manager: CitationManager,
    ) -> dict[str, Any]:
        """Check whether verified claims are empirically supported by literature evidence."""
        contradicted = []
        overclaims = []
        unresolved = []
        supported = []
        issues = []
        warnings = []

        for c in claims:
            if not c.get("requires_citation", False):
                continue

            cid = c.get("claim_id")
            report = citation_manager.get_claim_verification(cid) if cid else None
            verdict = (report.get("verdict") if report else c.get("verification_status") or "UNVERIFIED").upper()

            claim_info = {
                "claim_id": cid,
                "text": (c.get("claim_text") or "")[:90],
                "verdict": verdict,
                "explanation": report.get("explanation") if report else "No verification run.",
            }

            if verdict == "CONTRADICTED":
                contradicted.append(claim_info)
                issues.append({
                    "severity": "critical",
                    "code": "CLAIM_CONTRADICTED_BY_EVIDENCE",
                    "claim_id": cid,
                    "message": f"Claim contradicted by retrieved literature evidence: \"{claim_info['text']}\" - {claim_info['explanation']}",
                })
            elif verdict == "PARTIALLY_SUPPORTED":
                overclaims.append(claim_info)
                warnings.append(
                    f"Overclaim / partial support detected: \"{claim_info['text']}\" ({claim_info['explanation']})"
                )
            elif verdict in {"UNRESOLVED", "UNVERIFIED"}:
                unresolved.append(claim_info)
                warnings.append(
                    f"Claim unresolved by current literature corpus: \"{claim_info['text']}\""
                )
            elif verdict == "SUPPORTED":
                supported.append(claim_info)

        passed = len(contradicted) == 0 and len(overclaims) == 0
        return {
            "passed": passed,
            "supported_count": len(supported),
            "contradicted": contradicted,
            "overclaims": overclaims,
            "unresolved": unresolved,
            "issues": issues,
            "warnings": warnings,
            "message": (
                "All claims verified and supported by literature evidence."
                if (passed and supported and not unresolved)
                else f"Claim support audit: {len(supported)} supported, {len(overclaims)} overclaims, {len(contradicted)} contradicted, {len(unresolved)} unresolved."
            ),
        }

    def check_researcher_approval(
        self,
        cited_indices: list[int],
        citation_manager: CitationManager,
    ) -> dict[str, Any]:
        """Check whether citations have been explicitly approved by the researcher."""
        approved = []
        unapproved = []

        for idx in cited_indices:
            if citation_manager.is_citation_approved(idx):
                approved.append(idx)
            else:
                unapproved.append(idx)

        passed = len(unapproved) == 0
        warnings = []
        if not passed:
            warnings.append(f"Citations {unapproved} are pending explicit researcher approval.")

        return {
            "passed": passed,
            "approved_indices": approved,
            "unapproved_indices": unapproved,
            "warnings": warnings,
            "message": "All citations approved by researcher." if passed else f"Pending researcher approval: {unapproved}",
        }

    def verify_section(
        self,
        section: dict[str, Any],
        profile: dict[str, Any],
        citation_manager: CitationManager,
        claims: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Perform comprehensive integrity, citation, and verification analysis on a single section."""
        title = section.get("section_title") or "Section"
        content = section.get("content") or ""
        sec_id = section.get("section_id") or ""
        clean_title = re.sub(r"^\d+[\.\s]+", "", title).lower().strip()

        issues: list[dict[str, str]] = []
        warnings: list[str] = []
        passed_checks: list[str] = []

        # 1. Empty content check
        if not content.strip():
            return {
                "verified": False,
                "status": "not_started",
                "score": 0.0,
                "issues": [{"severity": "critical", "message": "Section has not been generated or written yet."}],
                "warnings": [],
                "recommendations": ["Click 'Generate Section' to draft content for this section."],
                "checks_breakdown": {},
            }

        # 2. Experimental & Results integrity check
        actual_records = extract_actual_results_records(profile)
        has_actual_results = len(actual_records) > 0
        is_results_section = any(k in clean_title for k in ["result", "experimental analysis"])

        if is_results_section and not has_actual_results:
            metric_matches = []
            for pat in self.METRIC_PATTERNS:
                matches = re.findall(pat, content, re.I)
                metric_matches.extend(matches)

            if metric_matches:
                issues.append({
                    "severity": "critical",
                    "code": "FABRICATED_METRICS_DETECTED",
                    "message": (
                        f"Results integrity alert: No verified experimental results exist, "
                        f"yet the Results section reports quantitative metrics ({', '.join(metric_matches[:3])}). "
                        f"Only actual execution records or researcher-provided data may appear in Results."
                    ),
                })
            elif "results pending" in content.lower() or "[pending" in content.lower() or "protocol" in content.lower():
                passed_checks.append("Correctly states results are pending with zero fabricated metrics.")
            else:
                warnings.append("Results section has no verified experiment records; include 'Results pending — no verified experimental results available.'")

        # Section claims
        section_claims = claims if claims is not None else section.get("claims", [])

        # 3. Modular Checks
        # Check A: Citation index consistency
        idx_res = self.check_citation_index_consistency(content, citation_manager)
        issues.extend(idx_res.get("issues", []))
        if idx_res["passed"] and idx_res["cited_indices"]:
            passed_checks.append(f"Citation index consistency: all {len(idx_res['cited_indices'])} in-text citations correspond to registered records.")

        cited_indices = idx_res.get("cited_indices", [])

        # Check B: Reference authenticity verification
        auth_res = self.check_reference_authenticity(cited_indices, citation_manager)
        issues.extend(auth_res.get("issues", []))
        warnings.extend(auth_res.get("warnings", []))
        if auth_res["passed"] and cited_indices:
            passed_checks.append(f"Reference authenticity: all {len(cited_indices)} cited references verified authentic in registries.")

        # Check C: Evidence availability for claims
        ev_res = self.check_evidence_availability(section_claims, citation_manager)
        issues.extend(ev_res.get("issues", []))
        if ev_res["passed"] and ev_res["claims_with_evidence"] > 0:
            passed_checks.append(f"Evidence availability: retrieved grounded literature passages for {ev_res['claims_with_evidence']} claims.")

        # Check D: Claim support analysis
        sup_res = self.check_claim_support(section_claims, citation_manager)
        issues.extend(sup_res.get("issues", []))
        warnings.extend(sup_res.get("warnings", []))
        if sup_res["supported_count"] > 0 and not sup_res["contradicted"]:
            passed_checks.append(f"Claim support: {sup_res['supported_count']} claims corroborated by retrieved empirical evidence.")

        # Check E: Researcher approval
        app_res = self.check_researcher_approval(cited_indices, citation_manager)
        warnings.extend(app_res.get("warnings", []))
        if app_res["passed"] and cited_indices:
            passed_checks.append("Researcher approval: all cited references explicitly approved by researcher.")

        # 4. Literature dependency check
        if clean_title in ("related work", "literature review", "research gap") and len(cited_indices) < 2:
            warnings.append(
                f"Literature-dependent section '{title}' contains fewer than 2 citations. Consider adding references to prior work."
            )

        # 5. Word count & Publisher formatting check
        words = len(content.split())
        pub_profile = get_publisher_profile(profile.get("target_publisher"), profile.get("target_journal"))

        if clean_title == "abstract":
            min_w, max_w = pub_profile.get("abstract_word_limit", (150, 250))
            if words < min_w:
                warnings.append(f"Abstract is concise ({words} words). Target for {pub_profile['name']} is {min_w}–{max_w} words.")
            elif words > max_w:
                warnings.append(f"Abstract length ({words} words) exceeds {pub_profile['name']} guideline ({max_w} words).")
            else:
                passed_checks.append(f"Abstract word count ({words} words) satisfies {pub_profile['name']} guidelines.")

        # 6. Novelty claim sanity check
        found_novelty = [w for w in self.NOVELTY_WORDS if w in content.lower()]
        if found_novelty:
            warnings.append(
                f"Hyperbolic phrasing detected ('{found_novelty[0]}'). Academic style prefers objective claims like 'To our knowledge, this is among the first studies...'."
            )

        # Scoring
        score = 100.0
        for iss in issues:
            if iss.get("severity") == "critical":
                score -= 40.0
            elif iss.get("severity") == "high":
                score -= 20.0
        for _ in warnings:
            score -= 5.0

        score = max(0.0, min(100.0, score))
        verified = len(issues) == 0

        recommendations = []
        if not verified:
            recommendations.append("Address critical integrity and verification issues before submitting or approving this section.")
        if warnings:
            recommendations.append("Review verification warnings and pending researcher approvals.")
        if not recommendations:
            recommendations.append("Section adheres to scientific integrity, citation consistency, and empirical evidence standards.")

        return {
            "verified": verified,
            "status": "verified" if verified else "flagged",
            "score": round(score, 1),
            "word_count": words,
            "issues": issues,
            "warnings": warnings,
            "passed_checks": passed_checks,
            "recommendations": recommendations,
            "checks_breakdown": {
                "citation_consistency": idx_res,
                "reference_authenticity": auth_res,
                "evidence_availability": ev_res,
                "claim_support": sup_res,
                "researcher_approval": app_res,
            },
        }

    def check_cross_section_consistency(
        self,
        manuscript: dict[str, Any],
        citation_manager: CitationManager,
    ) -> dict[str, Any]:
        """Validate logical consistency across Title, Objectives, RQs, Hypotheses, Methodology, Config, Results, Discussion, and References."""
        sections_by_id = {s.get("section_id"): s for s in (manuscript.get("sections") or [])}
        issues: list[dict[str, str]] = []
        checked_pairs: list[dict[str, Any]] = []

        def _tok(txt: str) -> set[str]:
            stop = {"the", "and", "for", "with", "that", "this", "from", "using", "into", "paper", "study", "research", "approach", "method"}
            return {w.lower() for w in re.findall(r"[a-zA-Z0-9_-]{4,}", txt or "") if w.lower() not in stop}

        # 1. Title <-> Problem Statement
        title_txt = str(manuscript.get("title") or "")
        prob_txt = str(manuscript.get("problem_statement") or "")
        t_toks, p_toks = _tok(title_txt), _tok(prob_txt)
        tp_ok = True if (not prob_txt.strip() or not t_toks or bool(t_toks & p_toks)) else False
        checked_pairs.append({"pair": "Title ↔ Problem Statement", "consistent": tp_ok})
        if not tp_ok:
            issues.append({
                "severity": "medium",
                "code": "TITLE_PROBLEM_MISMATCH",
                "pair": "Title ↔ Problem Statement",
                "message": "Manuscript title shares minimal key concepts with the problem statement.",
                "suggestion": "Align title keywords or revise problem statement so both target the same core phenomenon.",
            })

        # 2. Objectives <-> Research Questions
        objs = manuscript.get("research_objectives") or []
        rqs = manuscript.get("research_questions") or []
        obj_toks = _tok(" ".join(str(o) for o in objs))
        rq_toks = _tok(" ".join(str(r) for r in rqs))
        or_ok = True if (not objs or not rqs or bool(obj_toks & rq_toks)) else False
        checked_pairs.append({"pair": "Objectives ↔ Research Questions", "consistent": or_ok})
        if not or_ok:
            issues.append({
                "severity": "medium",
                "code": "OBJECTIVE_RQ_MISMATCH",
                "pair": "Objectives ↔ Research Questions",
                "message": "Research objectives and research questions appear disconnected in key constructs.",
                "suggestion": "Ensure every research question directly maps to a stated objective.",
            })

        # 3. Research Questions <-> Approved Hypotheses
        hyps = manuscript.get("accepted_hypotheses") or [
            h for h in (manuscript.get("hypotheses") or []) if h.get("approval_status") == "accepted"
        ]
        hyp_toks = _tok(" ".join(str(h.get("hypothesis_statement") or "") for h in hyps))
        rh_ok = True if (not hyps or not rq_toks or bool(rq_toks & hyp_toks)) else False
        checked_pairs.append({"pair": "Research Questions ↔ Hypotheses", "consistent": rh_ok})
        if not rh_ok:
            issues.append({
                "severity": "medium",
                "code": "RQ_HYPOTHESIS_MISMATCH",
                "pair": "Research Questions ↔ Hypotheses",
                "message": "Approved hypotheses do not align lexically/conceptually with research questions.",
                "suggestion": "Verify each approved hypothesis operationalizes at least one research question.",
            })

        # 4. Hypotheses <-> Methodology / Experiment Configuration
        exps = manuscript.get("experiment_designs") or []
        meth_txt = str(manuscript.get("proposed_methodology") or "")
        for s_id, s_obj in sections_by_id.items():
            if "method" in s_id and s_obj.get("content"):
                meth_txt += " " + s_obj["content"]
        meth_toks = _tok(meth_txt)
        hm_ok = True if (not hyps or not meth_toks or bool(hyp_toks & meth_toks)) else False
        checked_pairs.append({"pair": "Hypotheses ↔ Methodology", "consistent": hm_ok})
        if not hm_ok:
            issues.append({
                "severity": "high",
                "code": "HYPOTHESIS_METHODOLOGY_MISMATCH",
                "pair": "Hypotheses ↔ Methodology",
                "message": "Proposed methodology section/profile does not reflect constructs tested by approved hypotheses.",
                "suggestion": "Regenerate Methodology incorporating Step 4 approved hypotheses and Step 5 variables.",
            })

        # 5. Methodology <-> Experiment Configuration
        exp_text = " ".join(str(e.get("experiment_title") or "") + " " + str(e.get("research_methodology") or "") for e in exps)
        me_ok = True if (not exps or not meth_toks or bool(meth_toks & _tok(exp_text))) else False
        checked_pairs.append({"pair": "Methodology ↔ Experiment Configuration", "consistent": me_ok})
        if not me_ok:
            issues.append({
                "severity": "medium",
                "code": "METHODOLOGY_EXPERIMENT_MISMATCH",
                "pair": "Methodology ↔ Experiment Configuration",
                "message": "Step 5 experiment configurations diverge from Methodology section terminology.",
                "suggestion": "Synchronize Methodology datasets, models, and metrics with Step 5 approved experiment design.",
            })

        # 6 & 7. Results & Discussion <-> Actual Experiment Records
        actual_records = extract_actual_results_records(manuscript)
        has_actual = len(actual_records) > 0
        res_sec = next((s for sid, s in sections_by_id.items() if "result" in sid), None)
        disc_sec = next((s for sid, s in sections_by_id.items() if "discussion" in sid), None)

        res_ok = True
        if res_sec and res_sec.get("content") and not has_actual:
            for pat in self.METRIC_PATTERNS:
                if re.search(pat, res_sec["content"], re.I):
                    res_ok = False
                    break
        checked_pairs.append({"pair": "Results ↔ Experiment Records", "consistent": res_ok})
        if not res_ok:
            issues.append({
                "severity": "critical",
                "code": "RESULTS_WITHOUT_RECORDS",
                "pair": "Results ↔ Experiment Records",
                "message": "Results section reports numeric outcomes despite zero actual execution or researcher-recorded result records.",
                "suggestion": "Remove unverified numbers or record genuine results in Step 5 before drafting Results.",
            })

        disc_ok = True
        if disc_sec and disc_sec.get("content") and not has_actual:
            for pat in self.METRIC_PATTERNS:
                if re.search(pat, disc_sec["content"], re.I):
                    disc_ok = False
                    break
        checked_pairs.append({"pair": "Discussion ↔ Actual Results", "consistent": disc_ok})
        if not disc_ok:
            issues.append({
                "severity": "high",
                "code": "DISCUSSION_CLAIMS_UNCONDUCTED_RESULTS",
                "pair": "Discussion ↔ Actual Results",
                "message": "Discussion cites quantitative results or significance values when no actual experiment results exist.",
                "suggestion": "Frame Discussion strictly around expected analytical implications until genuine results are recorded.",
            })

        # 8. In-text Citations <-> References
        all_cited: set[int] = set()
        for s in (manuscript.get("sections") or []):
            if s.get("section_id") != "references" and s.get("content"):
                all_cited.update(citation_manager.extract_cited_indices(s["content"]))
        unregistered = [idx for idx in sorted(all_cited) if citation_manager.get_by_index(idx) is None]
        cit_ok = len(unregistered) == 0
        checked_pairs.append({"pair": "Citations ↔ References", "consistent": cit_ok})
        if not cit_ok:
            issues.append({
                "severity": "high",
                "code": "CITATION_REFERENCE_MISMATCH",
                "pair": "Citations ↔ References",
                "message": f"In-text citations {unregistered} are missing from the manuscript Reference registry.",
                "suggestion": "Remove fabricated citation tags or register verified bibliographic records for each cited source.",
            })

        return {
            "passed": len(issues) == 0,
            "checked_pairs": checked_pairs,
            "issues": issues,
        }

    def verify_entire_manuscript(
        self,
        manuscript: dict[str, Any],
        citation_manager: CitationManager,
    ) -> dict[str, Any]:
        """Perform comprehensive validation across all manuscript sections."""
        sections = manuscript.get("sections") or []
        section_reports = []
        total_score = 0.0

        total_words = 0
        approved_count = 0
        drafted_count = 0
        flagged_count = 0

        all_issues = []
        all_warnings = []

        for s in sections:
            rep = self.verify_section(s, manuscript, citation_manager)
            section_reports.append({
                "section_id": s["section_id"],
                "section_title": s["section_title"],
                "report": rep,
            })
            total_score += rep["score"]
            total_words += rep.get("word_count", 0)

            st = s.get("generation_status")
            if st == "approved":
                approved_count += 1
            elif st == "drafted":
                drafted_count += 1

            if rep["status"] == "flagged":
                flagged_count += 1

            for iss in rep.get("issues", []):
                all_issues.append(f"[{s['section_title']}] {iss['message']}")
            for w in rep.get("warnings", []):
                all_warnings.append(f"[{s['section_title']}] {w}")

        consistency_report = self.check_cross_section_consistency(manuscript, citation_manager)
        for ci in consistency_report.get("issues", []):
            all_issues.append(f"[Consistency: {ci['pair']}] {ci['message']}")

        avg_score = round(total_score / len(sections), 1) if sections else 0.0
        completeness_pct = round((approved_count / len(sections)) * 100) if sections else 0

        return {
            "manuscript_id": manuscript.get("manuscript_id"),
            "title": manuscript.get("title"),
            "paper_type": manuscript.get("paper_type"),
            "target_publisher": manuscript.get("target_publisher"),
            "overall_integrity_score": avg_score,
            "total_words": total_words,
            "total_sections": len(sections),
            "approved_sections": approved_count,
            "drafted_sections": drafted_count,
            "flagged_sections": flagged_count,
            "completeness_percentage": completeness_pct,
            "citation_count": len(citation_manager.get_all_sources()),
            "critical_issues": all_issues,
            "warnings": all_warnings,
            "consistency_report": consistency_report,
            "section_reports": section_reports,
            "ready_for_draft_assembly": (approved_count + drafted_count) >= max(3, len(sections) // 2),
        }
