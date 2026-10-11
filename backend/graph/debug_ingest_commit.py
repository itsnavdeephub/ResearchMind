from pathlib import Path

from backend.graph.ingest_graph import PaperGraphIngestor


DOCUMENT_FILE = Path(
    "data/processed/"
    "528007024733278c19d1cb9b7ccb3b1ed1c54192dbcc661efc3ed3e1e46c958a.json"
)


def main():
    ingestor = PaperGraphIngestor(str(DOCUMENT_FILE))

    try:
        document = ingestor.load_document()
        document_id = ingestor.validate_chunks(document)

        print(f"Document ID: {document_id}")
        print(f"Chunks: {len(document['chunks'])}")

        with ingestor.db.driver.session(
            database=ingestor.db.database
        ) as session:

            print("\nBEFORE INGESTION:")

            result = session.run(
                """
                MATCH (p:Paper {id: $document_id})
                RETURN count(p) AS paper_count
                """,
                document_id=document_id
            )

            print(dict(result.single()))

            print("\nRUNNING INGESTION:")

            ingest_result = session.execute_write(
                ingestor._ingest_transaction,
                document
            )

            print("Transaction result:")
            print(ingest_result)

            print("\nAFTER INGESTION - SAME SESSION:")

            result = session.run(
                """
                MATCH (p:Paper {id: $document_id})
                OPTIONAL MATCH (p)-[:HAS_CHUNK]->(c:Chunk)
                RETURN
                    count(DISTINCT p) AS paper_count,
                    count(c) AS chunk_count
                """,
                document_id=document_id
            )

            print(dict(result.single()))

            print("\nDIRECT CHUNK CHECK:")

            result = session.run(
                """
                MATCH (c:Chunk)
                WHERE c.id STARTS WITH $prefix
                RETURN count(c) AS chunk_count
                """,
                prefix=document_id + "_chunk_"
            )

            print(dict(result.single()))

        print("\nAFTER SESSION CLOSE:")

        with ingestor.db.driver.session(
            database=ingestor.db.database
        ) as session:

            result = session.run(
                """
                MATCH (p:Paper {id: $document_id})
                OPTIONAL MATCH (p)-[:HAS_CHUNK]->(c:Chunk)
                RETURN
                    count(DISTINCT p) AS paper_count,
                    count(c) AS chunk_count
                """,
                document_id=document_id
            )

            print(dict(result.single()))

    finally:
        ingestor.db.close()


if __name__ == "__main__":
    main()