from backend.database.neo4j_db import Neo4jDatabase

DOCUMENT_ID = "528007024733278c19d1cb9b7ccb3b1ed1c54192dbcc661efc3ed3e1e46c958a6"

query = """
MATCH (p:Paper)
WHERE p.id = $document_id
OPTIONAL MATCH (p)-[:HAS_CHUNK]->(c:Chunk)
RETURN
    p.id AS document_id,
    p.title AS title,
    p.source AS source,
    p.source_url AS source_url,
    p.openalex_id AS openalex_id,
    p.arxiv_id AS arxiv_id,
    p.doi AS doi,
    p.paper_url AS paper_url,
    p.pdf_url AS pdf_url,
    p.filename AS filename,
    p.publication_year AS publication_year,
    count(c) AS chunk_count
"""

db = Neo4jDatabase()

try:
    with db.driver.session(database=db.database) as session:
        record = session.run(
            query,
            document_id=DOCUMENT_ID
        ).single()

        print(dict(record) if record else "NOT FOUND")
finally:
    db.close()
