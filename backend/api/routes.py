from fastapi import APIRouter, HTTPException
import json
import re
from pathlib import Path

from backend.models import ResearchQuery, ResearchResponse
from backend.workflow.graph import ResearchPipeline
from fastapi import APIRouter, HTTPException
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field
from backend.external.auto_ingest import AutomaticIngestion
from backend.external.discovery import PaperDiscovery
from backend.agents.research_extractor import extract_paper

router = APIRouter(
    prefix="/api",
    tags=["Research"],
)

pipeline = ResearchPipeline()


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
    limit: int = Field(default=10, ge=1, le=30)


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
        def publication_sort_key(paper):
            try:
                year = int(paper.get("publication_year") or 0)
            except (TypeError, ValueError):
                year = 0

            date = str(paper.get("publication_date") or "")
            return (year, date)

        papers.sort(key=publication_sort_key, reverse=True)
        papers = papers[:request.limit]
        results = []

        for paper in papers[:request.limit]:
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
        ) from ex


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
