from __future__ import annotations

import json
from pathlib import Path


PROCESSED_DIR = Path("data/processed")


def audit_file(path: Path) -> None:
    print("=" * 80)
    print(f"FILE: {path.name}")

    try:
        with path.open("r", encoding="utf-8") as f:
            document = json.load(f)
    except Exception as exc:
        print(f"ERROR: could not read file: {exc}")
        return

    if not isinstance(document, dict):
        print("ERROR: document is not a JSON object")
        return

    document_id = document.get("document_id")
    chunks = document.get("chunks", [])

    print(f"document_id: {document_id}")
    print(f"chunks: {len(chunks)}")

    if not isinstance(chunks, list):
        print("ERROR: chunks is not a list")
        return

    missing_chunk_id = 0
    duplicate_chunk_numbers = []
    duplicate_chunk_ids = []

    seen_numbers = {}
    seen_ids = {}

    for index, chunk in enumerate(chunks):
        if not isinstance(chunk, dict):
            print(f"  [{index}] INVALID chunk object")
            continue

        chunk_number = chunk.get("chunk_number")
        chunk_id = chunk.get("chunk_id")

        if chunk_id is None:
            missing_chunk_id += 1

        if chunk_number in seen_numbers:
            duplicate_chunk_numbers.append(
                (
                    chunk_number,
                    seen_numbers[chunk_number],
                    index,
                )
            )
        else:
            seen_numbers[chunk_number] = index

        if chunk_id is not None:
            if chunk_id in seen_ids:
                duplicate_chunk_ids.append(
                    (
                        chunk_id,
                        seen_ids[chunk_id],
                        index,
                    )
                )
            else:
                seen_ids[chunk_id] = index

    print(f"missing chunk_id: {missing_chunk_id}")
    print(
        f"unique chunk_numbers: {len(seen_numbers)}"
    )
    print(
        f"duplicate chunk_numbers: "
        f"{len(duplicate_chunk_numbers)}"
    )
    print(
        f"duplicate chunk_ids: "
        f"{len(duplicate_chunk_ids)}"
    )

    if duplicate_chunk_numbers:
        print("\nDuplicate chunk numbers:")

        for number, first_index, second_index in (
            duplicate_chunk_numbers[:20]
        ):
            print(
                f"  chunk_number={number}: "
                f"indexes {first_index}, {second_index}"
            )

    if duplicate_chunk_ids:
        print("\nDuplicate chunk IDs:")

        for chunk_id, first_index, second_index in (
            duplicate_chunk_ids[:20]
        ):
            print(
                f"  {chunk_id}: "
                f"indexes {first_index}, {second_index}"
            )


def main() -> None:
    if not PROCESSED_DIR.exists():
        raise FileNotFoundError(
            f"Processed directory not found: "
            f"{PROCESSED_DIR}"
        )

    files = sorted(
        PROCESSED_DIR.glob("*.json")
    )

    print(
        f"Found {len(files)} processed JSON files."
    )

    for path in files:
        audit_file(path)

    print("\n" + "=" * 80)
    print("AUDIT COMPLETE")


if __name__ == "__main__":
    main()