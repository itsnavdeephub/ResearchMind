import json
from pathlib import Path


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

    print(
        "\n================================"
    )

    print(
        "       REFERENCE INSPECTION"
    )

    print(
        "================================"
    )

    references = [
        chunk
        for chunk in chunks
        if "reference" in
        chunk.get(
            "section",
            ""
        ).lower()
    ]

    print(
        f"\nReference chunks found: "
        f"{len(references)}"
    )

    for i, chunk in enumerate(
        references,
        start=1
    ):

        print(
            f"\n========== REFERENCE {i} =========="
        )

        print(
            "Chunk ID:",
            chunk.get(
                "chunk_id"
            )
        )

        print(
            "Section:",
            chunk.get(
                "section"
            )
        )

        print(
            "\nText:"
        )

        print(
            chunk.get(
                "text",
                ""
            )[:3000]
        )