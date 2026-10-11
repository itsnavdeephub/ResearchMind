from backend.database.neo4j_db import Neo4jDatabase

DOCUMENT_ID = "528007024733278c19d1cb9b7ccb3b1ed1c54192dbcc661efc3ed3e1e46c958a6"

db = Neo4jDatabase()

query = """
MATCH (p:Paper)
WHERE p.id = $document_id
OPTIONAL MATCH (p)-[r]->(n)
RETURN
    type(r) AS relationship_type,
    labels(n) AS target_labels,
    count(n) AS count
ORDER BY relationship_type
"""

try:
    with db.driver.session(database=db.database) as session:
        records = list(
            session.run(
                query,
                document_id=DOCUMENT_ID
            )
        )

        print("RELATIONSHIPS FROM PAPER:")

        for record in records:
            print(dict(record))

finally:
    db.close()
