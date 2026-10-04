from backend.database.neo4j_db import Neo4jDatabase


DOCUMENT_ID = "__researchmind_has_chunk_test_paper__"
CHUNK_ID = "__researchmind_has_chunk_test_chunk__"


def main():
    db = Neo4jDatabase()

    try:
        with db.driver.session(database=db.database) as session:

            session.run(
                """
                MERGE (p:Paper {id: $document_id})
                SET p.title = 'HAS_CHUNK Test Paper'
                """,
                document_id=DOCUMENT_ID
            ).consume()

            session.run(
                """
                MERGE (c:Chunk {id: $chunk_id})
                SET c.number = 0,
                    c.text = 'HAS_CHUNK test'
                """,
                chunk_id=CHUNK_ID
            ).consume()

            session.run(
                """
                MATCH (p:Paper {id: $document_id})
                MATCH (c:Chunk {id: $chunk_id})
                MERGE (p)-[:HAS_CHUNK]->(c)
                """,
                document_id=DOCUMENT_ID,
                chunk_id=CHUNK_ID
            ).consume()

            result = session.run(
                """
                MATCH (p:Paper {id: $document_id})
                      -[r:HAS_CHUNK]->
                      (c:Chunk {id: $chunk_id})
                RETURN
                    p.id AS paper_id,
                    type(r) AS relationship,
                    c.id AS chunk_id
                """,
                document_id=DOCUMENT_ID,
                chunk_id=CHUNK_ID
            )

            record = result.single()

            print("\nHAS_CHUNK TEST:")

            if record:
                print(dict(record))
                print("PASS: Paper -> HAS_CHUNK -> Chunk")
            else:
                print("FAIL: relationship not found")

    finally:
        db.close()


if __name__ == "__main__":
    main()