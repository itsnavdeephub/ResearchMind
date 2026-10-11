from fastapi import APIRouter, HTTPException

from backend.models import ResearchQuery, ResearchResponse
from backend.workflow.graph import ResearchPipeline
from fastapi import APIRouter, HTTPException
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

from backend.external.discovery import PaperDiscovery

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
