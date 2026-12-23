from backend.database.neo4j_db import Neo4jDatabase

db = Neo4jDatabase()

query = """
MATCH (c:Chunk)
WHERE c.id STARTS WITH $prefix
OPTIONAL MATCH (p:Paper)-[:HAS_CHUNK]->(c)
RETURN
    c.id AS chunk_id,
    c.number AS chunk_number,
    p.id AS paper_id,
    p.title AS paper_title
ORDER BY c.number
"""

prefix = "528007024733278c19d1cb9b7ccb3b1ed1c54192dbcc661efc3ed3e1e46c958a6_chunk_"

try:
    with db.driver.session(database=db.database) as session:
        records = list(session.run(query, prefix=prefix))

        print("MATCHING CHUNKS =", len(records))

        for record in records[:10]:
            print(dict(record))

        if len(records) > 10:
            print("...")
            for record in records[-3:]:
                print(dict(record))
finally:
    db.close()
