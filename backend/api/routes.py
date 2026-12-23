from __future__ import annotations

import json
import re
import requests
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

from backend.agents.comparison import ComparisonAgent
from backend.agents.gap_analyzer import GapAnalyzer
from backend.agents.research_extractor import extract_paper
from backend.assistant import AssistantService
from backend.external.auto_ingest import AutomaticIngestion
from backend.external.discovery import PaperDiscovery
from backend.models import ResearchQuery, ResearchResponse
from backend.workflow.graph import ResearchPipeline

router = APIRouter(
    prefix="/api",
    tags=["Research"],
)


pipeline = ResearchPipeline()

assistant_service = AssistantService(research_pipeline=pipeline)
comparison_agent = ComparisonAgent()



class AssistantChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=8000)

    # Chronological previous messages only.
    # Do not include the current message here.
    history: list[dict[str, Any]] = Field(
        default_factory=list,
        max_length=40,
    )


@router.post("/assistant/chat")
async def assistant_chat(request: AssistantChatRequest):
    message = request.message.strip()

    if not message:
        raise HTTPException(
            status_code=422,
            detail="Message cannot be empty.",
        )

    try:
        return await run_in_threadpool(
            assistant_service.respond,
            message,
            request.history,
        )

    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=503,
            detail=str(exc),
        ) from exc

    except requests.RequestException as exc:
        raise HTTPException(
            status_code=502,
            detail=(
                "The local Qwen service could not be reached. "
                "Check that it is running at 127.0.0.1:8100."
            ),
        ) from exc

    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        # Log the exception server-side in a production application.
        raise HTTPException(
            status_code=500,
            detail="Assistant request failed. Check backend logs.",
        ) from exc


@router.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "service": "ResearchMind API",
    }


@router.post("/research", response_model=ResearchResponse)
async def research_query(request: ResearchQuery):
    try:
        response = pipeline.answer_query(request.query)

        if isinstance(response, dict):
            evidence = response.get("results", [])
            summary = response.get("summary", "")
        else:
            evidence = response
            summary = ""

        if not evidence:
            message = "The pipeline completed, but no evidence was retrieved for this query."
        elif summary:
            message = summary
        else:
            top_result = evidence[0]
            text = top_result.get("payload", {}).get("text", "")
            preview = text[:220].replace("\n", " ")
            message = (
                f"Retrieved {len(evidence)} evidence chunks. "
                f"Top result preview: {preview}"
            )

        return ResearchResponse(
            status="success",
            query=request.query,
            message=message,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Research pipeline failed: {str(exc)}",
        )


class PaperSearchRequest(BaseModel):
    query: str = Field(min_length=2, max_length=500)
    limit: int = Field(default=30, ge=1, le=100)


_paper_discovery = None


def get_paper_discovery():
    """Initialize discovery once, when the first search is requested."""
    global _paper_discovery

    if _paper_discovery is None:
        _paper_discovery = PaperDiscovery()

    return _paper_discovery


@router.post("/papers/search")
async def search_papers(request: PaperSearchRequest):
    """Search OpenAlex and arXiv for real academic paper records."""
    try:
        discovery = await run_in_threadpool(get_paper_discovery)

        papers = await run_in_threadpool(
             discovery.search,
             request.query.strip(),
             100,
        )
        def paper_rank_key(paper):
            relevance_tier = 2 if paper.get("relevance") == "direct" else 1
            score = float(paper.get("relevance_score") or 0.0)
            try:
                year = int(paper.get("publication_year") or 0)
            except (TypeError, ValueError):
                year = 0

            date = str(paper.get("publication_date") or "")
            return (relevance_tier, score, year, date)

        papers.sort(key=paper_rank_key, reverse=True)
        papers = papers[:request.limit]
        results = []

        for paper in papers:
            results.append({
                "title": paper.get("title"),
                "authors": paper.get("authors", []),
                "abstract": paper.get("abstract"),
                "publication_year": paper.get("publication_year"),
                "publication_date": paper.get("publication_date"),
                "source": paper.get("source"),
                "doi": paper.get("doi"),
                "arxiv_id": paper.get("arxiv_id"),
                "openalex_id": paper.get("openalex_id"),
                "landing_page": paper.get("landing_page"),
                "pdf_url": paper.get("pdf_url"),
                "is_open_access": paper.get("is_open_access"),
                "relevance": paper.get("relevance"),
                "relevance_score": paper.get("relevance_score"),
                "sources": paper.get("sources", [paper.get("source")]),
            })

        return {
            "status": "success",
            "query": request.query,
            "count": len(results),
            "papers": results,
            "sources": sorted({
                source
                for result in results
                for source in (result.get("sources") or [])
                if source
            }),
        }

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Paper discovery failed: {str(exc)}",
        ) from exc


class PaperProcessRequest(BaseModel):
    title: str = Field(min_length=1, max_length=1000)
    doi: str | None = Field(default=None, max_length=300)
    arxiv_id: str | None = Field(default=None, max_length=100)
    openalex_id: str | None = Field(default=None, max_length=200)
    abstract: str | None = Field(default=None, max_length=50000)
    publication_year: int | None = Field(default=None, ge=1900, le=2100)
    source: str | None = Field(default=None, max_length=100)
    landing_page: str | None = Field(default=None, max_length=2000)
    pdf_url: str | None = Field(default=None, max_length=2000)
    is_open_access: bool | None = None


def _process_selected_paper(paper: dict):
    ingestion = AutomaticIngestion()
    try:
        return ingestion.process_paper(paper)
    finally:
        ingestion.close()


@router.post("/papers/process")
async def process_selected_paper(request: PaperProcessRequest):
    paper = request.model_dump(exclude_none=True)

    if not any(
        paper.get(key)
        for key in ("doi", "arxiv_id", "openalex_id")
    ):
        raise HTTPException(
            status_code=400,
            detail="A DOI, arXiv ID, or OpenAlex ID is required.",
        )

    try:
        result = await run_in_threadpool(
            _process_selected_paper,
            paper,
        )
        return result
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Selected paper processing failed: {str(exc)}",
        ) from exc


class PaperExtractionRequest(BaseModel):
    document_id: str = Field(min_length=16, max_length=64)


def _validate_document_id(document_id: str) -> str:
    # Prevent path traversal; processed IDs may be hex IDs or existing
    # project-specific names containing letters, numbers, underscores or hyphens.
    if not re.fullmatch(r"[A-Za-z0-9_-]{16,64}", document_id):
        raise HTTPException(status_code=400, detail="Invalid document ID.")
    return document_id


def _read_extraction(document_id: str):
    document_id = _validate_document_id(document_id)
    output_path = (
        Path("data/extractions")
        / f"{document_id}_extraction.json"
    )

    if not output_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="No saved extraction exists for this document yet.",
        )

    try:
        return json.loads(output_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise HTTPException(
            status_code=500,
            detail="The saved extraction could not be read.",
        ) from exc


@router.post("/papers/extract")
async def extract_selected_paper(request: PaperExtractionRequest):
    """Extract structured research details from an already processed paper."""
    document_id = _validate_document_id(request.document_id)
    processed_path = Path("data/processed") / f"{document_id}.json"

    if not processed_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Processed paper not found. Process the full paper first.",
        )

    try:
        await run_in_threadpool(extract_paper, document_id)
        return await run_in_threadpool(_read_extraction, document_id)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Paper extraction failed: {str(exc)}",
        ) from exc


@router.get("/papers/extractions/{document_id}")
async def get_paper_extraction(document_id: str):
    """Return the saved extraction JSON for a processed paper."""
    return await run_in_threadpool(_read_extraction, document_id)


# ---------------------------------------------------------
# Research Gap Analyzer
# ---------------------------------------------------------

class GapAnalysisRequest(BaseModel):
    topic: str = Field(..., min_length=2, description="Research topic or question to analyze")
    include_uploaded: bool = True
    include_online: bool = True
    online_limit: int = 6
    document_ids: list[str] | None = None


@router.get("/gaps/uploaded-papers")
async def list_uploaded_papers_for_gap_analysis():
    """List processed/uploaded papers available in the library."""
    try:
        analyzer = GapAnalyzer()
        papers = await run_in_threadpool(analyzer.load_processed_papers)
        extractions_dir = Path("data/extractions")
        for p in papers:
            doc_id = p.get("document_id")
            p["has_extraction"] = bool(
                doc_id and (extractions_dir / f"{doc_id}_extraction.json").is_file()
            )
        return {"papers": papers}
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to list library papers: {str(exc)}",
        ) from exc


@router.post("/gaps/analyze")
async def analyze_research_gaps(request: GapAnalysisRequest):
    """Analyze literature from uploaded papers and/or live online discovery to detect research gaps."""
    topic = request.topic.strip()
    if not topic:
        raise HTTPException(status_code=400, detail="Topic is required.")

    try:
        analyzer = GapAnalyzer()
        collected_papers: list[dict[str, Any]] = []
        collected_extractions: list[dict[str, Any]] = []

        # 1. Fetch uploaded papers if requested
        if request.include_uploaded:
            uploaded_all = await run_in_threadpool(
                analyzer.load_processed_papers, request.document_ids
            )
            if request.document_ids:
                collected_papers.extend(uploaded_all)
            else:
                # Rank or filter papers relevant to topic
                topic_words = set(re.findall(r"\w+", topic.lower()))
                scored = []
                for p in uploaded_all:
                    text = (
                        str(p.get("title") or "") + " " + str(p.get("abstract") or "")
                    ).lower()
                    overlap = sum(1 for w in topic_words if len(w) > 2 and w in text)
                    scored.append((overlap, p))
                scored.sort(key=lambda x: x[0], reverse=True)

                top_uploaded = [p for score, p in scored if score > 0][:8]
                if not top_uploaded and uploaded_all:
                    top_uploaded = uploaded_all[:4]
                collected_papers.extend(top_uploaded)

            target_ids = [
                p.get("document_id") for p in collected_papers if p.get("document_id")
            ]
            collected_extractions = await run_in_threadpool(
                analyzer.load_local_extractions, target_ids
            )

        # 2. Fetch live papers from browser / academic search providers if requested
        if request.include_online:
            discovery = await run_in_threadpool(get_paper_discovery)
            limit = max(1, min(15, request.online_limit))
            online_results = await run_in_threadpool(discovery.search, topic, limit)
            for op in online_results:
                if isinstance(op, dict):
                    source_name = str(op.get("source") or "Academic").upper()
                    op_dict = {
                        "title": op.get("title"),
                        "abstract": op.get("abstract"),
                        "source": f"Live Web ({source_name})",
                        "publication_year": op.get("publication_year"),
                        "authors": op.get("authors"),
                        "landing_page": op.get("landing_page"),
                        "pdf_url": op.get("pdf_url"),
                        "is_open_access": op.get("is_open_access"),
                    }
                else:
                    source_name = str(getattr(op, "source", None) or "Academic").upper()
                    op_dict = {
                        "title": getattr(op, "title", None),
                        "abstract": getattr(op, "abstract", None),
                        "source": f"Live Web ({source_name})",
                        "publication_year": getattr(op, "publication_year", None),
                        "authors": getattr(op, "authors", None),
                        "landing_page": getattr(op, "landing_page", None),
                        "pdf_url": getattr(op, "pdf_url", None),
                        "is_open_access": getattr(op, "is_open_access", None),
                    }
                collected_papers.append(op_dict)

        # 3. Run GapAnalyzer
        report = await run_in_threadpool(
            analyzer.analyze,
            topic,
            collected_papers,
            collected_extractions,
        )

        return report

    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Gap analysis failed: {str(exc)}",
        ) from exc


class PaperCompareRequest(BaseModel):
    query: str = Field(default="Compare the methodologies used in these five papers.", max_length=1000)
    document_ids: list[str] | None = Field(default=None, max_length=20)
    external_papers: list[dict[str, Any]] | None = Field(default=None, max_length=20)
    topic: str | None = Field(default=None, max_length=500)


@router.post("/compare")
@router.post("/papers/compare")
async def compare_papers(request: PaperCompareRequest):
    query = request.query.strip()
    if request.topic:
        query = f"Compare the methodologies, datasets, evaluation metrics and limitations of papers on {request.topic}"

    try:
        return await run_in_threadpool(
            comparison_agent.compare_structured,
            query,
            None,
            request.document_ids,
            request.external_papers,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Research comparison failed: {str(exc)}",
        ) from exc


@router.get("/comparison/available-papers")
async def get_comparison_available_papers():
    """List all available library papers with extractions ready for comparison."""
    try:
        extractions = comparison_agent.load_extractions()
        papers = []
        for e in extractions:
            doc_id = e.get("document_id")
            title = e.get("title") or doc_id
            ext = e.get("extraction", {})
            methods_count = len(ext.get("methods", []))
            datasets_count = len(ext.get("datasets", []))
            findings_count = len(ext.get("findings", []))
            limits_count = len(ext.get("explicit_limitations", []))
            papers.append({
                "document_id": doc_id,
                "title": title,
                "has_extraction": True,
                "methods_count": methods_count,
                "datasets_count": datasets_count,
                "findings_count": findings_count,
                "limits_count": limits_count,
            })
        return {
            "status": "success",
            "count": len(papers),
            "papers": papers,
        }
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to fetch available comparison papers: {str(exc)}",
        ) from exc


# ---------------------------------------------------------
# Citation & Claim Verification
# ---------------------------------------------------------

class ClaimVerificationRequest(BaseModel):
    claim: str = Field(..., min_length=3, max_length=5000, description="Scientific claim or statement to verify")
    document_ids: list[str] | None = Field(default=None, max_length=20)


@router.post("/verify/claim")
@router.post("/citations/verify")
async def verify_empirical_claim(request: ClaimVerificationRequest):
    """Verify an empirical research claim against indexed literature and return a structured audit."""
    claim = request.claim.strip()
    if not claim:
        raise HTTPException(status_code=400, detail="Claim text is required.")

    try:
        report = await run_in_threadpool(
            pipeline.verify_claim,
            claim,
            request.document_ids,
        )
        return {
            "status": "success",
            **report,
        }
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Claim verification failed: {str(exc)}",
        ) from exc
