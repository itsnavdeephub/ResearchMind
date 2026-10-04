from backend.ingestion.document import (
    DocumentSection
)


def chunk_section(
    section: DocumentSection,
    chunk_size: int = 1200,
    overlap: int = 200
) -> list[dict]:

    words = section.content.split()

    if not words:
        return []

    chunks = []

    start = 0

    chunk_number = 0

    while start < len(words):

        end = start + chunk_size

        chunk_words = words[start:end]

        text = " ".join(chunk_words)

        chunks.append({

            "section": section.title,

            "section_level": section.level,

            "chunk_number": chunk_number,

            "text": text,

        })

        chunk_number += 1

        if end >= len(words):

            break

        start = end - overlap

    return chunks