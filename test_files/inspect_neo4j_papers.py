from backend.database.neo4j_db import Neo4jDatabase

db = Neo4jDatabase()

query = """
MATCH (p:Paper)
RETURN
    p.id AS id,
    p.title AS title,
    p.source AS source,
    p.openalex_id AS openalex_id
ORDER BY p.title
"""

try:
    with db.driver.session(database=db.database) as session:
        records = list(session.run(query))

        print("DATABASE =", db.database)
        print("PAPER COUNT =", len(records))

        for record in records[-10:]:
            print(dict(record))
finally:
    db.close()
