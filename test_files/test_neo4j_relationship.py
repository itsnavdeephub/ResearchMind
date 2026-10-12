from backend.database.neo4j_db import Neo4jDatabase

TEST_PAPER = "__researchmind_relationship_test_paper__"
TEST_CHUNK = "__researchmind_relationship_test_chunk__"

db = Neo4jDatabase()

try:
    with db.driver.session(database=db.database) as session:

        def work(tx):
            tx.run(
                """
                MERGE (p:Paper {id: $paper_id})
                MERGE (c:Chunk {id: $chunk_id})
                SET c.number = 999999,
                    c.text = "relationship test"
                MERGE (p)-[:HAS_CHUNK]->(c)
                """,
                paper_id=TEST_PAPER,
                chunk_id=TEST_CHUNK,
            ).consume()

            result = tx.run(
                """
                MATCH (p:Paper)-[r:HAS_CHUNK]->(c:Chunk)
                WHERE p.id = $paper_id
                  AND c.id = $chunk_id
                RETURN p.id AS paper_id,
                       type(r) AS relationship,
                       c.id AS chunk_id
                """,
                paper_id=TEST_PAPER,
                chunk_id=TEST_CHUNK,
            ).single()

            return result

        result = session.execute_write(work)

        print("SAME TRANSACTION RESULT:")
        print(dict(result) if result else "NOT FOUND")

        check = session.run(
            """
            MATCH (p:Paper)-[r:HAS_CHUNK]->(c:Chunk)
            WHERE p.id = $paper_id
              AND c.id = $chunk_id
            RETURN p.id AS paper_id,
                   type(r) AS relationship,
                   c.id AS chunk_id
            """,
            paper_id=TEST_PAPER,
            chunk_id=TEST_CHUNK,
        ).single()

        print("\nAFTER COMMIT RESULT:")
        print(dict(check) if check else "NOT FOUND")

finally:
    db.close()
