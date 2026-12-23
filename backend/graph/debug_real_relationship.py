import json
from pathlib import Path

from backend.database.neo4j_db import Neo4jDatabase


DOCUMENT_ID = "528007"


def find_document():
    processed_dir = Path("data/processed")

    matches = list(
        processed_dir.glob(f"{DOCUMENT_ID}*.json")
    )

    if not matches:
        raise FileNotFoundError(
            f"No processed document starting with {DOCUMENT_ID} found."
        )

    return matches[0]


def main():
    document_file = find_document()

    print(f"Document file: {document_file}")

    with open(
        document_file,
        "r",
        encoding="utf-8"
    ) as f:
        document = json.load(f)

    document_id = document["document_id"]

    print(f"Document ID: {document_id}")
    print(f"Chunks in JSON: {len(document['chunks'])}")

    first_chunk = document["chunks"][0]
    chunk_id = first_chunk["chunk_id"]

    print(f"First chunk ID: {chunk_id}")

    db = Neo4jDatabase()

    try:
        with db.driver.session(
            database=db.database
        ) as session:

            paper_result = session.run(
                """
                MATCH (p:Paper)
                WHERE p.id = $document_id
                RETURN p.id AS paper_id
                """,
                document_id=document_id
            )

            paper = paper_result.single()

            print("\nPAPER:")
            print(dict(paper) if paper else "NOT FOUND")

            chunk_result = session.run(
                """
                MATCH (c:Chunk)
                WHERE c.id = $chunk_id
                RETURN
                    c.id AS chunk_id,
                    c.number AS number
                """,
                chunk_id=chunk_id
            )

            chunk = chunk_result.single()

            print("\nCHUNK:")
            print(dict(chunk) if chunk else "NOT FOUND")

            relationship_result = session.run(
                """
                MATCH (p:Paper)-[r:HAS_CHUNK]->(c:Chunk)
                WHERE
                    p.id = $document_id
                    AND c.id = $chunk_id
                RETURN
                    p.id AS paper_id,
                    type(r) AS relationship,
                    c.id AS chunk_id
                """,
                document_id=document_id,
                chunk_id=chunk_id
            )

            relationship = relationship_result.single()

            print("\nRELATIONSHIP:")
            print(
                dict(relationship)
                if relationship
                else "NOT FOUND"
            )

    finally:
        db.close()


if __name__ == "__main__":
    main()