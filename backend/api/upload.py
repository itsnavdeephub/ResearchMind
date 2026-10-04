from pathlib import Path

from fastapi import (
    APIRouter,
    UploadFile,
    File,
    HTTPException,
)

from backend.ingestion.service import process_pdf
from backend.workflow.graph import ResearchPipeline


router = APIRouter(
    prefix="/api",
    tags=["Documents"],
)


UPLOAD_DIR = Path("data/pdfs")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

pipeline = ResearchPipeline()


@router.post("/upload")
async def upload_pdf(
    file: UploadFile = File(...),
):

    if not file.filename:
        raise HTTPException(
            status_code=400,
            detail="No filename provided.",
        )

    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=400,
            detail="Only PDF files are supported.",
        )

    file_path = UPLOAD_DIR / file.filename

    try:
        contents = await file.read()
        with open(file_path, "wb") as buffer:
            buffer.write(contents)
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to save PDF: {str(e)}",
        )

    try:
        parse_result = process_pdf(str(file_path))
        index_result = pipeline.index_document(str(file_path))

        markdown_files = parse_result.get("markdown_files", [])
        markdown_file = markdown_files[0] if markdown_files else None

        return {
            "status": "success",
            "filename": file.filename,
            "message": "PDF parsed and indexed successfully.",
            "parser": "MinerU",
            "output_directory": parse_result.get("output_directory"),
            "markdown_file": markdown_file,
            "markdown_files": markdown_files,
            "json_files": parse_result.get("json_files", []),
            "document_id": index_result["document"].get("document_id"),
            "indexed_chunks": index_result.get("indexed_chunks"),
            "embeddings_file": index_result.get("embeddings_file"),
        }
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"PDF processing pipeline failed: {str(e)}",
        )