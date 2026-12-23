import re

from backend.ingestion.document import (
    DocumentSection
)


def parse_sections(
    markdown: str
) -> list[DocumentSection]:

    lines = markdown.splitlines()

    sections = []

    current_title = "Document"

    current_level = 1

    current_content = []

    for line in lines:

        heading = re.match(
            r"^(#{1,6})\s+(.*)",
            line.strip()
        )

        if heading:

            # Save previous section
            if current_content:

                content = "\n".join(
                    current_content
                ).strip()

                if content:

                    sections.append(
                        DocumentSection(
                            title=current_title,
                            content=content,
                            level=current_level
                        )
                    )

            current_level = len(
                heading.group(1)
            )

            current_title = (
                heading.group(2).strip()
            )

            current_content = []

        else:

            current_content.append(line)

    # Save final section
    if current_content:

        content = "\n".join(
            current_content
        ).strip()

        if content:

            sections.append(
                DocumentSection(
                    title=current_title,
                    content=content,
                    level=current_level
                )
            )

    return sections