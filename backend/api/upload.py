
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, UploadFile, File, HTTPException
from starlette.concurrency import run_in_threadpool

from backend.ingestion.service import process_pdf

router = APIRouter(prefix="/api", tags=["Documents"])

UPLOAD_DIR = Path("data/pdfs")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

MAX_FILE_SIZE = 50 * 1024 * 1024  # 50 MB
CHUNK_SIZE = 1024 * 1024  # 1 MB


@router.post("/upload")
async def upload_pdf(file: UploadFile = File(...)):
    if not file.filename:
        raise HTTPException(
            status_code=400,
            detail="No filename provided."
        )

    if Path(file.filename).suffix.lower() != ".pdf":
        raise HTTPException(
            status_code=400,
            detail="Only PDF files are supported."
        )

    # Generate a server-side filename to avoid path traversal
    # and accidental overwriting of another upload.
    safe_filename = f"{uuid4().hex}.pdf"
    file_path = UPLOAD_DIR / safe_filename

    total_size = 0
    header = b""

    try:
        with file_path.open("wb") as output:
            while True:
                chunk = await file.read(CHUNK_SIZE)
                if not chunk:
                    break

                total_size += len(chunk)

                if total_size > MAX_FILE_SIZE:
                    raise HTTPException(
                        status_code=413,
                        detail="PDF exceeds the 50 MB limit."
                    )

                if len(header) < 5:
                    header += chunk[:5 - len(header)]

                output.write(chunk)

        if header != b"%PDF-":
            raise HTTPException(
                status_code=400,
                detail="Uploaded file does not have a valid PDF header."
            )

        # MinerU is a blocking subprocess; avoid blocking
        # the FastAPI event loop.
        result = await run_in_threadpool(
            process_pdf,
            str(file_path)
        )

        markdown_files = result["markdown_files"]

        if not markdown_files:
            raise RuntimeError(
                "MinerU completed but did not generate any Markdown files."
            )

        return {
            "status": "success",
            "filename": file.filename,
            "stored_filename": safe_filename,
            "message": "PDF parsed successfully.",
            "parser": "MinerU",
            "output_directory": result["output_directory"],
            "markdown_file": markdown_files[0],
            "markdown_files": markdown_files,
            "json_files": result["json_files"],
            "image_files": result["image_files"]
        }

    except HTTPException:
        file_path.unlink(missing_ok=True)
        raise

    except Exception as exc:
        file_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=500,
            detail=f"PDF processing failed: {exc}"
        ) from exc

    finally:
        await file.close()
