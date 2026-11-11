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


class ManuscriptValidator:
    """Rigorous scientific integrity and structure validator."""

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

    def verify_section(
        self,
        section: dict[str, Any],
        profile: dict[str, Any],
        citation_manager: CitationManager,
    ) -> dict[str, Any]:
        """Perform comprehensive integrity and quality verification on a single section."""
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
            }

        # 2. Experimental integrity check: Check for fabricated results when experiments are unconducted
        exp_status = profile.get("experimental_status") or "planned"
        has_provided_results = bool((profile.get("experimental_results") or "").strip())
        is_results_section = any(k in clean_title for k in ["result", "experimental analysis", "experiment"])

        if is_results_section and exp_status != "completed" and not has_provided_results:
            # Look for suspicious numerical claims
            metric_matches = []
            for pat in self.METRIC_PATTERNS:
                matches = re.findall(pat, content, re.I)
                metric_matches.extend(matches)

            # If experimental status is planned/in-progress and content includes specific fabricated numbers
            if metric_matches and "[pending experimental execution]" not in content.lower():
                issues.append({
                    "severity": "critical",
                    "code": "FABRICATED_METRICS_DETECTED",
                    "message": (
                        f"Unconducted experiment alert: The manuscript experimental status is '{exp_status}', "
                        f"yet the Results section mentions specific quantitative metrics ({', '.join(metric_matches[:3])}). "
                        f"Research integrity requires marking unconducted experiments as an evaluation protocol."
                    ),
                })
            elif "[pending" in content.lower() or "protocol" in content.lower() or "planned" in content.lower():
                passed_checks.append("Correctly marked unconducted experiments as a proposed evaluation protocol.")

        # 3. Citation consistency check
        citation_res = citation_manager.verify_section_citations(content)
        if not citation_res["is_consistent"]:
            unreg = citation_res["unregistered_citations"]
            issues.append({
                "severity": "high",
                "code": "UNREGISTERED_CITATIONS",
                "message": f"In-text citations {unreg} do not correspond to any registered bibliographic source.",
            })
        else:
            if citation_res["cited_count"] > 0:
                passed_checks.append(f"All {citation_res['cited_count']} in-text citations are grounded in verified sources.")

        # 4. Literature dependency check
        if clean_title in ("related work", "literature review", "research gap") and citation_res["cited_count"] < 2:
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
            if iss["severity"] == "critical":
                score -= 40.0
            elif iss["severity"] == "high":
                score -= 20.0
        for _ in warnings:
            score -= 5.0

        score = max(0.0, min(100.0, score))
        verified = len(issues) == 0

        recommendations = []
        if not verified:
            recommendations.append("Address critical integrity issues before submitting or approving this section.")
        if warnings:
            recommendations.append("Review formatting warnings to align with publisher guidelines.")
        if not recommendations:
            recommendations.append("Section adheres to scientific integrity and citation consistency standards.")

        return {
            "verified": verified,
            "status": "verified" if verified else "flagged",
            "score": round(score, 1),
            "word_count": words,
            "issues": issues,
            "warnings": warnings,
            "passed_checks": passed_checks,
            "recommendations": recommendations,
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
            "section_reports": section_reports,
            "ready_for_draft_assembly": (approved_count + drafted_count) >= max(3, len(sections) // 2),
        }
