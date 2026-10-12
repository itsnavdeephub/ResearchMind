from backend.database.neo4j_db import Neo4jDatabase

db = Neo4jDatabase()

try:
    with db.driver.session(database=db.database) as session:

        print("=== CHUNKS BY DOCUMENT ===")

        rows = session.run(
            "MATCH (c:Chunk) "
            "RETURN c.document_id AS document_id, "
            "count(c) AS chunks "
            "ORDER BY document_id"
        )

        for row in rows:
            print(dict(row))

        total = session.run(
            "MATCH (c:Chunk) "
            "RETURN count(c) AS n"
        ).single()["n"]

        papers = session.run(
            "MATCH (p:Paper) "
            "RETURN count(p) AS n"
        ).single()["n"]

        sections = session.run(
            "MATCH (s:Section) "
            "RETURN count(s) AS n"
        ).single()["n"]

        has_chunk = session.run(
            "MATCH ()-[r:HAS_CHUNK]->() "
            "RETURN count(r) AS n"
        ).single()["n"]

        belongs_to = session.run(
            "MATCH ()-[r:BELONGS_TO]->() "
            "RETURN count(r) AS n"
        ).single()["n"]

        print()
        print("Total papers:", papers)
        print("Total sections:", sections)
        print("Total chunks:", total)
        print("HAS_CHUNK relationships:", has_chunk)
        print("BELONGS_TO relationships:", belongs_to)

finally:
    db.close()
