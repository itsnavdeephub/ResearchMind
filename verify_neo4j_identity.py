from backend.database.neo4j_db import Neo4jDatabase

DOCUMENT_ID = "528007024733278c19d1cb9b7ccb3b1ed1c54192dbcc661efc3ed3e1e46c958a6"
CHUNK_ID = DOCUMENT_ID + "_chunk_38"

db = Neo4jDatabase()

try:
    with db.driver.session(database=db.database) as session:

        print("DATABASE =", db.database)

        chunk_query = """
        MATCH (c:Chunk)
        WHERE c.id = $chunk_id
        RETURN
            c.id AS chunk_id,
            c.number AS chunk_number,
            c.text AS text
        """

        chunk = session.run(
            chunk_query,
            chunk_id=CHUNK_ID
        ).single()

        print("\nCHUNK RESULT:")
        print(dict(chunk) if chunk else "NOT FOUND")

        paper_query = """
        MATCH (p:Paper)
        WHERE p.id = $document_id
        RETURN
            p.id AS document_id,
            p.title AS title,
            p.source AS source,
            p.source_url AS source_url,
            p.openalex_id AS openalex_id,
            p.doi AS doi,
            p.paper_url AS paper_url,
            p.filename AS filename,
            p.publication_year AS publication_year
        """

        paper = session.run(
            paper_query,
            document_id=DOCUMENT_ID
        ).single()

        print("\nPAPER RESULT:")
        print(dict(paper) if paper else "NOT FOUND")

        relationship_query = """
        MATCH (p:Paper)-[:HAS_CHUNK]->(c:Chunk)
        WHERE c.id = $chunk_id
        RETURN
            p.id AS paper_id,
            p.title AS paper_title,
            c.id AS chunk_id
        """

        relationship = session.run(
            relationship_query,
            chunk_id=CHUNK_ID
        ).single()

        print("\nRELATIONSHIP RESULT:")
        print(dict(relationship) if relationship else "NOT FOUND")

finally:
    db.close()
