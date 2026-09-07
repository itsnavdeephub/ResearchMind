import json
import uuid
from pathlib import Path

from backend.ingestion.mineru_parser import (
    MinerUParser
)

from backend.ingestion.metadata import (
    extract_title,
    extract_abstract,
    extract_doi,
    extract_year
)

from backend.ingestion.section_parser import (
    parse_sections
)

from backend.ingestion.section_chunker import (
    chunk_section
)

import hashlib


def generate_document_id(
    doi=None,
    openalex_id=None,
    arxiv_id=None,
    pdf_path=None
):

    identity = (
        doi
        or openalex_id
        or arxiv_id
    )

    if not identity and pdf_path:

        with open(
            pdf_path,
            "rb"
        ) as f:

            identity = hashlib.sha256(
                f.read()
            ).hexdigest()

    if not identity:

        raise ValueError(
            "Cannot generate stable document ID."
        )

    return str(
        hashlib.sha256(
            identity.strip()
            .lower()
            .encode("utf-8")
        ).hexdigest()
    )


parser = MinerUParser(
    output_dir="data/processed"
)


def read_markdown(
    markdown_files: list[str]
) -> str:

    if not markdown_files:

        raise ValueError(
            "MinerU did not generate a Markdown file."
        )

    markdown_path = Path(
        markdown_files[0]
    )

    return markdown_path.read_text(
        encoding="utf-8"
    )


def process_document(
    pdf_path: str
) -> dict:

    result = parser.parse(
        pdf_path
    )

    markdown = read_markdown(
        result["markdown_files"]
    )

    sections = parse_sections(
        markdown
    )

    chunks = []

    for section in sections:

        section_chunks = chunk_section(
            section
        )

        chunks.extend(
            section_chunks
        )

    document_id = generate_document_id(
        doi=extract_doi(markdown),
        pdf_path=pdf_path
    )

    document = {

        "document_id": document_id,

        "filename": result["filename"],

        "title": extract_title(
            markdown
        ),

        "abstract": extract_abstract(
            markdown
        ),

        "doi": extract_doi(
            markdown
        ),

        "publication_year": extract_year(
            markdown
        ),

        "sections": [
            {
                "title": section.title,
                "level": section.level,
                "content": section.content
            }
            for section in sections
        ],

        "chunks": chunks,

        "images": result[
            "image_files"
        ],

        "mineru_output": result[
            "output_directory"
        ]
    }

    # Save structured document
    output_dir = Path(
        "data/processed"
    )

    output_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    output_file = (
        output_dir /
        f"{document_id}.json"
    )

    with open(
        output_file,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            document,
            file,
            ensure_ascii=False,
            indent=2
        )

    return document