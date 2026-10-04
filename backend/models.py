from pydantic import BaseModel, Field


class ResearchQuery(BaseModel):
    query: str = Field(
        ...,
        min_length=3,
        description="Research question provided by the user"
    )


class ResearchResponse(BaseModel):
    status: str
    query: str
    message: str


class UploadResponse(BaseModel):
    status: str
    filename: str
    message: str