from backend.database.neo4j_db import Neo4jDatabase

PREFIX = "528007024733278c19d1cb9b7ccb3b1ed1c54192dbcc661efc3ed3e1e46c958a"

db = Neo4jDatabase()

try:
    with db.driver.session(database=db.database) as session:

        query = """
        MATCH (c:Chunk)
        WHERE c.id STARTS WITH $prefix
        RETURN
            count(c) AS count,
            collect(c.id) AS ids
        """

        record = session.run(
            query,
            prefix=PREFIX
        ).single()

        print("CHUNKS WITH PREFIX =", record["count"])

        for chunk_id in record["ids"]:
            print(chunk_id)

        paper_query = """
        MATCH (p:Paper)
        WHERE p.id STARTS WITH $prefix
        RETURN
            count(p) AS count,
            collect(p.id) AS ids
        """

        paper_record = session.run(
            paper_query,
            prefix=PREFIX
        ).single()

        print("\nPAPERS WITH PREFIX =", paper_record["count"])

        for paper_id in paper_record["ids"]:
            print(paper_id)

finally:
    db.close()
