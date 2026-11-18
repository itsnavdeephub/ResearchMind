"""Publisher Discovery, Journal Search, Official Template Retrieval & Template Library Routes (Step 8)."""

from __future__ import annotations

from pathlib import Path
from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile
from fastapi.concurrency import run_in_threadpool

from backend.manuscript.journal_registry import JournalManager
from backend.manuscript.journal_retrieval import JournalTemplateFetcher
from backend.manuscript.template_library import TemplateLibrary

router = APIRouter(tags=["Journal Templates & Discovery"])

journal_manager = JournalManager()
template_library = TemplateLibrary()
template_fetcher = JournalTemplateFetcher(journal_manager=journal_manager, library=template_library)


# ---------------------------------------------------------------------------
# Journal & Publisher Discovery
# ---------------------------------------------------------------------------

@router.get("/api/manuscript-publishers")
async def list_publishers():
    """List supported academic publishers and official portal domains."""
    return {
        "status": "success",
        "publishers": journal_manager.list_publishers(),
    }


@router.get("/api/manuscript-journals")
async def list_journals(publisher_id: str | None = None):
    """List curated and discovered journal profiles."""
    return {
        "status": "success",
        "journals": journal_manager.list_journals(publisher_id=publisher_id),
    }


@router.get("/api/manuscript-journals/search")
async def search_journals(
    query: str = "",
    publisher_id: str | None = None,
    domain: str | None = None,
    subject: str | None = None,
    issn: str | None = None,
    keywords: str | None = None,
    manuscript_type: str | None = None,
    include_openalex: bool = True,
):
    """Search journals locally and via OpenAlex Sources without fabricating metadata."""
    kw_list = [k.strip() for k in keywords.split(",")] if keywords else None
    results = await run_in_threadpool(
        journal_manager.search_journals,
        query,
        publisher_id,
        domain,
        subject,
        issn,
        kw_list,
        manuscript_type,
        include_openalex,
    )
    return {
        "status": "success",
        "count": len(results),
        "journals": results,
    }


@router.get("/api/manuscript-journals/{journal_id}")
async def get_journal_details(journal_id: str):
    """Retrieve full style profile and verified guidelines for a single journal."""
    j = journal_manager.get_journal(journal_id)
    if not j:
        raise HTTPException(status_code=404, detail=f"Journal '{journal_id}' not found.")
    return {
        "status": "success",
        "journal": j,
    }


# ---------------------------------------------------------------------------
# Automatic Official Template & Guideline Retrieval
# ---------------------------------------------------------------------------

@router.post("/api/manuscript-journals/{journal_id}/retrieve-template")
async def retrieve_official_template(journal_id: str):
    """Discover and download official DOCX/LaTeX templates & extract author guidelines."""
    try:
        job = await run_in_threadpool(template_fetcher.retrieve, journal_id, True)
        return {
            "status": "success",
            "job": job,
            "journal": journal_manager.get_journal(journal_id),
        }
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.post("/api/manuscript-journals/{journal_id}/retrieve-guidelines")
async def retrieve_official_guidelines(journal_id: str):
    """Retrieve and parse official author guidelines HTML/PDF without forcing binary download."""
    try:
        job = await run_in_threadpool(template_fetcher.retrieve, journal_id, False)
        return {
            "status": "success",
            "job": job,
            "journal": journal_manager.get_journal(journal_id),
        }
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.post("/api/manuscript-journals/{journal_id}/refresh")
async def refresh_journal_requirements(journal_id: str):
    """Refresh official templates, checksums, and guideline requirements cleanly."""
    try:
        job = await run_in_threadpool(template_fetcher.retrieve, journal_id, True)
        return {
            "status": "success",
            "job": job,
            "journal": journal_manager.get_journal(journal_id),
        }
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.get("/api/manuscript-journals/{journal_id}/retrieval-status")
async def get_journal_retrieval_status(journal_id: str):
    """Inspect latest template retrieval job log and verification status."""
    j = journal_manager.get_journal(journal_id)
    if not j:
        raise HTTPException(status_code=404, detail=f"Journal '{journal_id}' not found.")
    return {
        "status": "success",
        "journal_id": journal_id,
        "verification_status": j.get("verification_status"),
        "last_verified_at": j.get("last_verified_at"),
        "latest_job": template_fetcher.get_retrieval_status(journal_id),
    }


# ---------------------------------------------------------------------------
# Template Library & Manual Researcher Uploads
# ---------------------------------------------------------------------------

@router.get("/api/journal-templates")
async def list_stored_templates():
    """List all officially retrieved and manually uploaded templates."""
    return {
        "status": "success",
        "templates": template_library.list_templates(),
    }


@router.get("/api/journal-templates/{template_id}")
async def get_stored_template(template_id: str):
    """Inspect metadata, version history, and extracted requirements for a template."""
    rec = template_library.get_template(template_id)
    if not rec:
        raise HTTPException(status_code=404, detail=f"Template '{template_id}' not found.")
    return {
        "status": "success",
        "template": rec,
    }


@router.post("/api/journal-templates/upload")
async def upload_manual_template(
    file: UploadFile = File(...),
    publisher_id: str = Form("generic"),
    journal_id: str = Form("custom-upload"),
    notes: str = Form(""),
):
    """Upload a DOCX, TEX, ZIP LaTeX project, or PDF author guideline securely."""
    raw = await file.read()
    try:
        rec = template_library.upload_manual_template(
            publisher_id=publisher_id,
            journal_id=journal_id,
            filename=file.filename or "uploaded_template.bin",
            raw_bytes=raw,
            content_type=file.content_type,
            notes=notes,
        )
        # Attach template_id to journal profile if it exists
        j = journal_manager.get_journal(journal_id)
        if j:
            if rec["template_id"] not in j.get("template_ids", []):
                j.setdefault("template_ids", []).append(rec["template_id"])
            ext_rules = (rec.get("extracted_guidelines") or {}).get("formatting_requirements")
            if ext_rules:
                j["formatting_requirements"] = ext_rules
            journal_manager.upsert_journal(j)
        return {
            "status": "success",
            "template": rec,
        }
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/api/journal-templates/{template_id}/extract-guidelines")
async def extract_guidelines_from_template(template_id: str):
    """Re-run guideline extraction from stored DOCX/TEX/PDF template cleanly."""
    rec = template_library.get_template(template_id)
    if not rec:
        raise HTTPException(status_code=404, detail=f"Template '{template_id}' not found.")
    extracted = template_library.extract_guidelines_from_file(Path(rec["file_path"]), source_url=rec.get("source_url"))
    rec["extracted_guidelines"] = extracted
    template_library._save_index()
    return {
        "status": "success",
        "template_id": template_id,
        "extracted_guidelines": extracted,
    }


@router.post("/api/journal-templates/{template_id}/validate")
async def validate_stored_template(template_id: str):
    """Validate checksum, file integrity, and security scan results on stored template."""
    try:
        rep = template_library.validate_template(template_id)
        return {
            "status": "success",
            "validation": rep,
        }
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.get("/api/journal-templates/{template_id}/versions")
async def get_template_versions(template_id: str):
    """List version history for a template ID."""
    rec = template_library.get_template(template_id)
    if not rec:
        raise HTTPException(status_code=404, detail=f"Template '{template_id}' not found.")
    return {
        "status": "success",
        "template_id": template_id,
        "versions": template_library.get_versions(template_id),
    }
