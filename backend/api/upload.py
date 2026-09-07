from pathlib import Path

from fastapi import (
    APIRouter,
    UploadFile,
    File,
    HTTPException
)

from backend.ingestion.service import process_pdf


router = APIRouter(
    prefix="/api",
    tags=["Documents"]
)


UPLOAD_DIR = Path("data/pdfs")

UPLOAD_DIR.mkdir(
    parents=True,
    exist_ok=True
)


@router.post("/upload")
async def upload_pdf(
    file: UploadFile = File(...)
):

    if not file.filename:
        raise HTTPException(
            status_code=400,
            detail="No filename provided."
        )

    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=400,
            detail="Only PDF files are supported."
        )

    file_path = (
        UPLOAD_DIR /
        file.filename
    )

    try:

        contents = await file.read()

        with open(
            file_path,
            "wb"
        ) as buffer:

            buffer.write(contents)

    except Exception as e:

        raise HTTPException(
            status_code=500,
            detail=f"Failed to save PDF: {str(e)}"
        )

    # -------------------------------
    # MinerU processing
    # -------------------------------

    try:

        result = process_pdf(
            str(file_path)
        )

    except Exception as e:

        raise HTTPException(
            status_code=500,
            detail=f"MinerU processing failed: {str(e)}"
        )

    return {
        "status": "success",
        "filename": file.filename,
        "message": "PDF parsed successfully.",
        "parser": "MinerU",
        "output_directory": result[
            "output_directory"
        ],
        "markdown_file": result[
            "markdown_file"
        ],
        "json_files": result[
            "json_files"
        ]
    }