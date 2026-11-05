import re
from pathlib import Path

from fastapi import (
    APIRouter,
    UploadFile,
    File,
    HTTPException,
)
from fastapi.concurrency import run_in_threadpool

from backend.api.routes import pipeline


router = APIRouter(
    prefix="/api",
    tags=["Documents"],
)


UPLOAD_DIR = Path("data/pdfs")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
MAX_FILE_SIZE = 50 * 1024 * 1024  # 50 MB


def _sanitize_filename(filename: str) -> str:
    """Sanitize filename to prevent directory traversal and invalid characters."""
    base = Path(filename).name
    clean = re.sub(r"[^\w.-]", "_", base)
    if not clean.lower().endswith(".pdf"):
        clean += ".pdf"
    return clean


@router.post("/upload")
async def upload_pdf(
    file: UploadFile = File(...),
):
    if not file.filename:
        raise HTTPException(
            status_code=400,
            detail="No filename provided.",
        )

    clean_filename = _sanitize_filename(file.filename)
    if not clean_filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=400,
            detail="Only PDF files are supported.",
        )

    file_path = UPLOAD_DIR / clean_filename

    try:
        contents = await file.read()
        if len(contents) > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=413,
                detail=f"File exceeds maximum allowed size of {MAX_FILE_SIZE // (1024*1024)}MB.",
            )

        if not contents.startswith(b"%PDF-"):
            raise HTTPException(
                status_code=400,
                detail="File is not a valid PDF document (missing PDF magic header).",
            )

        with open(file_path, "wb") as buffer:
            buffer.write(contents)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to save PDF: {str(e)}",
        )

    try:
        # Run indexing in threadpool; pipeline.index_document internally handles MinerU parsing and vector indexing once
        index_result = await run_in_threadpool(pipeline.index_document, str(file_path))
        doc = index_result.get("document", {})

        return {
            "status": "success",
            "filename": clean_filename,
            "message": "PDF parsed and indexed successfully.",
            "parser": "MinerU",
            "output_directory": doc.get("mineru_output"),
            "document_id": doc.get("document_id"),
            "indexed_chunks": index_result.get("indexed_chunks"),
            "embeddings_file": index_result.get("embeddings_file"),
        }
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"PDF processing pipeline failed: {str(e)}",
        )