from backend.database.neo4j_db import (
    Neo4jDatabase
)


class GraphRetriever:

    def __init__(self):

        self.db = Neo4jDatabase()

    # ---------------------------------
    # Find chunk by ID
    # ---------------------------------

    def get_chunk_context(
        self,
        chunk_id: str
    ):

        query = """

        MATCH (p:Paper)-[:HAS_CHUNK]->(c:Chunk)
        WHERE c.id = $chunk_id

        OPTIONAL MATCH
            (c)-[:BELONGS_TO]->(s:Section)

        RETURN
            p.id AS paper_id,
            p.title AS paper_title,
            p.doi AS doi,
            p.publication_year AS year,

            c.id AS chunk_id,
            c.number AS chunk_number,
            c.text AS chunk_text,

            s.id AS section_id,
            s.name AS section_name,
            s.level AS section_level

        """

        with self.db.driver.session(
            database=self.db.database
        ) as session:

            result = session.run(
                query,
                chunk_id=chunk_id
            )

            record = result.single()

            if record is None:

                return None

            return dict(record)

    # ---------------------------------
    # Get neighboring chunks
    # ---------------------------------

    def get_related_chunks(
        self,
        chunk_id: str,
        limit: int = 5
    ):

        query = """

        MATCH
            (p:Paper)-[:HAS_CHUNK]->(c:Chunk)
        WHERE c.id = $chunk_id

        MATCH
            (c)-[:BELONGS_TO]->(s:Section)

        MATCH
            (other:Chunk)-[:BELONGS_TO]->(s)

        WHERE other.id <> c.id

        RETURN
            other.id AS chunk_id,
            other.number AS chunk_number,
            other.text AS text,
            s.name AS section

        ORDER BY
            abs(other.number - c.number)

        LIMIT $limit

        """

        with self.db.driver.session(
            database=self.db.database
        ) as session:

            result = session.run(
                query,
                chunk_id=chunk_id,
                limit=limit
            )

            return [
                dict(record)
                for record in result
            ]

    # ---------------------------------
    # Get paper context
    # ---------------------------------

    def get_paper_context(
        self,
        chunk_id: str
    ):

        query = """

        MATCH
            (p:Paper)-[:HAS_CHUNK]->(c:Chunk)

        WHERE c.id = $chunk_id

        OPTIONAL MATCH
            (p)-[:HAS_SECTION]->(s:Section)

        RETURN
            p.id AS paper_id,
            p.title AS title,
            p.doi AS doi,
            p.publication_year AS year,
            collect({
                id: s.id,
                name: s.name,
                level: s.level
            }) AS sections

        """

        with self.db.driver.session(
            database=self.db.database
        ) as session:

            result = session.run(
                query,
                chunk_id=chunk_id
            )

            record = result.single()

            if record is None:

                return None

            return dict(record)

    # ---------------------------------
    # Complete graph retrieval
    # ---------------------------------

    def retrieve(
        self,
        chunk_id: str,
        neighbor_limit: int = 5
    ):

        context = self.get_chunk_context(
            chunk_id
        )

        if context is None:

            return None

        neighbors = (
            self.get_related_chunks(
                chunk_id,
                limit=neighbor_limit
            )
        )

        paper = (
            self.get_paper_context(
                chunk_id
            )
        )

        return {

            "source": context,

            "paper": paper,

            "related_chunks":
                neighbors
        }

    def close(self):

        self.db.close()