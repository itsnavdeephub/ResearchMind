
from fastapi import APIRouter, HTTPException

from backend.models import ResearchQuery

router = APIRouter(prefix="/api", tags=["Research"])


@router.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "service": "ResearchMind API"
    }


@router.post("/research")
async def research_query(request: ResearchQuery):
    raise HTTPException(
        status_code=501,
        detail=(
            "The research workflow is not connected yet. "
            "PDF parsing and retrieval must be integrated "
            "before this endpoint can generate research answers."
        )
    )
