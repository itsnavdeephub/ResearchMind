from backend.database.neo4j_db import Neo4jDatabase

db = Neo4jDatabase()

query = """
MATCH (c:Chunk)
RETURN count(c) AS total_chunks
"""

try:
    with db.driver.session(database=db.database) as session:
        record = session.run(query).single()
        print("DATABASE =", db.database)
        print("TOTAL CHUNKS =", record["total_chunks"])
finally:
    db.close()
