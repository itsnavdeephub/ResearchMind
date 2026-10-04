from fastapi import APIRouter, HTTPException

from backend.models import ResearchQuery, ResearchResponse
from backend.workflow.graph import ResearchPipeline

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