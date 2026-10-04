from pathlib import Path
import fitz


def extract_pdf_text(file_path: str) -> dict:
    """
    Extract text and basic information from a PDF.
    """

    path = Path(file_path)

    if not path.exists():
        raise FileNotFoundError(f"PDF not found: {file_path}")

    if path.suffix.lower() != ".pdf":
        raise ValueError("File must be a PDF.")

    document = fitz.open(file_path)

    pages = []

    for page_number, page in enumerate(document, start=1):
        text = page.get_text("text")

        pages.append({
            "page_number": page_number,
            "text": text
        })

    result = {
        "filename": path.name,
        "page_count": len(document),
        "pages": pages
    }

    document.close()

    return result