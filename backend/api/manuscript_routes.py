"""Manuscript Studio API Endpoints for ResearchMind.

Provides endpoints for manuscript profile management, section-by-section drafting,
research integrity verification, version history restoration, and complete paper draft assembly.
"""

from __future__ import annotations

from typing import Any
from fastapi import APIRouter, HTTPException
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

from backend.manuscript.citation_manager import CitationManager
from backend.manuscript.journal_formatter import get_available_publishers, get_publisher_profile
from backend.manuscript.manuscript_manager import ManuscriptManager
from backend.manuscript.manuscript_validator import ManuscriptValidator
from backend.manuscript.paper_writer import PaperWriter

router = APIRouter(
    prefix="/api/manuscripts",
    tags=["Manuscript Studio"],
)

manager = ManuscriptManager()
writer = PaperWriter(manager=manager)
validator = ManuscriptValidator()


# ---------------------------------------------------------------------------
# Pydantic Schemas
# ---------------------------------------------------------------------------

class CreateManuscriptRequest(BaseModel):
    title: str = Field(min_length=3, max_length=500)
    topic: str | None = None
    domain: str | None = "Computer Science / Artificial Intelligence"
    keywords: list[str] | None = Field(default_factory=list)
    problem_statement: str | None = ""
    research_objectives: list[str] | None = Field(default_factory=list)
    research_questions: list[str] | None = Field(default_factory=list)
    research_gap: str | None = ""
    expected_contributions: list[str] | None = Field(default_factory=list)
    paper_type: str | None = "Original Research Paper"
    proposed_methodology: str | None = ""
    dataset_info: str | None = ""
    experimental_status: str | None = "planned"  # planned | in_progress | completed
    experimental_results: str | None = ""
    target_publisher: str | None = "Generic Academic Format"
    target_journal: str | None = ""
    author_info: list[dict[str, Any]] | None = Field(default_factory=list)
    writing_preferences: dict[str, Any] | None = Field(default_factory=dict)


class UpdateManuscriptProfileRequest(BaseModel):
    title: str | None = None
    topic: str | None = None
    domain: str | None = None
    keywords: list[str] | None = None
    problem_statement: str | None = None
    research_objectives: list[str] | None = None
    research_questions: list[str] | None = None
    research_gap: str | None = None
    expected_contributions: list[str] | None = None
    paper_type: str | None = None
    proposed_methodology: str | None = None
    dataset_info: str | None = None
    experimental_status: str | None = None
    experimental_results: str | None = None
    target_publisher: str | None = None
    target_journal: str | None = None
    author_info: list[dict[str, Any]] | None = None
    writing_preferences: dict[str, Any] | None = None


class GenerateStructureRequest(BaseModel):
    paper_type: str | None = None


class GenerateSectionRequest(BaseModel):
    custom_instructions: str = ""
    action: str = "generate"  # generate | regenerate | expand | shorten | improve_academic_writing | add_citations


class UpdateSectionContentRequest(BaseModel):
    content: str
    evidence_references: list[int] | None = None
    action: str = "manual_edit"


class RestoreVersionRequest(BaseModel):
    version: int


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.get("/publishers")
async def list_publishers():
    """List supported academic publisher profiles."""
    return {
        "status": "success",
        "publishers": get_available_publishers(),
    }


@router.get("")
async def list_manuscripts():
    """List summary of all saved manuscripts."""
    return {
        "status": "success",
        "manuscripts": manager.list_manuscripts(),
    }


@router.post("")
async def create_manuscript(req: CreateManuscriptRequest):
    """Create a new manuscript profile and build its section structure."""
    try:
        res = manager.create_manuscript(req.model_dump())
        return {
            "status": "success",
            "message": "Manuscript created successfully.",
            "manuscript": res,
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/{manuscript_id}")
async def get_manuscript(manuscript_id: str):
    """Retrieve full manuscript profile, sections, and citations."""
    ms = manager.get_manuscript(manuscript_id)
    if not ms:
        raise HTTPException(status_code=404, detail="Manuscript not found.")
    return {
        "status": "success",
        "manuscript": ms,
    }


@router.put("/{manuscript_id}")
async def update_manuscript_profile(manuscript_id: str, req: UpdateManuscriptProfileRequest):
    """Update manuscript profile metadata."""
    try:
        updates = {k: v for k, v in req.model_dump().items() if v is not None}
        updated = manager.update_profile(manuscript_id, updates)
        return {
            "status": "success",
            "message": "Manuscript profile updated.",
            "manuscript": updated,
        }
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.post("/{manuscript_id}/generate-structure")
async def generate_structure(manuscript_id: str, req: GenerateStructureRequest):
    """Generate or update paper section structure according to paper type."""
    try:
        sections = manager.generate_structure(manuscript_id, req.paper_type)
        return {
            "status": "success",
            "paper_type": req.paper_type,
            "sections": sections,
        }
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/{manuscript_id}/sections")
async def list_sections(manuscript_id: str):
    """List all sections of a manuscript."""
    ms = manager.get_manuscript(manuscript_id)
    if not ms:
        raise HTTPException(status_code=404, detail="Manuscript not found.")
    return {
        "status": "success",
        "sections": ms.get("sections", []),
    }


@router.get("/{manuscript_id}/sections/{section_id}")
async def get_section(manuscript_id: str, section_id: str):
    """Get single section content, version history, and verification notes."""
    sec = manager.get_section(manuscript_id, section_id)
    if not sec:
        raise HTTPException(status_code=404, detail="Section not found.")
    return {
        "status": "success",
        "section": sec,
    }


@router.post("/{manuscript_id}/sections/{section_id}/generate")
async def generate_section(manuscript_id: str, section_id: str, req: GenerateSectionRequest):
    """Generate an individual section using grounded retrieval and local Qwen."""
    try:
        res = await run_in_threadpool(
            writer.generate_single_section,
            manuscript_id=manuscript_id,
            section_id=section_id,
            custom_instructions=req.custom_instructions,
            action=req.action or "generate",
        )
        return {
            "status": "success",
            **res,
        }
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Section generation failed: {exc}")


@router.post("/{manuscript_id}/sections/{section_id}/regenerate")
async def regenerate_section(manuscript_id: str, section_id: str, req: GenerateSectionRequest):
    """Regenerate or refine section content with specific actions (expand, shorten, improve, add_citations)."""
    try:
        res = await run_in_threadpool(
            writer.generate_single_section,
            manuscript_id=manuscript_id,
            section_id=section_id,
            custom_instructions=req.custom_instructions,
            action=req.action or "regenerate",
        )
        return {
            "status": "success",
            **res,
        }
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Section regeneration failed: {exc}")


@router.put("/{manuscript_id}/sections/{section_id}")
async def update_section(manuscript_id: str, section_id: str, req: UpdateSectionContentRequest):
    """Manually update section content and record version history snapshot."""
    try:
        updated = manager.update_section(
            manuscript_id=manuscript_id,
            section_id=section_id,
            content=req.content,
            evidence_references=req.evidence_references,
            action=req.action or "manual_edit",
        )
        # Re-verify
        ms = manager.get_manuscript(manuscript_id)
        cit_mgr = CitationManager(ms.get("citations", []))
        verif = validator.verify_section(updated, ms, cit_mgr)
        updated["verification_status"] = verif["status"]
        updated["verification_notes"] = "; ".join([i["message"] for i in verif.get("issues", [])] + verif.get("warnings", []))
        manager.save_manuscript(ms)

        return {
            "status": "success",
            "section": updated,
            "verification": verif,
        }
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.post("/{manuscript_id}/sections/{section_id}/approve")
async def approve_section(manuscript_id: str, section_id: str):
    """Approve a section content."""
    try:
        approved = manager.approve_section(manuscript_id, section_id)
        return {
            "status": "success",
            "section": approved,
        }
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.post("/{manuscript_id}/sections/{section_id}/restore")
async def restore_section_version(manuscript_id: str, section_id: str, req: RestoreVersionRequest):
    """Restore a previous version of a section."""
    try:
        restored = manager.restore_section_version(manuscript_id, section_id, req.version)
        return {
            "status": "success",
            "section": restored,
        }
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.post("/{manuscript_id}/sections/{section_id}/verify")
async def verify_section(manuscript_id: str, section_id: str):
    """Verify research integrity, citation consistency, and completeness of a section."""
    ms = manager.get_manuscript(manuscript_id)
    if not ms:
        raise HTTPException(status_code=404, detail="Manuscript not found.")
    sec = manager.get_section(manuscript_id, section_id)
    if not sec:
        raise HTTPException(status_code=404, detail="Section not found.")

    cit_mgr = CitationManager(ms.get("citations", []))
    rep = validator.verify_section(sec, ms, cit_mgr)

    sec["verification_status"] = rep["status"]
    sec["verification_notes"] = "; ".join([i["message"] for i in rep.get("issues", [])] + rep.get("warnings", []))
    manager.save_manuscript(ms)

    return {
        "status": "success",
        "verification": rep,
    }


@router.post("/{manuscript_id}/generate-draft")
async def generate_draft(manuscript_id: str):
    """Generate all pending sections sequentially and assemble complete draft."""
    try:
        res = await run_in_threadpool(writer.generate_all_pending_sections, manuscript_id)
        return res
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Draft generation failed: {exc}")


@router.get("/{manuscript_id}/draft")
async def get_complete_draft(manuscript_id: str):
    """Retrieve full assembled draft markdown, table of contents, citations, and validation report."""
    try:
        res = writer.assemble_complete_draft(manuscript_id)
        return res
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.delete("/{manuscript_id}")
async def delete_manuscript(manuscript_id: str):
    """Delete a manuscript record."""
    path = manager.storage_dir / f"{manuscript_id}.json"
    if path.is_file():
        path.unlink()
        return {"status": "success", "message": "Manuscript deleted."}
    raise HTTPException(status_code=404, detail="Manuscript not found.")
