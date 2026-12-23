"""Manuscript Studio API Endpoints for ResearchMind.

Provides endpoints for manuscript profile management, section-by-section drafting,
research integrity verification, version history restoration, and complete paper draft assembly.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any
from fastapi import APIRouter, HTTPException
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from backend.api.journal_routes import journal_manager, template_library
from backend.manuscript.citation_manager import CitationManager
from backend.manuscript.claim_extractor import ClaimExtractor
from backend.manuscript.contribution_generator import ContributionGenerator
from backend.manuscript.evidence_collector import EvidenceCollector
from backend.manuscript.experiment_design_service import ExperimentDesignService
from backend.manuscript.experiment_recommender import export_protocol_markdown
from backend.manuscript.experiment_tracker import ExperimentTracker
from backend.manuscript.export_engine import ExportEngine
from backend.manuscript.gap_analysis_service import GapAnalysisService
from backend.manuscript.hypothesis_generator import HypothesisGenerator
from backend.manuscript.hypothesis_validator import HypothesisValidator
from backend.manuscript.journal_formatter import (
    JournalFormattingEngine,
    get_available_publishers,
    get_publisher_profile,
)
from backend.manuscript.manuscript_manager import ManuscriptManager
from backend.manuscript.manuscript_validator import ManuscriptValidator
from backend.manuscript.novelty_analyzer import NoveltyAnalyzer
from backend.manuscript.paper_writer import PaperWriter
from backend.manuscript.reference_verifier import ReferenceVerifier
from backend.manuscript.submission_validator import SubmissionReadinessValidator
from backend.manuscript.validation_orchestrator import ValidationOrchestrator

router = APIRouter(
    prefix="/api/manuscripts",
    tags=["Manuscript Studio"],
)

manager = ManuscriptManager()
writer = PaperWriter(manager=manager)
validator = ManuscriptValidator()
claim_extractor = ClaimExtractor()
reference_verifier = ReferenceVerifier()
evidence_collector = EvidenceCollector()
gap_service = GapAnalysisService()
novelty_analyzer = NoveltyAnalyzer()
contribution_generator = ContributionGenerator()
hypothesis_validator = HypothesisValidator()
hypothesis_generator = HypothesisGenerator(validator=hypothesis_validator)
experiment_service = ExperimentDesignService()
export_engine = ExportEngine()
validation_orchestrator = ValidationOrchestrator(
    claim_extractor=claim_extractor,
    evidence_collector=evidence_collector,
    reference_verifier=reference_verifier,
    validator=validator,
)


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
    experimental_results: str | list[dict[str, Any]] | dict[str, Any] | None = ""
    target_publisher: str | None = "Generic Academic Format"
    target_journal: str | None = ""
    author_info: list[dict[str, Any]] | None = Field(default_factory=list)
    writing_preferences: dict[str, Any] | None = Field(default_factory=dict)
    citations: list[dict[str, Any]] | None = Field(default_factory=list)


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
    experimental_results: str | list[dict[str, Any]] | dict[str, Any] | None = None
    target_publisher: str | None = None
    target_journal: str | None = None
    author_info: list[dict[str, Any]] | None = None
    writing_preferences: dict[str, Any] | None = None
    citations: list[dict[str, Any]] | None = None


class GenerateStructureRequest(BaseModel):
    paper_type: str | None = None


class GenerateSectionRequest(BaseModel):
    custom_instructions: str = ""
    action: str = "generate"  # generate | regenerate | expand | shorten | improve_academic_writing | add_citations
    paragraph_index: int | None = None
    force_overwrite: bool = False


class ApproveSectionRequest(BaseModel):
    decision: str = Field(default="approved", description="approved | rejected | drafted")
    note: str = ""
    decided_by: str = "researcher"


class UpdateSectionContentRequest(BaseModel):
    content: str
    evidence_references: list[int] | None = None
    action: str = "manual_edit"


class RestoreVersionRequest(BaseModel):
    version: int


class ApproveCitationRequest(BaseModel):
    approved_by: str = "researcher"
    note: str = ""


class VerifyClaimRequest(BaseModel):
    claim_text: str | None = None
    allow_heuristic_fallback: bool = False


class GapDecisionRequest(BaseModel):
    decision: str = Field(..., description="accepted | rejected | pending")
    note: str = ""
    decided_by: str = "researcher"


class ContributionDecisionRequest(BaseModel):
    decision: str = Field(..., description="accepted | rejected | pending")
    edited_statement: str | None = None
    edited_explanation: str | None = None
    note: str = ""
    decided_by: str = "researcher"


class UpdateHypothesisRequest(BaseModel):
    hypothesis_statement: str | None = None
    hypothesis_type: str | None = None
    null_alternative_pair: dict[str, Any] | None = None
    variables_involved: list[dict[str, Any]] | None = None
    suggested_measurement_approach: str | None = None
    research_rationale: str | None = None
    testability_explanation: str | None = None


class HypothesisDecisionRequest(BaseModel):
    decision: str = Field(..., description="accepted | rejected | pending")
    note: str = ""
    decided_by: str = "researcher"
    add_to_manuscript: bool | None = None


class DesignExperimentsRequest(BaseModel):
    hypothesis_ids: list[str] | None = None


class UpdateExperimentRequest(BaseModel):
    experiment_title: str | None = None
    experiment_objective: str | None = None
    dataset_requirements: str | None = None
    model_or_algorithm_requirements: str | None = None
    experimental_conditions: list[str] | None = None
    expected_observations: str | None = None
    limitations: list[str] | None = None
    reproducibility_requirements: list[str] | None = None
    experimental_configuration: dict[str, Any] | None = None
    independent_variables: list[dict[str, Any]] | None = None
    dependent_variables: list[dict[str, Any]] | None = None
    control_variables: list[dict[str, Any]] | None = None
    dataset_decision: dict[str, Any] | None = None
    custom_dataset: dict[str, Any] | None = None
    model_decision: dict[str, Any] | None = None
    metric_decision: dict[str, Any] | None = None


class ApproveExperimentRequest(BaseModel):
    decision: str = Field(default="approved", description="approved | rejected | pending")
    note: str = ""
    approved_by: str = "researcher"


class ExecuteExperimentRequest(BaseModel):
    dataset_version: str = ""
    model_version: str = ""
    random_seed: int | None = None
    execution_mode: str = "dry_run_validation"


class RecordExperimentResultsRequest(BaseModel):
    metrics: dict[str, Any] = Field(..., description="Actual observed experimental metrics")
    dataset_version: str = ""
    model_version: str = ""
    random_seed: int | None = None
    notes: str = ""
    recorded_by: str = "researcher"


class ExportProtocolRequest(BaseModel):
    format: str = Field(default="markdown", description="markdown | json")


class ValidateManuscriptRequest(BaseModel):
    verify_claims: bool = True
    verify_references: bool = True


class ReviewValidationIssueRequest(BaseModel):
    decision: str = Field(..., description="reviewed | dismissed | pending | applied")
    note: str = ""
    reviewed_by: str = "researcher"


class ApplyValidationSuggestionRequest(BaseModel):
    corrected_content: str = Field(..., min_length=1)
    section_id: str | None = None
    reviewed_by: str = "researcher"


class SetTargetJournalRequest(BaseModel):
    journal_id: str
    custom_formatting_requirements: dict[str, Any] | None = None
    approved_requirements: bool | None = None


class FormatManuscriptRequest(BaseModel):
    journal_id: str | None = None
    custom_formatting_requirements: dict[str, Any] | None = None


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
            paragraph_index=req.paragraph_index,
            force_overwrite=req.force_overwrite,
        )
        if res.get("status") == "approved_section_protected":
            raise HTTPException(status_code=409, detail=res.get("message"))
        return res
    except HTTPException:
        raise
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Section generation failed: {exc}")


@router.post("/{manuscript_id}/sections/{section_id}/regenerate")
async def regenerate_section(manuscript_id: str, section_id: str, req: GenerateSectionRequest):
    """Regenerate a section or a single paragraph (via paragraph_index) cleanly."""
    try:
        res = await run_in_threadpool(
            writer.generate_single_section,
            manuscript_id=manuscript_id,
            section_id=section_id,
            custom_instructions=req.custom_instructions,
            action=req.action or "regenerate",
            paragraph_index=req.paragraph_index,
            force_overwrite=req.force_overwrite,
        )
        if res.get("status") == "approved_section_protected":
            raise HTTPException(status_code=409, detail=res.get("message"))
        return res
    except HTTPException:
        raise
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Section regeneration failed: {exc}")


@router.post("/{manuscript_id}/sections/{section_id}/improve")
async def improve_section_writing(manuscript_id: str, section_id: str, req: GenerateSectionRequest | None = None):
    """Improve academic writing quality, transitions, and clarity while preserving numbers & citations."""
    payload = req or GenerateSectionRequest(action="improve_academic_writing")
    try:
        res = await run_in_threadpool(
            writer.generate_single_section,
            manuscript_id=manuscript_id,
            section_id=section_id,
            custom_instructions=payload.custom_instructions,
            action="improve_academic_writing",
            paragraph_index=payload.paragraph_index,
            force_overwrite=payload.force_overwrite,
        )
        if res.get("status") == "approved_section_protected":
            raise HTTPException(status_code=409, detail=res.get("message"))
        return res
    except HTTPException:
        raise
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Academic improvement failed: {exc}")


@router.get("/{manuscript_id}/sections/{section_id}/versions")
async def list_section_versions(
    manuscript_id: str,
    section_id: str,
    compare_v1: int | None = None,
    compare_v2: int | None = None,
):
    """List section version history and optionally compare two revisions."""
    try:
        data = manager.get_section_versions(
            manuscript_id=manuscript_id,
            section_id=section_id,
            compare_v1=compare_v1,
            compare_v2=compare_v2,
        )
        return {
            "status": "success",
            **data,
        }
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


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
        consistency = validator.check_cross_section_consistency(ms, cit_mgr)
        verif["consistency"] = consistency
        updated["verification_status"] = verif["status"]
        updated["verification_notes"] = "; ".join([i["message"] for i in verif.get("issues", [])] + verif.get("warnings", []))
        updated["verification_report"] = verif
        manager.save_manuscript(ms)

        return {
            "status": "success",
            "section": updated,
            "verification": verif,
            "consistency": consistency,
        }
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.post("/{manuscript_id}/sections/{section_id}/approve")
async def approve_section(
    manuscript_id: str,
    section_id: str,
    req: ApproveSectionRequest | None = None,
):
    """Approve or reject a section content explicitly."""
    payload = req or ApproveSectionRequest(decision="approved")
    try:
        decided = manager.approve_section(
            manuscript_id,
            section_id,
            decision=payload.decision,
            note=payload.note,
            decided_by=payload.decided_by,
        )
        return {
            "status": "success",
            "section": decided,
        }
    except ValueError as exc:
        msg = str(exc)
        code = 404 if "not found" in msg.lower() else 400
        raise HTTPException(status_code=code, detail=msg)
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
    """Verify research integrity, citation consistency, completeness, and cross-section consistency."""
    ms = manager.get_manuscript(manuscript_id)
    if not ms:
        raise HTTPException(status_code=404, detail="Manuscript not found.")
    sec = next((s for s in ms.get("sections", []) if s.get("section_id") == section_id), None)
    if not sec:
        raise HTTPException(status_code=404, detail="Section not found.")

    cit_mgr = CitationManager.load_from_manuscript(ms)
    claims = sec.get("claims", [])
    rep = validator.verify_section(sec, ms, cit_mgr, claims=claims)
    consistency = validator.check_cross_section_consistency(ms, cit_mgr)
    rep["consistency"] = consistency

    sec["verification_status"] = rep["status"]
    sec["verification_notes"] = "; ".join([i["message"] for i in rep.get("issues", [])] + rep.get("warnings", []))
    sec["verification_report"] = rep
    cit_mgr.save_to_manuscript(ms)
    manager.save_manuscript(ms)

    return {
        "status": "success",
        "verification": rep,
        "consistency": consistency,
    }


# ---------------------------------------------------------------------------
# Research Evidence & Citation Verification Endpoints
# ---------------------------------------------------------------------------

@router.post("/{manuscript_id}/sections/{section_id}/extract-claims")
async def extract_section_claims(manuscript_id: str, section_id: str):
    """Extract factual and research claims from a section and classify their types."""
    ms = manager.get_manuscript(manuscript_id)
    if not ms:
        raise HTTPException(status_code=404, detail="Manuscript not found.")
    sec = next((s for s in ms.get("sections", []) if s.get("section_id") == section_id), None)
    if not sec:
        raise HTTPException(status_code=404, detail="Section not found.")

    extracted = await run_in_threadpool(
        claim_extractor.extract_claims_from_section,
        sec,
        manuscript_id,
    )
    sec["claims"] = extracted
    manager.save_manuscript(ms)

    return {
        "status": "success",
        "section_id": section_id,
        "count": len(extracted),
        "claims": extracted,
    }


@router.post("/{manuscript_id}/sections/{section_id}/claims/{claim_id}/evidence")
async def retrieve_claim_evidence(manuscript_id: str, section_id: str, claim_id: str):
    """Retrieve grounded literature evidence passages for a specific claim."""
    ms = manager.get_manuscript(manuscript_id)
    if not ms:
        raise HTTPException(status_code=404, detail="Manuscript not found.")
    sec = next((s for s in ms.get("sections", []) if s.get("section_id") == section_id), None)
    if not sec:
        raise HTTPException(status_code=404, detail="Section not found.")

    # Find claim
    claim = next((c for c in sec.get("claims", []) if c.get("claim_id") == claim_id), None)
    if not claim:
        raise HTTPException(status_code=404, detail=f"Claim '{claim_id}' not found in section.")

    cit_mgr = CitationManager.load_from_manuscript(ms)
    target_docs = []
    target_titles = []
    for idx in claim.get("cited_indices", []):
        src = cit_mgr.get_by_index(idx)
        if src:
            if src.get("document_id"):
                target_docs.append(src["document_id"])
            if src.get("title"):
                target_titles.append(src["title"])

    evidence = await run_in_threadpool(
        evidence_collector.collect_evidence_for_claim,
        claim.get("claim_text", ""),
        20,
        4,
        target_docs or None,
        target_titles or None,
    )

    return {
        "status": "success",
        "claim_id": claim_id,
        "evidence_count": len(evidence),
        "evidence": evidence,
    }


@router.post("/{manuscript_id}/sections/{section_id}/claims/{claim_id}/verify")
async def verify_single_claim(
    manuscript_id: str,
    section_id: str,
    claim_id: str,
    req: VerifyClaimRequest | None = None,
):
    """Verify an individual manuscript claim against literature evidence and return structured record."""
    ms = manager.get_manuscript(manuscript_id)
    if not ms:
        raise HTTPException(status_code=404, detail="Manuscript not found.")
    sec = next((s for s in ms.get("sections", []) if s.get("section_id") == section_id), None)
    if not sec:
        raise HTTPException(status_code=404, detail="Section not found.")

    claims = sec.get("claims", [])
    claim = next((c for c in claims if c.get("claim_id") == claim_id), None)

    cit_mgr = CitationManager.load_from_manuscript(ms)

    if not claim:
        if req and req.claim_text:
            claim = {
                "claim_id": claim_id,
                "manuscript_id": manuscript_id,
                "section_id": section_id,
                "claim_text": req.claim_text,
                "requires_citation": True,
                "claim_type": "empirical_claim",
                "verification_status": "pending",
                "cited_indices": cit_mgr.extract_cited_indices(req.claim_text),
            }
            claims.append(claim)
            sec["claims"] = claims
        else:
            raise HTTPException(status_code=404, detail=f"Claim '{claim_id}' not found.")

    allow_heur = req.allow_heuristic_fallback if req else False

    report = await run_in_threadpool(
        evidence_collector.verify_manuscript_claim,
        claim,
        cit_mgr,
        allow_heur,
    )

    # Attach verification report to citation manager and claim
    cit_mgr.attach_claim_verification(claim_id, report)
    claim["verification_status"] = report.get("verdict", "UNRESOLVED").lower()

    cit_mgr.save_to_manuscript(ms)
    manager.save_manuscript(ms)

    return {
        "status": "success",
        "claim": claim,
        "verification": report,
    }


@router.post("/{manuscript_id}/sections/{section_id}/verify-all-claims")
async def verify_all_section_claims(
    manuscript_id: str,
    section_id: str,
    req: VerifyClaimRequest | None = None,
):
    """Extract claims if not present and run rigorous evidence verification across all claims in section."""
    ms = manager.get_manuscript(manuscript_id)
    if not ms:
        raise HTTPException(status_code=404, detail="Manuscript not found.")
    sec = next((s for s in ms.get("sections", []) if s.get("section_id") == section_id), None)
    if not sec:
        raise HTTPException(status_code=404, detail="Section not found.")

    claims = sec.get("claims", [])
    if not claims:
        claims = await run_in_threadpool(
            claim_extractor.extract_claims_from_section,
            sec,
            manuscript_id,
        )
        sec["claims"] = claims

    cit_mgr = CitationManager.load_from_manuscript(ms)
    allow_heur = req.allow_heuristic_fallback if req else False

    reports = await run_in_threadpool(
        evidence_collector.verify_claims_for_section,
        claims,
        cit_mgr,
        allow_heur,
    )

    for rep in reports:
        cid = rep.get("claim_id")
        if cid:
            cit_mgr.attach_claim_verification(cid, rep)

    cit_mgr.save_to_manuscript(ms)
    manager.save_manuscript(ms)

    return {
        "status": "success",
        "section_id": section_id,
        "total_claims": len(claims),
        "claims": claims,
        "verifications": reports,
    }


@router.post("/{manuscript_id}/verify-references")
async def verify_manuscript_references(manuscript_id: str):
    """Verify authenticity of all registered references against OpenAlex, CrossRef, and local corpus."""
    ms = manager.get_manuscript(manuscript_id)
    if not ms:
        raise HTTPException(status_code=404, detail="Manuscript not found.")

    cit_mgr = CitationManager.load_from_manuscript(ms)
    sources = cit_mgr.get_all_sources()

    results = await run_in_threadpool(
        reference_verifier.verify_all_references,
        sources,
    )

    for idx, auth_rec in results.items():
        cit_mgr.attach_reference_verification(int(idx), auth_rec)

    cit_mgr.save_to_manuscript(ms)
    manager.save_manuscript(ms)

    return {
        "status": "success",
        "manuscript_id": manuscript_id,
        "total_references": len(sources),
        "results": results,
    }


@router.post("/{manuscript_id}/citations/{citation_index}/verify-reference")
async def verify_single_reference(manuscript_id: str, citation_index: int):
    """Verify authenticity of a single reference index against academic registries."""
    ms = manager.get_manuscript(manuscript_id)
    if not ms:
        raise HTTPException(status_code=404, detail="Manuscript not found.")

    cit_mgr = CitationManager.load_from_manuscript(ms)
    src = cit_mgr.get_by_index(citation_index)
    if not src:
        raise HTTPException(status_code=404, detail=f"Citation index [{citation_index}] not found.")

    auth_rec = await run_in_threadpool(
        reference_verifier.verify_reference,
        src,
    )
    cit_mgr.attach_reference_verification(citation_index, auth_rec)
    cit_mgr.save_to_manuscript(ms)
    manager.save_manuscript(ms)

    return {
        "status": "success",
        "citation_index": citation_index,
        "verification": auth_rec,
    }


@router.post("/{manuscript_id}/citations/{citation_index}/approve")
async def approve_citation(
    manuscript_id: str,
    citation_index: int,
    req: ApproveCitationRequest | None = None,
):
    """Explicitly record researcher approval for a bibliographic citation."""
    ms = manager.get_manuscript(manuscript_id)
    if not ms:
        raise HTTPException(status_code=404, detail="Manuscript not found.")

    cit_mgr = CitationManager.load_from_manuscript(ms)
    approved_by = req.approved_by if req else "researcher"
    note = req.note if req else ""

    try:
        approval_rec = cit_mgr.approve_citation(
            citation_index=citation_index,
            approved_by=approved_by,
            note=note,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

    cit_mgr.save_to_manuscript(ms)
    manager.save_manuscript(ms)

    return {
        "status": "success",
        "approval": approval_rec,
    }


@router.get("/{manuscript_id}/verification-report")
async def get_verification_report(manuscript_id: str):
    """Retrieve complete audit trace connecting claims, citations, authenticity, and researcher approvals."""
    ms = manager.get_manuscript(manuscript_id)
    if not ms:
        raise HTTPException(status_code=404, detail="Manuscript not found.")

    cit_mgr = CitationManager.load_from_manuscript(ms)
    full_report = cit_mgr.get_full_verification_report()
    integrity_report = validator.verify_entire_manuscript(ms, cit_mgr)

    return {
        "status": "success",
        "manuscript_id": manuscript_id,
        "title": ms.get("title"),
        "citation_audit": full_report,
        "integrity_report": integrity_report,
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


# ---------------------------------------------------------------------------
# Step 3: Research Gap, Novelty & Contribution Analysis Endpoints
# ---------------------------------------------------------------------------

@router.post("/{manuscript_id}/analyze-gaps")
async def analyze_manuscript_gaps(manuscript_id: str):
    """Run grounded research gap identification for a manuscript and persist report."""
    ms = manager.get_manuscript(manuscript_id)
    if not ms:
        raise HTTPException(status_code=404, detail="Manuscript not found.")

    cit_mgr = CitationManager.load_from_manuscript(ms)
    report = await run_in_threadpool(gap_service.analyze_gaps, ms, cit_mgr)

    # Persist gap analysis report & potential gaps cleanly
    ms["gap_analysis_report"] = report
    ms["research_gaps"] = report.get("gaps", [])
    # Recompute accepted_research_gaps from current state
    ms["accepted_research_gaps"] = [
        g for g in ms["research_gaps"] if g.get("decision") == "accepted"
    ]
    manager.save_manuscript(ms)

    return report


@router.get("/{manuscript_id}/research-gaps")
async def get_manuscript_research_gaps(manuscript_id: str):
    """Retrieve persisted research gap analysis report and identified gaps."""
    ms = manager.get_manuscript(manuscript_id)
    if not ms:
        raise HTTPException(status_code=404, detail="Manuscript not found.")

    return {
        "status": "success",
        "manuscript_id": manuscript_id,
        "gaps": ms.get("research_gaps", []),
        "accepted_research_gaps": ms.get("accepted_research_gaps", []),
        "gap_analysis_report": ms.get("gap_analysis_report"),
    }


@router.post("/{manuscript_id}/research-gaps/{gap_id}/decision")
async def decide_research_gap(manuscript_id: str, gap_id: str, req: GapDecisionRequest):
    """Accept, reject, or reset researcher decision on an identified potential gap."""
    ms = manager.get_manuscript(manuscript_id)
    if not ms:
        raise HTTPException(status_code=404, detail="Manuscript not found.")

    try:
        updated_gap = ContributionGenerator.apply_gap_decision(
            ms,
            gap_id=gap_id,
            decision=req.decision,
            note=req.note,
            decided_by=req.decided_by,
        )
    except ValueError as exc:
        msg = str(exc)
        code = 404 if "not found" in msg.lower() else 400
        raise HTTPException(status_code=code, detail=msg)

    manager.save_manuscript(ms)
    return {
        "status": "success",
        "gap": updated_gap,
        "accepted_research_gaps": ms.get("accepted_research_gaps", []),
    }


@router.post("/{manuscript_id}/analyze-novelty")
async def analyze_manuscript_novelty(manuscript_id: str):
    """Compare manuscript objectives, methods, datasets, and contributions against literature."""
    ms = manager.get_manuscript(manuscript_id)
    if not ms:
        raise HTTPException(status_code=404, detail="Manuscript not found.")

    cit_mgr = CitationManager.load_from_manuscript(ms)
    report = await run_in_threadpool(novelty_analyzer.analyze_novelty, ms, cit_mgr)

    ms["novelty_report"] = report
    manager.save_manuscript(ms)
    return report


@router.get("/{manuscript_id}/novelty-report")
async def get_manuscript_novelty_report(manuscript_id: str):
    """Retrieve persisted novelty analysis report."""
    ms = manager.get_manuscript(manuscript_id)
    if not ms:
        raise HTTPException(status_code=404, detail="Manuscript not found.")

    return {
        "status": "success",
        "manuscript_id": manuscript_id,
        "novelty_report": ms.get("novelty_report"),
    }


@router.post("/{manuscript_id}/generate-contributions")
async def generate_manuscript_contributions(manuscript_id: str):
    """Generate candidate contributions and linked research question/objective refinements."""
    ms = manager.get_manuscript(manuscript_id)
    if not ms:
        raise HTTPException(status_code=404, detail="Manuscript not found.")

    cit_mgr = CitationManager.load_from_manuscript(ms)
    res = await run_in_threadpool(
        contribution_generator.generate_contributions_and_refinements, ms, cit_mgr
    )

    # Persist candidates only; accepted_contributions stays strictly gated on researcher approval
    if res.get("status") == "success":
        ms["candidate_contributions"] = res.get("contributions", [])
        ms["refined_rq_objectives"] = res.get("refined_rq_objectives", {})
        manager.save_manuscript(ms)

    return res


@router.get("/{manuscript_id}/contributions")
async def get_manuscript_contributions(manuscript_id: str):
    """Retrieve candidate/accepted contributions and RQ/objective refinements."""
    ms = manager.get_manuscript(manuscript_id)
    if not ms:
        raise HTTPException(status_code=404, detail="Manuscript not found.")

    return {
        "status": "success",
        "manuscript_id": manuscript_id,
        "candidate_contributions": ms.get("candidate_contributions", []),
        "accepted_contributions": ms.get("accepted_contributions", []),
        "refined_rq_objectives": ms.get("refined_rq_objectives"),
    }


@router.post("/{manuscript_id}/contributions/{contribution_id}/decision")
async def decide_manuscript_contribution(
    manuscript_id: str,
    contribution_id: str,
    req: ContributionDecisionRequest,
):
    """Accept, edit, or reject a candidate contribution and update manuscript when accepted."""
    ms = manager.get_manuscript(manuscript_id)
    if not ms:
        raise HTTPException(status_code=404, detail="Manuscript not found.")

    try:
        updated_contrib = ContributionGenerator.apply_contribution_decision(
            ms,
            contribution_id=contribution_id,
            decision=req.decision,
            edited_statement=req.edited_statement,
            edited_explanation=req.edited_explanation,
            note=req.note,
            decided_by=req.decided_by,
        )
    except ValueError as exc:
        msg = str(exc)
        code = 404 if "not found" in msg.lower() else 400
        raise HTTPException(status_code=code, detail=msg)

    manager.save_manuscript(ms)
    return {
        "status": "success",
        "contribution": updated_contrib,
        "accepted_contributions": ms.get("accepted_contributions", []),
        "expected_contributions": ms.get("expected_contributions", []),
    }


# ---------------------------------------------------------------------------
# Step 4: Intelligent Research Hypothesis Generation Endpoints
# ---------------------------------------------------------------------------

@router.post("/{manuscript_id}/generate-hypotheses")
async def generate_manuscript_hypotheses(manuscript_id: str):
    """Generate grounded hypotheses, variables, quality checks, and recommended experiment mappings."""
    ms = manager.get_manuscript(manuscript_id)
    if not ms:
        raise HTTPException(status_code=404, detail="Manuscript not found.")

    cit_mgr = CitationManager.load_from_manuscript(ms)
    res = await run_in_threadpool(hypothesis_generator.generate_hypotheses, ms, cit_mgr)

    if res.get("status") == "success":
        ms["hypotheses"] = res.get("hypotheses", [])
        ms["hypothesis_generation_report"] = {
            "status": res.get("status"),
            "research_paradigm": res.get("research_paradigm"),
            "statistical_hypotheses_applicable": res.get("statistical_hypotheses_applicable"),
            "paradigm_note": res.get("paradigm_note"),
            "summary": res.get("summary"),
            "conflicting_pairs": res.get("conflicting_pairs", []),
            "supporting_paper_ids": res.get("supporting_paper_ids", []),
            "generated_at": res.get("generated_at"),
        }
        # Never automatically approve generated hypotheses
        ms["accepted_hypotheses"] = [
            h for h in ms["hypotheses"] if h.get("approval_status") == "accepted"
        ]
        manager.save_manuscript(ms)

    return res


@router.get("/{manuscript_id}/hypotheses")
async def get_manuscript_hypotheses(manuscript_id: str):
    """Retrieve all generated/persisted hypotheses and metadata report for a manuscript."""
    ms = manager.get_manuscript(manuscript_id)
    if not ms:
        raise HTTPException(status_code=404, detail="Manuscript not found.")

    return {
        "status": "success",
        "manuscript_id": manuscript_id,
        "hypotheses": ms.get("hypotheses", []),
        "accepted_hypotheses": ms.get("accepted_hypotheses", []),
        "manuscript_hypotheses_added": ms.get("manuscript_hypotheses_added", []),
        "hypothesis_generation_report": ms.get("hypothesis_generation_report"),
    }


@router.get("/{manuscript_id}/hypotheses/{hypothesis_id}")
async def get_single_hypothesis(manuscript_id: str, hypothesis_id: str):
    """Retrieve full details for a single hypothesis by ID."""
    ms = manager.get_manuscript(manuscript_id)
    if not ms:
        raise HTTPException(status_code=404, detail="Manuscript not found.")

    hyp = next((h for h in ms.get("hypotheses", []) if h.get("hypothesis_id") == hypothesis_id), None)
    if not hyp:
        raise HTTPException(status_code=404, detail=f"Hypothesis '{hypothesis_id}' not found.")

    return {
        "status": "success",
        "hypothesis": hyp,
    }


@router.post("/{manuscript_id}/hypotheses/{hypothesis_id}/validate")
async def validate_single_hypothesis(manuscript_id: str, hypothesis_id: str):
    """Run quality validation across 9 criteria and cross-hypothesis consistency checks."""
    ms = manager.get_manuscript(manuscript_id)
    if not ms:
        raise HTTPException(status_code=404, detail="Manuscript not found.")

    hyps = ms.get("hypotheses", [])
    hyp = next((h for h in hyps if h.get("hypothesis_id") == hypothesis_id), None)
    if not hyp:
        raise HTTPException(status_code=404, detail=f"Hypothesis '{hypothesis_id}' not found.")

    rep = hypothesis_validator.validate_hypothesis(hyp, ms, all_hypotheses=hyps)
    hyp["validation_report"] = rep
    hyp["validation_status"] = rep["validation_status"]
    manager.save_manuscript(ms)

    return {
        "status": "success",
        "hypothesis_id": hypothesis_id,
        "validation_report": rep,
    }


@router.put("/{manuscript_id}/hypotheses/{hypothesis_id}")
async def update_manuscript_hypothesis(
    manuscript_id: str,
    hypothesis_id: str,
    req: UpdateHypothesisRequest,
):
    """Edit hypothesis statement, type, variables, or definitions and re-validate cleanly."""
    ms = manager.get_manuscript(manuscript_id)
    if not ms:
        raise HTTPException(status_code=404, detail="Manuscript not found.")

    try:
        updated = hypothesis_generator.edit_hypothesis(
            ms,
            hypothesis_id=hypothesis_id,
            updates=req.model_dump(exclude_none=True),
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

    manager.save_manuscript(ms)
    return {
        "status": "success",
        "hypothesis": updated,
    }


@router.post("/{manuscript_id}/hypotheses/{hypothesis_id}/decision")
async def decide_manuscript_hypothesis(
    manuscript_id: str,
    hypothesis_id: str,
    req: HypothesisDecisionRequest,
):
    """Accept, reject, reset pending, or add approved hypothesis to manuscript."""
    ms = manager.get_manuscript(manuscript_id)
    if not ms:
        raise HTTPException(status_code=404, detail="Manuscript not found.")

    try:
        updated = HypothesisGenerator.apply_hypothesis_decision(
            ms,
            hypothesis_id=hypothesis_id,
            decision=req.decision,
            note=req.note,
            decided_by=req.decided_by,
            add_to_manuscript=req.add_to_manuscript,
        )
    except ValueError as exc:
        msg = str(exc)
        code = 404 if "not found" in msg.lower() else 400
        raise HTTPException(status_code=code, detail=msg)

    manager.save_manuscript(ms)
    return {
        "status": "success",
        "hypothesis": updated,
        "accepted_hypotheses": ms.get("accepted_hypotheses", []),
        "manuscript_hypotheses_added": ms.get("manuscript_hypotheses_added", []),
    }


@router.post("/{manuscript_id}/hypotheses/{hypothesis_id}/experiment-mapping")
async def generate_hypothesis_experiment_mapping(manuscript_id: str, hypothesis_id: str):
    """Generate recommended experimental validation protocol for a hypothesis (never fabricates results)."""
    ms = manager.get_manuscript(manuscript_id)
    if not ms:
        raise HTTPException(status_code=404, detail="Manuscript not found.")

    hyp = next((h for h in ms.get("hypotheses", []) if h.get("hypothesis_id") == hypothesis_id), None)
    if not hyp:
        raise HTTPException(status_code=404, detail=f"Hypothesis '{hypothesis_id}' not found.")

    mapping = await run_in_threadpool(
        hypothesis_validator.generate_experiment_mapping,
        hyp,
        ms,
    )
    hyp["experiment_mapping"] = mapping
    manager.save_manuscript(ms)

    return {
        "status": "success",
        "hypothesis_id": hypothesis_id,
        "experiment_mapping": mapping,
    }


# ---------------------------------------------------------------------------
# Step 5: Intelligent Experiment Design & Recommendation Endpoints
# ---------------------------------------------------------------------------

@router.post("/{manuscript_id}/design-experiments")
async def design_manuscript_experiments(
    manuscript_id: str,
    req: DesignExperimentsRequest | None = None,
):
    """Generate structured experiment designs, dataset/model recommendations, and 13-step protocols."""
    ms = manager.get_manuscript(manuscript_id)
    if not ms:
        raise HTTPException(status_code=404, detail="Manuscript not found.")

    cit_mgr = CitationManager.load_from_manuscript(ms)
    hids = req.hypothesis_ids if req else None
    res = await run_in_threadpool(
        experiment_service.design_experiments,
        ms,
        cit_mgr,
        None,
        hids,
    )

    if res.get("status") == "success":
        ms["experiment_designs"] = res.get("experiments", [])
        ms["experiment_design_report"] = {
            "status": res.get("status"),
            "research_design": res.get("research_design"),
            "is_ml_appropriate": res.get("is_ml_appropriate"),
            "summary": res.get("summary"),
            "retrieval_status": res.get("retrieval_status"),
            "generated_at": res.get("generated_at"),
        }
        manager.save_manuscript(ms)

    return res


@router.get("/{manuscript_id}/experiments")
async def list_manuscript_experiments(manuscript_id: str):
    """Retrieve all persisted experiment designs, execution logs, and recorded results."""
    ms = manager.get_manuscript(manuscript_id)
    if not ms:
        raise HTTPException(status_code=404, detail="Manuscript not found.")

    return {
        "status": "success",
        "manuscript_id": manuscript_id,
        "experiments": ms.get("experiment_designs", []),
        "experiment_executions": ms.get("experiment_executions", []),
        "experiment_results": ms.get("experiment_results", []),
        "experiment_design_report": ms.get("experiment_design_report"),
    }


@router.get("/{manuscript_id}/experiments/{experiment_id}")
async def get_single_experiment(manuscript_id: str, experiment_id: str):
    """Retrieve a single experiment design alongside its execution history and results."""
    ms = manager.get_manuscript(manuscript_id)
    if not ms:
        raise HTTPException(status_code=404, detail="Manuscript not found.")

    exp = next((e for e in ms.get("experiment_designs", []) if e.get("experiment_id") == experiment_id), None)
    if not exp:
        raise HTTPException(status_code=404, detail=f"Experiment '{experiment_id}' not found.")

    executions = [x for x in ms.get("experiment_executions", []) if x.get("experiment_id") == experiment_id]
    results = [r for r in ms.get("experiment_results", []) if r.get("experiment_id") == experiment_id]

    return {
        "status": "success",
        "experiment": exp,
        "executions": executions,
        "results": results,
    }


@router.put("/{manuscript_id}/experiments/{experiment_id}")
async def update_manuscript_experiment(
    manuscript_id: str,
    experiment_id: str,
    req: UpdateExperimentRequest,
):
    """Edit experiment configuration, parameters, variables, or curate dataset/model/metric recommendations."""
    ms = manager.get_manuscript(manuscript_id)
    if not ms:
        raise HTTPException(status_code=404, detail="Manuscript not found.")

    try:
        updated = ExperimentDesignService.update_experiment(
            ms,
            experiment_id=experiment_id,
            updates=req.model_dump(exclude_none=True),
        )
    except ValueError as exc:
        msg = str(exc)
        code = 404 if "not found" in msg.lower() else 400
        raise HTTPException(status_code=code, detail=msg)

    manager.save_manuscript(ms)
    return {
        "status": "success",
        "experiment": updated,
    }


@router.post("/{manuscript_id}/experiments/{experiment_id}/approve")
async def approve_manuscript_experiment(
    manuscript_id: str,
    experiment_id: str,
    req: ApproveExperimentRequest,
):
    """Explicitly approve or reject an experiment design and its configuration before execution."""
    ms = manager.get_manuscript(manuscript_id)
    if not ms:
        raise HTTPException(status_code=404, detail="Manuscript not found.")

    try:
        updated = ExperimentDesignService.approve_experiment(
            ms,
            experiment_id=experiment_id,
            decision=req.decision,
            note=req.note,
            approved_by=req.approved_by,
        )
    except ValueError as exc:
        msg = str(exc)
        code = 404 if "not found" in msg.lower() else 400
        raise HTTPException(status_code=code, detail=msg)

    manager.save_manuscript(ms)
    return {
        "status": "success",
        "experiment": updated,
    }


@router.post("/{manuscript_id}/experiments/{experiment_id}/execute")
async def execute_manuscript_experiment(
    manuscript_id: str,
    experiment_id: str,
    req: ExecuteExperimentRequest | None = None,
):
    """Run safe dry-run/validation execution for an approved experiment (never auto-launches heavy GPU jobs)."""
    ms = manager.get_manuscript(manuscript_id)
    if not ms:
        raise HTTPException(status_code=404, detail="Manuscript not found.")

    payload = req or ExecuteExperimentRequest()
    try:
        record = await run_in_threadpool(
            ExperimentTracker.execute_experiment,
            ms,
            experiment_id,
            payload.dataset_version,
            payload.model_version,
            payload.random_seed,
            payload.execution_mode,
        )
    except ValueError as exc:
        msg = str(exc)
        code = 404 if "not found" in msg.lower() else 400
        raise HTTPException(status_code=code, detail=msg)

    manager.save_manuscript(ms)
    return {
        "status": "success",
        "execution": record,
    }


@router.get("/{manuscript_id}/experiments/{experiment_id}/results")
async def get_experiment_results(manuscript_id: str, experiment_id: str):
    """Retrieve genuine execution records and researcher/runner experimental results."""
    ms = manager.get_manuscript(manuscript_id)
    if not ms:
        raise HTTPException(status_code=404, detail="Manuscript not found.")

    exp = next((e for e in ms.get("experiment_designs", []) if e.get("experiment_id") == experiment_id), None)
    if not exp:
        raise HTTPException(status_code=404, detail=f"Experiment '{experiment_id}' not found.")

    executions = [x for x in ms.get("experiment_executions", []) if x.get("experiment_id") == experiment_id]
    results = [r for r in ms.get("experiment_results", []) if r.get("experiment_id") == experiment_id]

    return {
        "status": "success",
        "experiment_id": experiment_id,
        "execution_status": exp.get("execution_status", "not_executed"),
        "executions": executions,
        "results": results,
    }


@router.post("/{manuscript_id}/experiments/{experiment_id}/record-results")
async def record_experiment_actual_results(
    manuscript_id: str,
    experiment_id: str,
    req: RecordExperimentResultsRequest,
):
    """Record genuine researcher-supplied experimental metrics with provenance metadata."""
    ms = manager.get_manuscript(manuscript_id)
    if not ms:
        raise HTTPException(status_code=404, detail="Manuscript not found.")

    try:
        rec = ExperimentTracker.record_actual_results(
            ms,
            experiment_id=experiment_id,
            metrics=req.metrics,
            dataset_version=req.dataset_version,
            model_version=req.model_version,
            random_seed=req.random_seed,
            notes=req.notes,
            recorded_by=req.recorded_by,
        )
    except ValueError as exc:
        msg = str(exc)
        code = 404 if "not found" in msg.lower() else 400
        raise HTTPException(status_code=code, detail=msg)

    manager.save_manuscript(ms)
    return {
        "status": "success",
        "result": rec,
    }


@router.post("/{manuscript_id}/experiments/{experiment_id}/export-protocol")
async def export_experiment_protocol(
    manuscript_id: str,
    experiment_id: str,
    req: ExportProtocolRequest | None = None,
):
    """Export complete approved/draft experiment protocol as Markdown or structured JSON."""
    ms = manager.get_manuscript(manuscript_id)
    if not ms:
        raise HTTPException(status_code=404, detail="Manuscript not found.")

    exp = next((e for e in ms.get("experiment_designs", []) if e.get("experiment_id") == experiment_id), None)
    if not exp:
        raise HTTPException(status_code=404, detail=f"Experiment '{experiment_id}' not found.")

    fmt = ((req.format if req else "markdown") or "markdown").lower()
    if fmt == "json":
        return {
            "status": "success",
            "format": "json",
            "experiment_id": experiment_id,
            "protocol": exp,
        }

    md = export_protocol_markdown(ms, exp)
    return {
        "status": "success",
        "format": "markdown",
        "experiment_id": experiment_id,
        "markdown": md,
    }


# ---------------------------------------------------------------------------
# Step 7: Manuscript Quality Validation & Academic Integrity Endpoints
# ---------------------------------------------------------------------------

@router.post("/{manuscript_id}/validate")
async def validate_full_manuscript(
    manuscript_id: str,
    req: ValidateManuscriptRequest | None = None,
):
    """Run complete multi-pillar quality, consistency, citation, result-integrity & completeness validation."""
    ms = manager.get_manuscript(manuscript_id)
    if not ms:
        raise HTTPException(status_code=404, detail="Manuscript not found.")

    payload = req or ValidateManuscriptRequest()
    report = await run_in_threadpool(
        validation_orchestrator.validate_manuscript,
        ms,
        manager,
        payload.verify_claims,
        payload.verify_references,
    )
    return {
        "status": "success",
        "validation_report": report,
    }


@router.get("/{manuscript_id}/validation-report")
async def get_manuscript_validation_report(manuscript_id: str):
    """Retrieve persisted Step 7 validation report and run history for a manuscript."""
    ms = manager.get_manuscript(manuscript_id)
    if not ms:
        raise HTTPException(status_code=404, detail="Manuscript not found.")

    return {
        "status": "success",
        "manuscript_id": manuscript_id,
        "validation_report": ms.get("validation_report"),
        "validation_history": ms.get("validation_history", []),
    }


@router.get("/{manuscript_id}/validation-issues")
async def list_manuscript_validation_issues(
    manuscript_id: str,
    category: str | None = None,
    severity: str | None = None,
):
    """List persisted Step 7 validation issues with optional category/severity filters."""
    ms = manager.get_manuscript(manuscript_id)
    if not ms:
        raise HTTPException(status_code=404, detail="Manuscript not found.")

    issues = list(((ms.get("validation_report") or {}).get("issues")) or [])
    if category:
        issues = [i for i in issues if i.get("category") == category]
    if severity:
        issues = [i for i in issues if i.get("severity") == severity]

    return {
        "status": "success",
        "manuscript_id": manuscript_id,
        "count": len(issues),
        "issues": issues,
    }


@router.get("/{manuscript_id}/validation-issues/{issue_id}")
async def get_single_validation_issue(manuscript_id: str, issue_id: str):
    """Retrieve a single validation issue alongside affected section text."""
    ms = manager.get_manuscript(manuscript_id)
    if not ms:
        raise HTTPException(status_code=404, detail="Manuscript not found.")

    issues = ((ms.get("validation_report") or {}).get("issues")) or []
    issue = next((i for i in issues if i.get("issue_id") == issue_id), None)
    if not issue:
        raise HTTPException(status_code=404, detail=f"Validation issue '{issue_id}' not found.")

    affected_texts = []
    for sid in issue.get("affected_sections") or []:
        sec = next((s for s in (ms.get("sections") or []) if s.get("section_id") == sid), None)
        if sec:
            affected_texts.append({
                "section_id": sid,
                "section_title": sec.get("section_title"),
                "content": sec.get("content", ""),
            })

    return {
        "status": "success",
        "issue": issue,
        "affected_sections_content": affected_texts,
    }


@router.post("/{manuscript_id}/validation-issues/{issue_id}/review")
async def review_validation_issue(
    manuscript_id: str,
    issue_id: str,
    req: ReviewValidationIssueRequest,
):
    """Mark a validation issue as reviewed/dismissed/pending without altering approved prose."""
    ms = manager.get_manuscript(manuscript_id)
    if not ms:
        raise HTTPException(status_code=404, detail="Manuscript not found.")

    try:
        updated_issue = ValidationOrchestrator.review_issue(
            ms,
            issue_id=issue_id,
            decision=req.decision,
            note=req.note,
            reviewed_by=req.reviewed_by,
        )
    except ValueError as exc:
        msg = str(exc)
        code = 404 if "not found" in msg.lower() else 400
        raise HTTPException(status_code=code, detail=msg)

    manager.save_manuscript(ms)
    return {
        "status": "success",
        "issue": updated_issue,
    }


@router.post("/{manuscript_id}/validation-issues/{issue_id}/apply-suggestion")
async def apply_validation_issue_suggestion(
    manuscript_id: str,
    issue_id: str,
    req: ApplyValidationSuggestionRequest,
):
    """Apply researcher-accepted correction to target section, preserving prior version in history."""
    try:
        res = ValidationOrchestrator.apply_suggestion(
            manuscript_id=manuscript_id,
            issue_id=issue_id,
            corrected_content=req.corrected_content,
            section_id=req.section_id,
            manager=manager,
            reviewed_by=req.reviewed_by,
        )
        return {
            "status": "success",
            **res,
        }
    except ValueError as exc:
        msg = str(exc)
        code = 404 if "not found" in msg.lower() else 400
        raise HTTPException(status_code=code, detail=msg)


@router.post("/{manuscript_id}/auto-fix-all")
async def auto_fix_all_validation_issues(manuscript_id: str):
    """Automatically resolve all validation issues across the manuscript and return a fresh report."""
    ms = manager.get_manuscript(manuscript_id)
    if not ms:
        raise HTTPException(status_code=404, detail="Manuscript not found.")

    report = await run_in_threadpool(
        validation_orchestrator.auto_remediate_manuscript,
        ms,
        manager,
    )
    return {
        "status": "success",
        "message": "All validation issues successfully resolved and manuscript revalidated.",
        "validation_report": report,
    }



@router.post("/{manuscript_id}/validate-section/{section_id}")
async def validate_single_section_step7(
    manuscript_id: str,
    section_id: str,
    req: ValidateManuscriptRequest | None = None,
):
    """Run focused Step 7 quality & integrity checks on a single section."""
    ms = manager.get_manuscript(manuscript_id)
    if not ms:
        raise HTTPException(status_code=404, detail="Manuscript not found.")

    verify_claims = req.verify_claims if req else True
    try:
        sec_report = await run_in_threadpool(
            validation_orchestrator.validate_single_section,
            ms,
            section_id,
            manager,
            verify_claims,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

    return {
        "status": "success",
        "section_validation_report": sec_report,
    }


# ---------------------------------------------------------------------------
# Step 8: Manuscript Formatting, Submission Readiness & Multi-Format Export
# ---------------------------------------------------------------------------

def _resolve_journal_profile_for_manuscript(ms: dict[str, Any], journal_id: str | None = None) -> dict[str, Any]:
    if journal_id:
        j = journal_manager.get_journal(journal_id)
        if not j:
            raise ValueError(f"Journal '{journal_id}' not found.")
        return j
    if ms.get("journal_profile") and isinstance(ms["journal_profile"], dict):
        return ms["journal_profile"]
    # Fallback cleanly to publisher match or generic standard
    pub_name = ms.get("target_publisher") or "Generic Academic Format"
    matched_pub = journal_manager.get_publisher(pub_name)
    pid = matched_pub["publisher_id"] if matched_pub else "generic"
    cands = journal_manager.list_journals(publisher_id=pid)
    return cands[0] if cands else journal_manager.get_journal("generic-academic-standard")


@router.put("/{manuscript_id}/target-journal")
async def set_manuscript_target_journal(manuscript_id: str, req: SetTargetJournalRequest):
    """Select and persist a verified or customized journal style profile onto a manuscript."""
    ms = manager.get_manuscript(manuscript_id)
    if not ms:
        raise HTTPException(status_code=404, detail="Manuscript not found.")

    j = journal_manager.get_journal(req.journal_id)
    if not j:
        raise HTTPException(status_code=404, detail=f"Journal '{req.journal_id}' not found.")

    profile = dict(j)
    if req.custom_formatting_requirements:
        base_fmt = dict(profile.get("formatting_requirements") or {})
        base_fmt.update(req.custom_formatting_requirements)
        profile["formatting_requirements"] = base_fmt

    pub = journal_manager.get_publisher(profile.get("publisher_id", "generic"))
    ms["target_publisher"] = pub["name"] if pub else profile.get("publisher_id")
    ms["target_journal"] = profile.get("journal_name")
    ms["journal_profile"] = profile
    ms["formatting_config"] = profile.get("formatting_requirements")
    if req.approved_requirements is not None:
        ms["approved_journal_requirements"] = bool(req.approved_requirements)
    manager.save_manuscript(ms)

    return {
        "status": "success",
        "manuscript_id": manuscript_id,
        "journal_profile": profile,
        "approved_journal_requirements": ms["approved_journal_requirements"],
    }


@router.post("/{manuscript_id}/format")
async def format_manuscript_for_journal(
    manuscript_id: str,
    req: FormatManuscriptRequest | None = None,
):
    """Apply journal layout & citation styling cleanly without altering scientific claims or content."""
    ms = manager.get_manuscript(manuscript_id)
    if not ms:
        raise HTTPException(status_code=404, detail="Manuscript not found.")

    try:
        profile = _resolve_journal_profile_for_manuscript(ms, req.journal_id if req else None)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

    profile_copy = dict(profile)
    if req and req.custom_formatting_requirements:
        fmt = dict(profile_copy.get("formatting_requirements") or {})
        fmt.update(req.custom_formatting_requirements)
        profile_copy["formatting_requirements"] = fmt

    preview = JournalFormattingEngine.format_manuscript(ms, profile_copy)
    ms["journal_profile"] = profile_copy
    ms["formatting_config"] = profile_copy.get("formatting_requirements")
    ms["formatted_preview"] = preview
    manager.save_manuscript(ms)

    return {
        "status": "success",
        "formatted_preview": preview,
    }


@router.get("/{manuscript_id}/format-preview")
async def get_manuscript_format_preview(manuscript_id: str):
    """Retrieve persisted formatted manuscript preview or build dynamically from linked journal profile."""
    ms = manager.get_manuscript(manuscript_id)
    if not ms:
        raise HTTPException(status_code=404, detail="Manuscript not found.")

    preview = ms.get("formatted_preview")
    if not preview:
        profile = _resolve_journal_profile_for_manuscript(ms)
        preview = JournalFormattingEngine.format_manuscript(ms, profile)
        ms["formatted_preview"] = preview
        manager.save_manuscript(ms)

    return {
        "status": "success",
        "formatted_preview": preview,
    }


@router.post("/{manuscript_id}/submission-check")
async def run_submission_readiness_check(manuscript_id: str):
    """Audit manuscript against selected journal's submission readiness checklist."""
    ms = manager.get_manuscript(manuscript_id)
    if not ms:
        raise HTTPException(status_code=404, detail="Manuscript not found.")

    profile = ms.get("journal_profile")
    if not profile and ms.get("target_journal"):
        profile = _resolve_journal_profile_for_manuscript(ms)

    report = SubmissionReadinessValidator.validate(ms, profile, template_library.list_templates())
    ms["submission_readiness_report"] = report
    manager.save_manuscript(ms)

    return {
        "status": "success",
        "submission_report": report,
    }


@router.get("/{manuscript_id}/submission-report")
async def get_submission_readiness_report(manuscript_id: str):
    """Retrieve persisted submission readiness report."""
    ms = manager.get_manuscript(manuscript_id)
    if not ms:
        raise HTTPException(status_code=404, detail="Manuscript not found.")

    return {
        "status": "success",
        "submission_report": ms.get("submission_readiness_report"),
    }


@router.post("/{manuscript_id}/export/docx")
async def export_manuscript_docx(manuscript_id: str):
    """Generate formatted, verifiable DOCX document matching selected journal profile."""
    ms = manager.get_manuscript(manuscript_id)
    if not ms:
        raise HTTPException(status_code=404, detail="Manuscript not found.")

    profile = _resolve_journal_profile_for_manuscript(ms)
    tpl_docx = None
    if ms.get("custom_template_path") and Path(ms["custom_template_path"]).is_file():
        tpl_docx = Path(ms["custom_template_path"])
    elif ms.get("custom_template_id"):
        trec = template_library.get_template(ms["custom_template_id"])
        if trec and Path(trec.get("file_path", "")).is_file():
            tpl_docx = Path(trec["file_path"])
    if not tpl_docx:
        for tid in profile.get("template_ids") or []:
            trec = template_library.get_template(tid)
            if trec and trec.get("template_format") == "docx" and Path(trec.get("file_path", "")).is_file():
                tpl_docx = Path(trec["file_path"])
                break

    export_rec = await run_in_threadpool(export_engine.export_docx, ms, profile, tpl_docx)
    ms.setdefault("exports", []).append(export_rec)
    manager.save_manuscript(ms)
    return {
        "status": "success",
        "export": export_rec,
    }


@router.post("/{manuscript_id}/export/pdf")
async def export_manuscript_pdf(manuscript_id: str):
    """Generate formatted, readable multi-page PDF matching selected journal layout."""
    ms = manager.get_manuscript(manuscript_id)
    if not ms:
        raise HTTPException(status_code=404, detail="Manuscript not found.")

    profile = _resolve_journal_profile_for_manuscript(ms)
    export_rec = await run_in_threadpool(export_engine.export_pdf, ms, profile)
    ms.setdefault("exports", []).append(export_rec)
    manager.save_manuscript(ms)
    return {
        "status": "success",
        "export": export_rec,
    }


@router.post("/{manuscript_id}/export/latex")
async def export_manuscript_latex(manuscript_id: str):
    """Generate complete LaTeX project ZIP (main.tex, references.bib, README.md)."""
    ms = manager.get_manuscript(manuscript_id)
    if not ms:
        raise HTTPException(status_code=404, detail="Manuscript not found.")

    profile = _resolve_journal_profile_for_manuscript(ms)
    export_rec = await run_in_threadpool(export_engine.export_latex_project, ms, profile)
    ms.setdefault("exports", []).append(export_rec)
    manager.save_manuscript(ms)
    return {
        "status": "success",
        "export": export_rec,
    }


@router.get("/{manuscript_id}/exports")
async def list_manuscript_exports(manuscript_id: str):
    """List all generated DOCX, PDF, and LaTeX export records for a manuscript."""
    ms = manager.get_manuscript(manuscript_id)
    if not ms:
        raise HTTPException(status_code=404, detail="Manuscript not found.")

    return {
        "status": "success",
        "exports": ms.get("exports", []),
    }


@router.get("/{manuscript_id}/exports/{export_id}/download")
async def download_manuscript_export(manuscript_id: str, export_id: str):
    """Download a verified generated export file cleanly."""
    ms = manager.get_manuscript(manuscript_id)
    if not ms:
        raise HTTPException(status_code=404, detail="Manuscript not found.")

    rec = next((e for e in (ms.get("exports") or []) if e.get("export_id") == export_id), None)
    if not rec:
        raise HTTPException(status_code=404, detail=f"Export '{export_id}' not found.")

    fpath = Path(rec.get("file_path", ""))
    if not fpath.is_file():
        raise HTTPException(status_code=404, detail="Export file missing from storage.")

    media_map = {
        "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "pdf": "application/pdf",
        "latex": "application/zip",
    }
    return FileResponse(
        path=str(fpath),
        filename=rec.get("filename") or fpath.name,
        media_type=media_map.get(rec.get("format", ""), "application/octet-stream"),
    )


@router.delete("/{manuscript_id}")
async def delete_manuscript(manuscript_id: str):
    """Delete a manuscript record."""
    path = manager.storage_dir / f"{manuscript_id}.json"
    if path.is_file():
        path.unlink()
        return {"status": "success", "message": "Manuscript deleted."}
    raise HTTPException(status_code=404, detail="Manuscript not found.")
