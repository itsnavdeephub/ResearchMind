import json
from pathlib import Path

from backend.graph.reference_parser import (
    ReferenceParser
)


EMBEDDINGS_FILE = Path(
    "data/embeddings/"
    "b9740e63-392c-490a-9498-6e9ece9144d4"
    "_embeddings.json"
)


if __name__ == "__main__":

    with open(
        EMBEDDINGS_FILE,
        "r",
        encoding="utf-8"
    ) as f:

        chunks = json.load(f)

    reference_text = " ".join(
        chunk["text"]
        for chunk in chunks
        if chunk.get(
            "section",
            ""
        ).lower() == "references"
    )

    references = (
        ReferenceParser.parse(
            reference_text
        )
    )

    print(
        "\n================================"
    )

    print(
        "     PARSED REFERENCES"
    )

    print(
        "================================"
    )

    print(
        f"\nReferences found: "
        f"{len(references)}"
    )

    for ref in references:

        print(
            "\n----------------------------"
        )

        print(
            "Number:",
            ref[
                "reference_number"
            ]
        )

        print(
            "Title:",
            ref[
                "title"
            ]
        )

        print(
            "DOI:",
            ref[
                "doi"
            ]
        )