"""Manuscript Manager for ResearchMind Manuscript Studio.

Handles persistence, profile configuration, paper structure generation per paper type,
section state transitions, version history, and bibliographic citation linking.
"""

from __future__ import annotations

import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
MANUSCRIPTS_DIR = PROJECT_ROOT / "data" / "manuscripts"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def parse_author_entries(raw_authors: Any) -> list[dict[str, str]]:
    """Normalize author_info entries, splitting semicolon/pipe-delimited strings into separate author dicts."""
    if not raw_authors:
        return []
    parsed: list[dict[str, str]] = []
    items = raw_authors if isinstance(raw_authors, list) else [{"name": str(raw_authors)}]
    for item in items:
        if isinstance(item, str):
            raw_str = item
            base_aff = ""
        elif isinstance(item, dict):
            raw_str = str(item.get("name") or "").strip()
            base_aff = str(item.get("affiliation") or "").strip()
            if raw_str and ";" not in raw_str and "|" not in raw_str:
                entry = {"name": raw_str}
                if base_aff:
                    entry["affiliation"] = base_aff
                elif "(" in raw_str and raw_str.endswith(")"):
                    idx = raw_str.rfind("(")
                    name_part = raw_str[:idx].strip()
                    aff_part = raw_str[idx + 1:-1].strip()
                    if name_part:
                        entry = {"name": name_part, "affiliation": aff_part}
                for extra_k in ("email", "orcid", "role"):
                    if item.get(extra_k):
                        entry[extra_k] = str(item[extra_k])
                if item.get("corresponding") is True:
                    entry["corresponding"] = True  # type: ignore[assignment]
                parsed.append(entry)
                continue
        else:
            continue

        for part in re.split(r"\s*[;|]\s*", raw_str):
            part = part.strip()
            if not part:
                continue
            m = re.match(r"^(.+?)\s*\(([^()]+)\)\s*$", part)
            if m:
                parsed.append({"name": m.group(1).strip(), "affiliation": m.group(2).strip()})
            else:
                rec = {"name": part}
                if base_aff:
                    rec["affiliation"] = base_aff
                parsed.append(rec)
    return parsed


def sanitize_experimental_results(val: Any, existing: Any = None) -> Any:
    """Prevent UI '[object Object]' serialization artifacts from overwriting structured experiment records."""
    if isinstance(val, str):
        stripped = val.strip()
        if "[object object]" in stripped.lower():
            return existing if isinstance(existing, (list, dict)) else []
        if stripped.startswith(("[", "{")):
            try:
                loaded = json.loads(stripped)
                if isinstance(loaded, (list, dict)):
                    return loaded
            except Exception:
                pass
    return val


def slugify(text: str) -> str:
    """Generate a stable URL-safe identifier for sections."""
    s = text.lower().strip()
    s = re.sub(r"^\d+[\.\s]+", "", s)
    s = re.sub(r"^[ivx]+[\.\s]+", "", s)
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s or "section"


# Standard structures by paper type
PAPER_STRUCTURES: dict[str, list[dict[str, Any]]] = {
    "Original Research Paper": [
        {"title": "Title", "subsections": ["Concise, descriptive academic title"]},
        {"title": "Abstract", "subsections": ["Background", "Objective", "Method", "Results", "Conclusion"]},
        {"title": "Keywords", "subsections": ["4-7 representative index terms"]},
        {"title": "Introduction", "subsections": ["Background & Context", "Research Motivation", "Problem Statement", "Research Objectives", "Research Contributions"]},
        {"title": "Related Work / Literature Review", "subsections": ["State-of-the-Art Survey", "Taxonomy of Approaches", "Critical Comparative Synthesis"]},
        {"title": "Research Gap", "subsections": ["Identified Limitations of Existing Works", "Open Technical Bottlenecks", "Justification for Proposed Study"]},
        {"title": "Proposed Methodology", "subsections": ["Research Design & Framework", "Proposed Architecture", "Dataset Description", "Data Preprocessing", "Proposed Algorithms or Models", "Experimental Setup & Implementation Details", "Evaluation Metrics"]},
        {"title": "Results and Experimental Analysis", "subsections": ["Empirical Performance Comparison", "Ablation Study", "Statistical Significance & Analysis"]},
        {"title": "Discussion", "subsections": ["Interpretation of Findings", "Architectural Trade-offs", "Clinical or Practical Implications"]},
        {"title": "Limitations", "subsections": ["Author-Acknowledged Constraints", "Assumptions & Failure Modes"]},
        {"title": "Future Work", "subsections": ["Potential Algorithmic Extensions", "Broader Validation Plans"]},
        {"title": "Conclusion", "subsections": ["Summary of Core Findings", "Impact on Research Community"]},
        {"title": "References", "subsections": ["Complete peer-reviewed bibliographic citations"]},
    ],
    "Review Paper": [
        {"title": "Title", "subsections": ["Descriptive review or survey title"]},
        {"title": "Abstract", "subsections": ["Scope of Review", "Surveyed Literature", "Major Themes", "Identified Gaps"]},
        {"title": "Keywords", "subsections": ["Index terms covering survey domain"]},
        {"title": "Introduction", "subsections": ["Importance of the Domain", "Prior Surveys & Why a New Review is Needed", "Organization of the Paper"]},
        {"title": "Review Methodology", "subsections": ["Literature Search Parameters", "Corpus Selection Strategy"]},
        {"title": "Literature Classification", "subsections": ["Taxonomy & Categorization of Existing Paradigms"]},
        {"title": "Thematic Analysis", "subsections": ["In-Depth Architectural & Algorithmic Analysis across Themes"]},
        {"title": "Comparative Analysis", "subsections": ["Cross-Study Benchmarking & Comparative Matrix"]},
        {"title": "Research Challenges", "subsections": ["Major Unresolved Scientific & Practical Obstacles"]},
        {"title": "Research Gaps", "subsections": ["Critical Areas Lacking Investigation in Current Literature"]},
        {"title": "Future Research Directions", "subsections": ["Actionable Roadmaps for Future Investigation"]},
        {"title": "Conclusion", "subsections": ["Concluding Synthesis"]},
        {"title": "References", "subsections": ["Comprehensive bibliography"]},
    ],
    "Systematic Literature Review": [
        {"title": "Title", "subsections": ["Systematic Literature Review on Topic"]},
        {"title": "Abstract", "subsections": ["PRISMA-aligned structured abstract"]},
        {"title": "Keywords", "subsections": ["Systematic review index terms"]},
        {"title": "Introduction", "subsections": ["Background", "Rationale for Systematic Review", "Target Audience"]},
        {"title": "Research Questions", "subsections": ["Formal Primary and Secondary Research Questions (RQ1-RQ4)"]},
        {"title": "Review Protocol", "subsections": ["PRISMA Guideline Compliance", "Review Registration"]},
        {"title": "Search Strategy", "subsections": ["Target Databases", "Search Strings & Query Operators"]},
        {"title": "Inclusion and Exclusion Criteria", "subsections": ["Explicit Inclusion Rules", "Explicit Exclusion Rules"]},
        {"title": "Study Selection Process", "subsections": ["Multi-stage Screening Flow & De-duplication"]},
        {"title": "Quality Assessment", "subsections": ["Rigorous Quality Criteria & Scoring Rubric"]},
        {"title": "Data Extraction", "subsections": ["Systematic Variable & Metadata Extraction Form"]},
        {"title": "Results and Synthesis", "subsections": ["Answers to RQ1-RQ4", "Quantitative & Qualitative Synthesis"]},
        {"title": "Discussion", "subsections": ["Findings in Context of Field", "Threats to Validity"]},
        {"title": "Limitations", "subsections": ["Review-level and Study-level Limitations"]},
        {"title": "Conclusion", "subsections": ["Core Takeaways for Practitioners and Researchers"]},
        {"title": "References", "subsections": ["Primary and Secondary Studies Bibliography"]},
    ],
    "Methodology Paper": [
        {"title": "Title", "subsections": ["Formal methodological paper title"]},
        {"title": "Abstract", "subsections": ["Theoretical Motivation", "Algorithmic Innovation", "Key Findings"]},
        {"title": "Keywords", "subsections": ["Methodological terms"]},
        {"title": "Introduction", "subsections": ["Theoretical & Applied Motivation", "Summary of Mathematical Paradigm"]},
        {"title": "Mathematical Formulation & Architecture", "subsections": ["Definitions, Notation, and Algorithmic Framework"]},
        {"title": "Theoretical Analysis", "subsections": ["Convergence Guarantees & Computational Complexity"]},
        {"title": "Empirical Evaluation Protocol", "subsections": ["Benchmark Datasets", "Baselines", "Evaluation Metrics"]},
        {"title": "Results & Benchmarks", "subsections": ["Empirical Performance Comparison"]},
        {"title": "Discussion & Complexity Analysis", "subsections": ["Runtime Trade-offs & Practical Scalability"]},
        {"title": "Conclusion", "subsections": ["Concluding Remarks"]},
        {"title": "References", "subsections": ["Complete citations"]},
    ],
    "Short Paper / Technical Note": [
        {"title": "Title", "subsections": ["Concise technical note title"]},
        {"title": "Abstract", "subsections": ["Concise 150-word summary"]},
        {"title": "Keywords", "subsections": ["4-5 key terms"]},
        {"title": "Introduction & Motivation", "subsections": ["Specific Problem & Target Application"]},
        {"title": "Proposed Technique", "subsections": ["Technical Mechanism & Implementation"]},
        {"title": "Preliminary Experiments & Feasibility", "subsections": ["Initial Validation Results or Pilot Protocol"]},
        {"title": "Discussion & Next Steps", "subsections": ["Feasibility Insights & Immediate Next Steps"]},
        {"title": "Conclusion", "subsections": ["Concluding Note"]},
        {"title": "References", "subsections": ["Key references"]},
    ],
    "Survey Paper": [
        {"title": "Title", "subsections": ["Comprehensive survey title"]},
        {"title": "Abstract", "subsections": ["Survey Motivation, Scope, Taxonomy & Open Challenges"]},
        {"title": "Keywords", "subsections": ["4-7 survey domain terms"]},
        {"title": "Introduction", "subsections": ["Field Overview", "Survey Scope", "Research Questions"]},
        {"title": "Literature Review & Taxonomy", "subsections": ["Systematic Categorization & Comparative Synthesis"]},
        {"title": "Research Gap", "subsections": ["Open Bottlenecks & Methodological Limitations"]},
        {"title": "Future Work", "subsections": ["Emerging Research Directions"]},
        {"title": "Conclusion", "subsections": ["Survey Summary"]},
        {"title": "References", "subsections": ["Comprehensive bibliography"]},
    ],
    "Conference Paper": [
        {"title": "Title", "subsections": ["Concise conference title"]},
        {"title": "Abstract", "subsections": ["Problem, Method, Findings/Protocol & Impact"]},
        {"title": "Keywords", "subsections": ["4-6 index terms"]},
        {"title": "Introduction", "subsections": ["Problem Statement", "Research Objectives", "Contributions"]},
        {"title": "Literature Review", "subsections": ["Closest Baselines & Related Studies"]},
        {"title": "Hypotheses & Methodology", "subsections": ["Approved Hypotheses", "Architecture & Experimental Setup"]},
        {"title": "Results", "subsections": ["Verified Experimental Observations or Pending Notice"]},
        {"title": "Discussion & Limitations", "subsections": ["Interpretation & Threats to Validity"]},
        {"title": "Conclusion", "subsections": ["Key Takeaways & Future Work"]},
        {"title": "References", "subsections": ["Peer-reviewed references"]},
    ],
    "Short Communication": [
        {"title": "Title", "subsections": ["Focused communication title"]},
        {"title": "Abstract", "subsections": ["Concise problem, setup & key insight"]},
        {"title": "Keywords", "subsections": ["3-5 index terms"]},
        {"title": "Introduction & Problem Statement", "subsections": ["Motivation & Research Question"]},
        {"title": "Methodology & Hypotheses", "subsections": ["Focused Protocol"]},
        {"title": "Results & Discussion", "subsections": ["Verified Observations & Limitations"]},
        {"title": "Conclusion", "subsections": ["Concluding Note"]},
        {"title": "References", "subsections": ["Core references"]},
    ],
}

PAPER_TYPE_ALIASES: dict[str, str] = {
    "original research": "Original Research Paper",
    "original research paper": "Original Research Paper",
    "review paper": "Review Paper",
    "systematic literature review": "Systematic Literature Review",
    "methodology paper": "Methodology Paper",
    "short paper / technical note": "Short Paper / Technical Note",
    "survey paper": "Survey Paper",
    "conference paper": "Conference Paper",
    "short communication": "Short Communication",
}


class ManuscriptManager:
    """Manages manuscript storage, state, profile metadata, and section versioning."""

    def __init__(self, storage_dir: Path = MANUSCRIPTS_DIR):
        self.storage_dir = Path(storage_dir)
        self.storage_dir.mkdir(parents=True, exist_ok=True)

    def _file_path(self, manuscript_id: str) -> Path:
        return self.storage_dir / f"{manuscript_id}.json"

    def list_manuscripts(self) -> list[dict[str, Any]]:
        """List summary of all existing manuscripts."""
        manuscripts = []
        for p in sorted(self.storage_dir.glob("*.json"), key=lambda x: x.stat().st_mtime, reverse=True):
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                sections = data.get("sections", [])
                completed_count = sum(1 for s in sections if s.get("generation_status") == "approved")
                drafted_count = sum(1 for s in sections if s.get("generation_status") == "drafted")
                manuscripts.append({
                    "manuscript_id": data.get("manuscript_id") or p.stem,
                    "title": data.get("title") or "Untitled Manuscript",
                    "topic": data.get("topic") or "",
                    "domain": data.get("domain") or "",
                    "paper_type": data.get("paper_type") or "Original Research Paper",
                    "target_publisher": data.get("target_publisher") or "Generic Academic Format",
                    "target_journal": data.get("target_journal") or "",
                    "total_sections": len(sections),
                    "approved_sections": completed_count,
                    "drafted_sections": drafted_count,
                    "progress_percentage": round((completed_count / len(sections)) * 100) if sections else 0,
                    "created_at": data.get("created_at"),
                    "updated_at": data.get("updated_at"),
                })
            except Exception:
                continue
        return manuscripts

    def get_manuscript(self, manuscript_id: str) -> dict[str, Any] | None:
        """Load full manuscript record by ID."""
        path = self._file_path(manuscript_id)
        if not path.is_file():
            return None
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return None

    def save_manuscript(self, manuscript: dict[str, Any]) -> None:
        """Save manuscript record atomically."""
        manuscript_id = manuscript.get("manuscript_id")
        if not manuscript_id:
            manuscript_id = f"ms_{uuid.uuid4().hex[:12]}"
            manuscript["manuscript_id"] = manuscript_id

        manuscript["updated_at"] = _now_iso()
        path = self._file_path(manuscript_id)
        path.write_text(json.dumps(manuscript, indent=2, ensure_ascii=False), encoding="utf-8")

    def create_manuscript(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Create a new manuscript with profile metadata and generate initial paper structure."""
        manuscript_id = payload.get("manuscript_id") or f"ms_{uuid.uuid4().hex[:12]}"
        paper_type = payload.get("paper_type") or "Original Research Paper"
        title = payload.get("title") or "Untitled Research Manuscript"

        now = _now_iso()

        manuscript: dict[str, Any] = {
            "manuscript_id": manuscript_id,
            "title": title,
            "topic": payload.get("topic") or title,
            "domain": payload.get("domain") or "Computer Science / Artificial Intelligence",
            "keywords": payload.get("keywords") or [],
            "problem_statement": payload.get("problem_statement") or "",
            "research_objectives": payload.get("research_objectives") or [],
            "research_questions": payload.get("research_questions") or [],
            "research_gap": payload.get("research_gap") or "",
            "expected_contributions": payload.get("expected_contributions") or [],
            "paper_type": paper_type,
            "proposed_methodology": payload.get("proposed_methodology") or "",
            "dataset_info": payload.get("dataset_info") or "",
            "experimental_status": payload.get("experimental_status") or "planned",  # planned | in_progress | completed
            "experimental_results": sanitize_experimental_results(payload.get("experimental_results") or ""),
            "target_publisher": payload.get("target_publisher") or "Generic Academic Format",
            "target_journal": payload.get("target_journal") or "",
            "author_info": parse_author_entries(payload.get("author_info") or []),
            "writing_preferences": payload.get("writing_preferences") or {
                "tone": "academic_formal",
                "reference_style": "ieee",
            },
            "citations": payload.get("citations") or [],
            "sections": [],
            "research_gaps": payload.get("research_gaps") or [],
            "accepted_research_gaps": payload.get("accepted_research_gaps") or [],
            "gap_analysis_report": payload.get("gap_analysis_report") or None,
            "novelty_report": payload.get("novelty_report") or None,
            "candidate_contributions": payload.get("candidate_contributions") or [],
            "accepted_contributions": payload.get("accepted_contributions") or [],
            "refined_rq_objectives": payload.get("refined_rq_objectives") or None,
            "hypotheses": payload.get("hypotheses") or [],
            "accepted_hypotheses": payload.get("accepted_hypotheses") or [],
            "manuscript_hypotheses_added": payload.get("manuscript_hypotheses_added") or [],
            "hypothesis_generation_report": payload.get("hypothesis_generation_report") or None,
            "experiment_designs": payload.get("experiment_designs") or [],
            "experiment_executions": payload.get("experiment_executions") or [],
            "experiment_results": payload.get("experiment_results") or [],
            "experiment_design_report": payload.get("experiment_design_report") or None,
            "validation_report": payload.get("validation_report") or None,
            "validation_history": payload.get("validation_history") or [],
            "journal_profile": payload.get("journal_profile") or None,
            "formatting_config": payload.get("formatting_config") or None,
            "formatted_preview": payload.get("formatted_preview") or None,
            "approved_journal_requirements": bool(payload.get("approved_journal_requirements", False)),
            "submission_readiness_report": payload.get("submission_readiness_report") or None,
            "exports": payload.get("exports") or [],
            "created_at": now,
            "updated_at": now,
        }

        # Generate structure sections
        sections = self.build_structure_sections(paper_type, manuscript)
        manuscript["sections"] = sections

        self.save_manuscript(manuscript)
        return manuscript

    def build_structure_sections(self, paper_type: str, profile: dict[str, Any]) -> list[dict[str, Any]]:
        """Construct empty section records based on paper type template."""
        canonical = PAPER_TYPE_ALIASES.get((paper_type or "").strip().lower(), paper_type)
        template = PAPER_STRUCTURES.get(canonical) or PAPER_STRUCTURES["Original Research Paper"]
        now = _now_iso()
        sections = []

        for idx, item in enumerate(template, start=1):
            title = item["title"]
            s_id = slugify(title)

            # Prepopulate title/abstract/keywords if provided in profile
            initial_content = ""
            status = "not_started"
            if s_id == "title":
                initial_content = f"# {profile.get('title') or 'Research Manuscript'}"
                status = "drafted"
            elif s_id == "keywords":
                kws = profile.get("keywords") or []
                if kws:
                    initial_content = "**Keywords:** " + (", ".join(kws) if isinstance(kws, list) else str(kws))
                    status = "drafted"

            sections.append({
                "section_id": s_id,
                "section_order": idx,
                "section_title": title,
                "subsections": item.get("subsections", []),
                "content": initial_content,
                "evidence_references": [],
                "generation_status": status,  # not_started | generating | drafted | approved
                "verification_status": "unverified",  # unverified | verified | flagged
                "verification_notes": "",
                "word_count": len(initial_content.split()) if initial_content else 0,
                "version": 1 if initial_content else 0,
                "updated_at": now,
                "version_history": [
                    {
                        "version": 1,
                        "content": initial_content,
                        "action": "initial_structure",
                        "timestamp": now,
                    }
                ] if initial_content else [],
            })

        return sections

    def update_profile(self, manuscript_id: str, updates: dict[str, Any]) -> dict[str, Any]:
        """Update manuscript profile fields."""
        ms = self.get_manuscript(manuscript_id)
        if not ms:
            raise ValueError(f"Manuscript {manuscript_id} not found.")

        allowed_fields = {
            "title", "topic", "domain", "keywords", "problem_statement",
            "research_objectives", "research_questions", "research_gap",
            "expected_contributions", "paper_type", "proposed_methodology",
            "dataset_info", "experimental_status", "experimental_results",
            "target_publisher", "target_journal", "author_info", "writing_preferences"
        }

        for k, v in updates.items():
            if k not in allowed_fields:
                continue
            if k == "experimental_results":
                ms[k] = sanitize_experimental_results(v, existing=ms.get("experimental_results"))
            elif k == "author_info":
                ms[k] = parse_author_entries(v)
            else:
                ms[k] = v

        self.save_manuscript(ms)
        return ms

    def generate_structure(self, manuscript_id: str, paper_type: str | None = None) -> list[dict[str, Any]]:
        """Reset or change the section structure of an existing manuscript."""
        ms = self.get_manuscript(manuscript_id)
        if not ms:
            raise ValueError(f"Manuscript {manuscript_id} not found.")

        p_type = paper_type or ms.get("paper_type") or "Original Research Paper"
        ms["paper_type"] = p_type

        # Retain approved or drafted content where section_id matches
        old_by_id = {s["section_id"]: s for s in ms.get("sections", [])}
        new_sections = self.build_structure_sections(p_type, ms)

        for ns in new_sections:
            sid = ns["section_id"]
            if sid in old_by_id and old_by_id[sid].get("content"):
                old = old_by_id[sid]
                ns["content"] = old["content"]
                ns["generation_status"] = old["generation_status"]
                ns["verification_status"] = old.get("verification_status", "unverified")
                ns["verification_notes"] = old.get("verification_notes", "")
                ns["evidence_references"] = old.get("evidence_references", [])
                ns["word_count"] = old.get("word_count", 0)
                ns["version_history"] = old.get("version_history", [])

        ms["sections"] = new_sections
        self.save_manuscript(ms)
        return new_sections

    def get_section(self, manuscript_id: str, section_id: str) -> dict[str, Any] | None:
        """Find a specific section in the manuscript."""
        ms = self.get_manuscript(manuscript_id)
        if not ms:
            return None
        for s in ms.get("sections", []):
            if s["section_id"] == section_id:
                return s
        return None

    def update_section(
        self,
        manuscript_id: str,
        section_id: str,
        content: str,
        evidence_references: list[int] | None = None,
        action: str = "manual_edit",
        status: str | None = None,
        allow_approved_overwrite: bool = True,
        generation_metadata: dict[str, Any] | None = None,
        evidence_provenance: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Update section content and append a snapshot to version history without silent approved overwrite."""
        ms = self.get_manuscript(manuscript_id)
        if not ms:
            raise ValueError(f"Manuscript {manuscript_id} not found.")

        now = _now_iso()
        target = None
        for s in ms.get("sections", []):
            if s["section_id"] == section_id:
                target = s
                break

        if not target:
            raise ValueError(f"Section {section_id} not found in manuscript {manuscript_id}.")

        if target.get("generation_status") == "approved" and not allow_approved_overwrite:
            raise ValueError(
                f"Section '{section_id}' is researcher-approved and cannot be silently overwritten by AI generation."
            )

        # Version history
        v_hist = target.get("version_history", [])
        new_v = len(v_hist) + 1
        v_hist.append({
            "version": new_v,
            "content": content,
            "action": action,
            "timestamp": now,
            "generation_metadata": generation_metadata or {},
        })

        target["content"] = content
        target["version"] = new_v
        target["word_count"] = len(content.split()) if content else 0
        target["updated_at"] = now
        target["version_history"] = v_hist

        if generation_metadata is not None:
            target["generation_metadata"] = generation_metadata
        if evidence_provenance is not None:
            target["evidence_provenance"] = evidence_provenance
        if evidence_references is not None:
            target["evidence_references"] = sorted(list(set(evidence_references)))

        if status:
            target["generation_status"] = status
        elif target.get("generation_status") == "not_started" and content.strip():
            target["generation_status"] = "drafted"

        self.save_manuscript(ms)
        return target

    def approve_section(
        self,
        manuscript_id: str,
        section_id: str,
        decision: str = "approved",
        note: str = "",
        decided_by: str = "researcher",
    ) -> dict[str, Any]:
        """Mark section as approved or rejected by the researcher."""
        dec = (decision or "approved").strip().lower()
        if dec not in ("approved", "rejected", "drafted"):
            raise ValueError("decision must be 'approved', 'rejected', or 'drafted'.")

        ms = self.get_manuscript(manuscript_id)
        if not ms:
            raise ValueError(f"Manuscript {manuscript_id} not found.")

        for s in ms.get("sections", []):
            if s["section_id"] == section_id:
                s["generation_status"] = "approved" if dec == "approved" else ("rejected" if dec == "rejected" else "drafted")
                s["approval_status"] = dec
                s["approval_note"] = note
                s["approved_by"] = decided_by
                s["updated_at"] = _now_iso()
                self.save_manuscript(ms)
                return s

        raise ValueError(f"Section {section_id} not found in manuscript {manuscript_id}.")

    def get_section_versions(
        self,
        manuscript_id: str,
        section_id: str,
        compare_v1: int | None = None,
        compare_v2: int | None = None,
    ) -> dict[str, Any]:
        """Retrieve section version history and optional line-level comparison between two versions."""
        sec = self.get_section(manuscript_id, section_id)
        if not sec:
            raise ValueError(f"Section {section_id} not found in manuscript {manuscript_id}.")

        history = sec.get("version_history", [])
        diff_summary = None
        if compare_v1 is not None and compare_v2 is not None:
            import difflib
            v1_entry = next((v for v in history if v.get("version") == compare_v1), None)
            v2_entry = next((v for v in history if v.get("version") == compare_v2), None)
            if not v1_entry or not v2_entry:
                raise ValueError(f"Requested version(s) {compare_v1}, {compare_v2} not found.")
            diff_lines = list(
                difflib.unified_diff(
                    (v1_entry.get("content") or "").splitlines(),
                    (v2_entry.get("content") or "").splitlines(),
                    fromfile=f"v{compare_v1}",
                    tofile=f"v{compare_v2}",
                    lineterm="",
                )
            )
            diff_summary = {
                "from_version": compare_v1,
                "to_version": compare_v2,
                "unified_diff": "\n".join(diff_lines),
                "has_changes": len(diff_lines) > 0,
            }

        return {
            "section_id": section_id,
            "current_version": sec.get("version", 0),
            "version_history": history,
            "comparison": diff_summary,
        }

    def restore_section_version(self, manuscript_id: str, section_id: str, version: int) -> dict[str, Any]:
        """Restore a previous revision from version history."""
        ms = self.get_manuscript(manuscript_id)
        if not ms:
            raise ValueError(f"Manuscript {manuscript_id} not found.")

        for s in ms.get("sections", []):
            if s["section_id"] == section_id:
                for rev in s.get("version_history", []):
                    if rev.get("version") == version:
                        return self.update_section(
                            manuscript_id=manuscript_id,
                            section_id=section_id,
                            content=rev.get("content", ""),
                            action=f"restore_version_{version}",
                        )
                raise ValueError(f"Version {version} not found in section {section_id}.")

        raise ValueError(f"Section {section_id} not found.")

    def get_context_for_generation(self, manuscript_id: str, current_section_id: str) -> dict[str, Any]:
        """Gather context from approved/drafted earlier sections to ensure cross-section continuity."""
        ms = self.get_manuscript(manuscript_id)
        if not ms:
            return {}

        prior_sections = []
        for s in ms.get("sections", []):
            if s["section_id"] == current_section_id:
                break
            if s.get("content") and s.get("generation_status") in ("approved", "drafted"):
                # Pass clean summary of earlier section
                snippet = s["content"][:900]
                prior_sections.append(f"### {s['section_title']}\n{snippet}")

        return {
            "profile": ms,
            "prior_sections_context": "\n\n".join(prior_sections) if prior_sections else "No prior sections available.",
            "citations": ms.get("citations", []),
        }
