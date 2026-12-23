"""Paper Writer Coordinator for ResearchMind Manuscript Studio.

Coordinates section-by-section draft generation, complete draft assembly,
cross-section continuity propagation, and bibliographic synchronization.
"""

from __future__ import annotations

import re
from typing import Any

from backend.manuscript.citation_manager import CitationManager
from backend.manuscript.journal_formatter import get_publisher_profile
from backend.manuscript.manuscript_manager import ManuscriptManager
from backend.manuscript.manuscript_validator import ManuscriptValidator
from backend.manuscript.section_generator import SectionGenerator


class PaperWriter:
    """Coordinates complete academic paper drafting and draft assembly."""

    def __init__(self, manager: ManuscriptManager | None = None):
        self.manager = manager or ManuscriptManager()
        self.generator = SectionGenerator()
        self.validator = ManuscriptValidator()

    def generate_single_section(
        self,
        manuscript_id: str,
        section_id: str,
        custom_instructions: str = "",
        action: str = "generate",
        paragraph_index: int | None = None,
        force_overwrite: bool = False,
    ) -> dict[str, Any]:
        """Generate or regenerate an individual section and save it to the manuscript."""
        ms = self.manager.get_manuscript(manuscript_id)
        if not ms:
            raise ValueError(f"Manuscript {manuscript_id} not found.")

        target_section = None
        for s in ms.get("sections", []):
            if s["section_id"] == section_id:
                target_section = s
                break

        if not target_section:
            raise ValueError(f"Section {section_id} not found in manuscript {manuscript_id}.")

        # Protect researcher-approved sections from accidental/silent AI overwrite
        if target_section.get("generation_status") == "approved" and not force_overwrite:
            return {
                "status": "approved_section_protected",
                "message": (
                    f"Section '{target_section.get('section_title')}' is researcher-approved. "
                    "Pass force_overwrite=true to create a new revision without discarding approved history."
                ),
                "section": target_section,
                "citations": ms.get("citations", []),
            }

        # Initialize citation manager from stored sources
        cit_mgr = CitationManager(ms.get("citations", []))

        # Context from prior approved/drafted sections
        ctx = self.manager.get_context_for_generation(manuscript_id, section_id)
        prior_context = ctx.get("prior_sections_context", "")

        # Special handling for References section
        if section_id == "references":
            pub_profile = get_publisher_profile(ms.get("target_publisher"), ms.get("target_journal"))
            style = ms.get("writing_preferences", {}).get("reference_style") or pub_profile.get("citation_style", "ieee")
            content = "# References\n\n" + cit_mgr.render_references_section(style=style)
            used_citations = [s["index"] for s in cit_mgr.get_all_sources()]
            gen_meta = {"action": action, "retrieval_status": "local_registry", "llm_status": "not_needed"}
            provenance: list[dict[str, Any]] = []
        else:
            gen_res = self.generator.generate_section_structured(
                manuscript_profile=ms,
                section=target_section,
                prior_context=prior_context,
                citation_manager=cit_mgr,
                custom_instructions=custom_instructions,
                action=action,
                paragraph_index=paragraph_index,
            )
            if gen_res["status"] in ("llm_failed", "retrieval_failed"):
                # Fail closed: preserve existing section content & version history untouched
                return {
                    "status": gen_res["status"],
                    "message": gen_res["message"],
                    "section": target_section,
                    "generation_metadata": gen_res["generation_metadata"],
                    "citations": ms.get("citations", []),
                }
            content = gen_res["content"]
            used_citations = gen_res["used_citations"]
            gen_meta = gen_res["generation_metadata"]
            provenance = gen_res.get("evidence_provenance", [])

        # Save updated citations back to manuscript
        ms["citations"] = cit_mgr.to_dict_list()
        self.manager.save_manuscript(ms)

        # Update section content and record version
        new_status = "drafted" if target_section.get("generation_status") != "approved" else "approved"
        updated_sec = self.manager.update_section(
            manuscript_id=manuscript_id,
            section_id=section_id,
            content=content,
            evidence_references=used_citations,
            action=action if paragraph_index is None else f"regenerate_paragraph_{paragraph_index}",
            status=new_status,
            allow_approved_overwrite=force_overwrite,
            generation_metadata=gen_meta,
            evidence_provenance=provenance,
        )

        # Run integrity verification + cross-section consistency check
        ms = self.manager.get_manuscript(manuscript_id)
        updated_sec = next(s for s in ms["sections"] if s["section_id"] == section_id)
        verif_report = self.validator.verify_section(updated_sec, ms, cit_mgr)
        consistency_report = self.validator.check_cross_section_consistency(ms, cit_mgr)
        verif_report["consistency"] = consistency_report
        updated_sec["verification_status"] = verif_report["status"]
        updated_sec["verification_notes"] = "; ".join(
            [i["message"] for i in verif_report.get("issues", [])] + verif_report.get("warnings", [])
        )
        updated_sec["verification_report"] = verif_report
        self.manager.save_manuscript(ms)

        return {
            "status": "success",
            "section": updated_sec,
            "verification": verif_report,
            "consistency": consistency_report,
            "citations": cit_mgr.to_dict_list(),
        }

    def generate_all_pending_sections(self, manuscript_id: str) -> dict[str, Any]:
        """Sequentially generate all not-started sections to construct the complete draft."""
        ms = self.manager.get_manuscript(manuscript_id)
        if not ms:
            raise ValueError(f"Manuscript {manuscript_id} not found.")

        generated_sections = []
        for s in ms.get("sections", []):
            sec_id = s["section_id"]
            if s.get("generation_status") in ("not_started", "") or not s.get("content"):
                res = self.generate_single_section(manuscript_id, sec_id, action="generate")
                generated_sections.append(res["section"])

        # Finally assemble complete draft
        return self.assemble_complete_draft(manuscript_id)

    def assemble_complete_draft(self, manuscript_id: str) -> dict[str, Any]:
        """Combine all approved and drafted sections into an organized academic paper draft."""
        ms = self.manager.get_manuscript(manuscript_id)
        if not ms:
            raise ValueError(f"Manuscript {manuscript_id} not found.")

        cit_mgr = CitationManager(ms.get("citations", []))
        sections = ms.get("sections", [])
        publisher_name = ms.get("target_publisher") or "Generic Academic Format"
        journal_name = ms.get("target_journal") or ""
        pub_profile = get_publisher_profile(publisher_name, journal_name)

        # Build full markdown text
        draft_parts = []
        toc_items = []

        total_word_count = 0
        approved_count = 0

        for s in sections:
            sec_id = s["section_id"]
            sec_title = s["section_title"]
            content = (s.get("content") or "").strip()

            if s.get("generation_status") == "approved":
                approved_count += 1

            if not content:
                content = f"*[Section {sec_title} has not been drafted yet.]*"

            total_word_count += len(content.split())
            toc_items.append({
                "section_id": sec_id,
                "section_title": sec_title,
                "status": s.get("generation_status", "not_started"),
                "word_count": len(content.split()),
            })

            # If section is references, update dynamically
            if sec_id == "references":
                style = ms.get("writing_preferences", {}).get("reference_style") or pub_profile.get("citation_style", "ieee")
                ref_text = cit_mgr.render_references_section(style=style)
                content = f"## References\n\n{ref_text}"

            draft_parts.append(content)

        full_document = "\n\n---\n\n".join(draft_parts)

        # Complete validation
        validation_report = self.validator.verify_entire_manuscript(ms, cit_mgr)

        return {
            "status": "success",
            "manuscript_id": manuscript_id,
            "title": ms.get("title"),
            "paper_type": ms.get("paper_type"),
            "target_publisher": publisher_name,
            "target_journal": journal_name,
            "publisher_profile": pub_profile,
            "total_words": total_word_count,
            "total_sections": len(sections),
            "approved_sections": approved_count,
            "table_of_contents": toc_items,
            "full_draft_markdown": full_document,
            "citations": cit_mgr.to_dict_list(),
            "validation": validation_report,
        }
