from fastapi import APIRouter

from backend.models import ResearchQuery, ResearchResponse

router = APIRouter(
    prefix="/api",
    tags=["Research"]
)


@router.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "service": "ResearchMind API"
    }


@router.post("/research", response_model=ResearchResponse)
async def research_query(request: ResearchQuery):

    return ResearchResponse(
        status="success",
        query=request.query,
        message="Research pipeline will be executed here."
    )