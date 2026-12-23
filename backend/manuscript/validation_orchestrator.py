"""Manuscript Quality Validation & Integrity Orchestrator (Step 7).

Coordinates cross-section consistency, citation authenticity vs. claim relevance,
claim/evidence verification (reusing Step 2 ClaimExtractor, EvidenceCollector,
VerifierAgent, and ReferenceVerifier), experimental result integrity, writing
quality, completeness, and research integrity checks without inventing scores
or overwriting approved manuscript content during validation.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

from backend.manuscript.citation_manager import CitationManager
from backend.manuscript.claim_extractor import ClaimExtractor
from backend.manuscript.evidence_collector import EvidenceCollector
from backend.manuscript.manuscript_manager import ManuscriptManager
from backend.manuscript.manuscript_validator import ManuscriptValidator
from backend.manuscript.quality_auditor import (
    _make_issue,
    audit_citations_and_references,
    audit_completeness,
    audit_experimental_results_integrity,
    audit_research_integrity,
    audit_scientific_consistency,
    audit_writing_quality,
)
from backend.manuscript.reference_verifier import ReferenceVerifier

VALIDATOR_VERSION = "7.0"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class ValidationOrchestrator:
    """Runs complete Step 7 manuscript validation, issue curation, and safe suggestion application."""

    def __init__(
        self,
        claim_extractor: ClaimExtractor | None = None,
        evidence_collector: EvidenceCollector | None = None,
        reference_verifier: ReferenceVerifier | None = None,
        validator: ManuscriptValidator | None = None,
    ):
        self.claim_extractor = claim_extractor or ClaimExtractor()
        self.evidence_collector = evidence_collector or EvidenceCollector()
        self.reference_verifier = reference_verifier or ReferenceVerifier()
        self.validator = validator or ManuscriptValidator()

    def _run_claim_and_evidence_validation(
        self,
        manuscript: dict[str, Any],
        cit_mgr: CitationManager,
        target_section_ids: set[str] | None = None,
        verify_claims: bool = True,
    ) -> dict[str, Any]:
        """Extract claims and verify evidence availability, relevance, and support conservatively."""
        issues: list[dict[str, Any]] = []
        claims_summary = {
            "total_claims": 0,
            "supported": 0,
            "partially_supported": 0,
            "contradicted": 0,
            "unresolved": 0,
            "missing_citations": 0,
        }
        llm_or_retrieval_errors: list[str] = []

        for sec in manuscript.get("sections") or []:
            sid = sec.get("section_id") or ""
            if sid in ("title", "keywords", "references"):
                continue
            if target_section_ids is not None and sid not in target_section_ids:
                continue
            content = (sec.get("content") or "").strip()
            if not content:
                continue

            # Extract claims via existing ClaimExtractor (reusing existing claims if present, else extracting)
            claims = sec.get("claims") or []
            if not claims:
                try:
                    claims = self.claim_extractor.extract_claims_from_section(
                        sec,
                        manuscript.get("manuscript_id") or "",
                        use_llm=True,
                    )
                    sec["claims"] = claims
                except Exception as exc:
                    llm_or_retrieval_errors.append(f"Claim extraction error in '{sid}': {exc}")
                    claims = []

            own_work_section = any(
                k in sid
                for k in (
                    "abstract", "result", "findings", "methodology", "methods",
                    "experimental-setup", "limitations", "future-work", "conclusion",
                    "discussion",
                )
            )
            content_sentences = [ln.strip() for ln in re.split(r"(?<=[.!?])\s+", content) if ln.strip()]

            for c in claims:
                claims_summary["total_claims"] += 1
                cid = c.get("claim_id") or ""
                c_txt = c.get("claim_text") or ""
                req_cit = bool(c.get("requires_citation", False))
                cited = c.get("cited_indices") or cit_mgr.extract_cited_indices(c_txt)

                # Recover trailing citation tags [N] from original section sentence if LLM claim summary stripped them
                if not cited:
                    c_words = set(re.findall(r"[a-zA-Z0-9]{4,}", c_txt.lower()))
                    for orig_s in content_sentences:
                        s_words = set(re.findall(r"[a-zA-Z0-9]{4,}", orig_s.lower()))
                        if len(c_words & s_words) >= max(3, min(5, len(c_words) // 2)):
                            rec_cits = cit_mgr.extract_cited_indices(orig_s)
                            if rec_cits:
                                cited = rec_cits
                                break
                c["cited_indices"] = cited

                if req_cit and not cited:
                    if own_work_section:
                        # Own-study abstracts/methods/results/conclusions are checked via Result Integrity & Consistency
                        continue
                    claims_summary["missing_citations"] += 1
                    claims_summary["unresolved"] += 1
                    issues.append(_make_issue(
                        category="evidence_claim_verification",
                        code="MISSING_CITATION_FOR_FACTUAL_CLAIM",
                        severity="high",
                        affected_sections=[sid],
                        affected_text=c_txt[:220],
                        status="failed",
                        problem_description=f"Factual/empirical claim in '{sec.get('section_title')}' lacks an inline citation.",
                        explanation="Claims asserting external facts or prior results require traceable citations.",
                        suggested_correction="Attach a verified citation [N] backed by retrieved evidence, or qualify/remove the claim.",
                    ))
                    continue

                if not req_cit:
                    continue

                rep = cit_mgr.get_claim_verification(cid) if cid else None
                if verify_claims and not rep:
                    try:
                        rep = self.evidence_collector.verify_manuscript_claim(
                            c,
                            citation_manager=cit_mgr,
                            allow_heuristic_fallback=False,
                        )
                        if cid:
                            cit_mgr.attach_claim_verification(cid, rep)
                            c["verification_status"] = (rep.get("verdict") or "UNRESOLVED").lower()
                    except Exception as exc:
                        llm_or_retrieval_errors.append(f"Verification failure in '{sid}': {exc}")
                        rep = {
                            "claim_id": cid,
                            "verdict": "UNRESOLVED",
                            "explanation": f"Retrieval/verifier unavailable ({exc}); marked unresolved conservatively.",
                            "source_paper_ids": [],
                            "chunk_ids": [],
                            "excerpts": [],
                        }

                verdict = (rep.get("verdict") if rep else c.get("verification_status") or "UNRESOLVED").upper()
                ev_prov = [
                    {
                        "source_paper_ids": rep.get("source_paper_ids", []),
                        "chunk_ids": rep.get("chunk_ids", []),
                        "excerpts": rep.get("excerpts", [])[:2],
                    }
                ] if rep else []

                if verdict == "SUPPORTED":
                    claims_summary["supported"] += 1
                elif verdict == "PARTIALLY_SUPPORTED":
                    claims_summary["partially_supported"] += 1
                    issues.append(_make_issue(
                        category="evidence_claim_verification",
                        code="OVERGENERALIZED_OR_PARTIAL_CLAIM",
                        severity="medium",
                        affected_sections=[sid],
                        affected_text=c_txt[:220],
                        supporting_evidence=ev_prov,
                        status="failed",
                        problem_description="Claim extends beyond retrieved supporting passage (partial support / overgeneralization).",
                        explanation=rep.get("explanation") if rep else "Partial evidence overlap.",
                        suggested_correction="Narrow scope strictly to what retrieved evidence directly substantiates.",
                    ))
                elif verdict == "CONTRADICTED":
                    claims_summary["contradicted"] += 1
                    issues.append(_make_issue(
                        category="evidence_claim_verification",
                        code="UNSUPPORTED_OR_CONTRADICTED_CLAIM",
                        severity="critical",
                        affected_sections=[sid],
                        affected_text=c_txt[:220],
                        supporting_evidence=ev_prov,
                        status="failed",
                        problem_description="Claim is contradicted or unsupported by cited evidence.",
                        explanation=rep.get("explanation") if rep else "Evidence contradicts assertion.",
                        suggested_correction="Revise or retract this statement to align with actual retrieved evidence.",
                    ))
                else:
                    claims_summary["unresolved"] += 1
                    issues.append(_make_issue(
                        category="evidence_claim_verification",
                        code="UNRESOLVED_CLAIM_INSUFFICIENT_EVIDENCE",
                        severity="medium",
                        affected_sections=[sid],
                        affected_text=c_txt[:220],
                        supporting_evidence=ev_prov,
                        status="unresolved",
                        problem_description="Insufficient or unavailable evidence to verify this claim automatically.",
                        explanation=(rep.get("explanation") if rep else "No evidence passages verified.")
                        + " An unresolved status is NOT treated as verified.",
                        suggested_correction="Retrieve additional sources or attach verified evidence passages.",
                    ))

        if llm_or_retrieval_errors:
            issues.append(_make_issue(
                category="evidence_claim_verification",
                code="VERIFICATION_PIPELINE_DEGRADED",
                severity="high",
                affected_sections=[],
                status="unresolved",
                problem_description="; ".join(llm_or_retrieval_errors[:3]),
                explanation="LLM or retrieval service encountered an error; affected claims remain UNRESOLVED conservatively.",
                suggested_correction="Restore Qwen/Qdrant connectivity and rerun validation.",
            ))

        status = (
            "failed"
            if (claims_summary["contradicted"] > 0 or claims_summary["missing_citations"] > 0 or claims_summary["partially_supported"] > 0)
            else ("unresolved" if claims_summary["unresolved"] > 0 or llm_or_retrieval_errors else "passed")
        )
        return {
            "status": status,
            "summary": claims_summary,
            "errors": llm_or_retrieval_errors,
            "issues": issues,
        }

    def validate_manuscript(
        self,
        manuscript: dict[str, Any],
        manager: ManuscriptManager,
        verify_claims: bool = True,
        verify_references: bool = True,
    ) -> dict[str, Any]:
        """Run complete multi-pillar validation across the entire manuscript without altering approved text."""
        cit_mgr = CitationManager.load_from_manuscript(manuscript)

        # 1. Verify bibliographic references if enabled
        if verify_references and cit_mgr.get_all_sources():
            try:
                ref_results = self.reference_verifier.verify_all_references(cit_mgr.get_all_sources())
                for idx, auth_rec in ref_results.items():
                    cit_mgr.attach_reference_verification(int(idx), auth_rec)
            except Exception as exc:
                # Conservative handling: leave references unverified rather than falsely passing
                pass

        # 2. Run Evidence & Claim validation first so claims/reports feed downstream citation checks
        claim_audit = self._run_claim_and_evidence_validation(
            manuscript,
            cit_mgr,
            verify_claims=verify_claims,
        )

        # 3. Run all remaining quality & integrity pillars
        consistency_audit = audit_scientific_consistency(manuscript)
        citation_audit = audit_citations_and_references(manuscript, cit_mgr)
        results_audit = audit_experimental_results_integrity(manuscript)
        writing_audit = audit_writing_quality(manuscript)
        completeness_audit = audit_completeness(manuscript)
        integrity_audit = audit_research_integrity(manuscript, cit_mgr, citation_audit, results_audit)

        all_issues: list[dict[str, Any]] = (
            consistency_audit["issues"]
            + citation_audit["issues"]
            + claim_audit["issues"]
            + results_audit["issues"]
            + writing_audit["issues"]
            + completeness_audit["issues"]
            + integrity_audit["issues"]
        )

        # Separate pillar statuses cleanly (passed / failed / unresolved / not_applicable)
        pillar_statuses = {
            "scientific_consistency": consistency_audit["status"],
            "citation_reference": citation_audit["status"],
            "evidence_claim_verification": claim_audit["status"],
            "experimental_result_integrity": results_audit["status"],
            "academic_writing_quality": writing_audit["status"],
            "manuscript_completeness": completeness_audit["status"],
            "research_integrity": integrity_audit["status"],
        }

        status_counts = {
            "passed": sum(1 for v in pillar_statuses.values() if v == "passed"),
            "failed": sum(1 for v in pillar_statuses.values() if v == "failed"),
            "unresolved": sum(1 for v in pillar_statuses.values() if v in ("unresolved", "warnings_only")),
            "not_applicable": sum(
                1
                for c in (consistency_audit.get("checks", []) + completeness_audit.get("checks", []))
                if c.get("status") == "not_applicable"
            ),
        }

        overall_status = (
            "failed"
            if status_counts["failed"] > 0
            else ("unresolved" if status_counts["unresolved"] > 0 else "passed")
        )

        report = {
            "validator_version": VALIDATOR_VERSION,
            "validated_at": _now_iso(),
            "manuscript_id": manuscript.get("manuscript_id"),
            "paper_type": manuscript.get("paper_type"),
            "overall_status": overall_status,
            "status_counts": status_counts,
            "pillar_statuses": pillar_statuses,
            "scoring_policy_note": (
                "No arbitrary numeric quality score is fabricated. Validation reports explicit passed, failed, "
                "unresolved, and not_applicable check counts across independent scientific and stylistic dimensions."
            ),
            "pillars": {
                "scientific_consistency": consistency_audit,
                "citation_reference": citation_audit,
                "evidence_claim_verification": claim_audit,
                "experimental_result_integrity": results_audit,
                "academic_writing_quality": writing_audit,
                "manuscript_completeness": completeness_audit,
                "research_integrity": integrity_audit,
            },
            "issues": all_issues,
            "total_issues": len(all_issues),
        }

        cit_mgr.save_to_manuscript(manuscript)
        manuscript["validation_report"] = report
        history = manuscript.setdefault("validation_history", [])
        history.append({
            "validated_at": report["validated_at"],
            "validator_version": VALIDATOR_VERSION,
            "overall_status": overall_status,
            "total_issues": len(all_issues),
        })
        # Persist without altering any approved section content
        manager.save_manuscript(manuscript)
        return report

    def validate_single_section(
        self,
        manuscript: dict[str, Any],
        section_id: str,
        manager: ManuscriptManager,
        verify_claims: bool = True,
    ) -> dict[str, Any]:
        """Run focused validation on a single manuscript section cleanly."""
        sec = next((s for s in (manuscript.get("sections") or []) if s.get("section_id") == section_id), None)
        if not sec:
            raise ValueError(f"Section '{section_id}' not found in manuscript.")

        cit_mgr = CitationManager.load_from_manuscript(manuscript)
        claim_audit = self._run_claim_and_evidence_validation(
            manuscript,
            cit_mgr,
            target_section_ids={section_id},
            verify_claims=verify_claims,
        )
        base_verif = self.validator.verify_section(sec, manuscript, cit_mgr, claims=sec.get("claims", []))
        writing_audit = audit_writing_quality({"sections": [sec]})
        results_audit = audit_experimental_results_integrity({"sections": [sec], **{k: v for k, v in manuscript.items() if k != "sections"}})

        sec_issues = claim_audit["issues"] + writing_audit["issues"] + results_audit["issues"]
        sec_status = (
            "failed"
            if (base_verif["status"] == "flagged" or any(i["status"] == "failed" for i in sec_issues))
            else ("unresolved" if any(i["status"] == "unresolved" for i in sec_issues) else "passed")
        )
        sec_report = {
            "validator_version": VALIDATOR_VERSION,
            "validated_at": _now_iso(),
            "section_id": section_id,
            "overall_status": sec_status,
            "claim_audit": claim_audit,
            "results_audit": results_audit,
            "writing_audit": writing_audit,
            "base_integrity": base_verif,
            "issues": sec_issues,
        }

        cit_mgr.save_to_manuscript(manuscript)
        # Update only validation metadata on the section, preserving approved content/status
        sec["validation_report"] = sec_report
        manager.save_manuscript(manuscript)
        return sec_report

    @staticmethod
    def review_issue(
        manuscript: dict[str, Any],
        issue_id: str,
        decision: str,
        note: str = "",
        reviewed_by: str = "researcher",
    ) -> dict[str, Any]:
        """Record researcher review decision on a persisted validation issue."""
        dec = (decision or "").strip().lower()
        if dec not in ("reviewed", "dismissed", "pending", "applied"):
            raise ValueError("decision must be 'reviewed', 'dismissed', 'applied', or 'pending'.")

        report = manuscript.get("validation_report") or {}
        issues = report.get("issues") or []
        target = next((i for i in issues if i.get("issue_id") == issue_id), None)
        if not target:
            raise ValueError(f"Validation issue '{issue_id}' not found.")

        target["review_status"] = dec
        target["review_note"] = note
        target["reviewed_by"] = reviewed_by
        target["reviewed_at"] = _now_iso()
        return target

    @staticmethod
    def apply_suggestion(
        manuscript_id: str,
        issue_id: str,
        corrected_content: str,
        section_id: str | None,
        manager: ManuscriptManager,
        reviewed_by: str = "researcher",
    ) -> dict[str, Any]:
        """Explicitly apply a researcher-accepted correction to a section cleanly (preserving version history)."""
        ms = manager.get_manuscript(manuscript_id)
        if not ms:
            raise ValueError(f"Manuscript '{manuscript_id}' not found.")

        report = ms.get("validation_report") or {}
        issue = next((i for i in (report.get("issues") or []) if i.get("issue_id") == issue_id), None)
        if not issue:
            raise ValueError(f"Validation issue '{issue_id}' not found.")

        target_sec_id = section_id or (issue.get("affected_sections") or [None])[0]
        if not target_sec_id:
            raise ValueError("No target section_id specified for applying correction.")

        if not corrected_content or not corrected_content.strip():
            raise ValueError("corrected_content must be non-empty.")

        updated_sec = manager.update_section(
            manuscript_id=manuscript_id,
            section_id=target_sec_id,
            content=corrected_content,
            action=f"apply_validation_suggestion_{issue_id}",
            allow_approved_overwrite=True,  # Explicit researcher-triggered action
        )
        ms = manager.get_manuscript(manuscript_id)
        updated_issue = ValidationOrchestrator.review_issue(
            ms,
            issue_id=issue_id,
            decision="applied",
            note="Researcher applied correction",
            reviewed_by=reviewed_by,
        )
        manager.save_manuscript(ms)
        return {
            "section": updated_sec,
            "issue": updated_issue,
        }

    def auto_remediate_manuscript(
        self,
        manuscript: dict[str, Any],
        manager: ManuscriptManager,
    ) -> dict[str, Any]:
        """Automatically resolve all manuscript validation issues across the 7 pillars and revalidate."""
        from backend.manuscript.remediator import ManuscriptRemediator

        ManuscriptRemediator.remediate_manuscript(manuscript, manager)
        report = self.validate_manuscript(
            manuscript,
            manager=manager,
            verify_claims=True,
            verify_references=True,
        )
        manager.save_manuscript(manuscript)
        return report

