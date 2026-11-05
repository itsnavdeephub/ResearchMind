from __future__ import annotations

from backend.database.neo4j_db import Neo4jDatabase


class GraphRetriever:

    def __init__(self):
        self.db = Neo4jDatabase()

    def get_chunk_context(self, chunk_id: str):

        if not chunk_id or not str(chunk_id).strip():
            return None

        query = """
        MATCH (p:Paper)-[:HAS_CHUNK]->(c:Chunk)
        WHERE c.id = $chunk_id

        OPTIONAL MATCH (c)-[:BELONGS_TO]->(s:Section)

        RETURN
            p.id AS paper_id,
            p.title AS paper_title,
            p.doi AS doi,
            p.openalex_id AS openalex_id,
            p.arxiv_id AS arxiv_id,
            p.publication_year AS publication_year,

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

    def get_related_chunks(
        self,
        chunk_id: str,
        limit: int = 5
    ):

        if not chunk_id or not str(chunk_id).strip():
            return []

        if limit <= 0:
            return []

        query = """
        MATCH (c:Chunk)-[:BELONGS_TO]->(s:Section)
        WHERE c.id = $chunk_id

        MATCH (other:Chunk)-[:BELONGS_TO]->(s)
        WHERE
            other.id <> c.id
            AND other.number IS NOT NULL
            AND c.number IS NOT NULL

        RETURN
            other.id AS chunk_id,
            other.number AS chunk_number,
            other.text AS text,

            s.id AS section_id,
            s.name AS section,
            s.level AS section_level

        ORDER BY
            abs(other.number - c.number),
            other.number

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

            related_chunks = []

            for record in result:

                item = dict(record)

                if not item.get("chunk_id"):
                    continue

                if item.get("chunk_number") is None:
                    continue

                if not item.get("text"):
                    continue

                related_chunks.append(item)

            return related_chunks

    def get_paper_context(self, chunk_id: str):

        if not chunk_id or not str(chunk_id).strip():
            return None

        query = """
        MATCH (p:Paper)-[:HAS_CHUNK]->(c:Chunk)
        WHERE c.id = $chunk_id

        OPTIONAL MATCH (p)-[:HAS_SECTION]->(s:Section)

        WITH
            p,
            collect(
                CASE
                    WHEN s IS NULL THEN NULL
                    ELSE {
                        id: s.id,
                        name: s.name,
                        level: s.level
                    }
                END
            ) AS collected_sections

        RETURN
            p.id AS paper_id,
            p.title AS title,
            p.doi AS doi,
            p.openalex_id AS openalex_id,
            p.arxiv_id AS arxiv_id,
            p.publication_year AS publication_year,

            [
                section IN collected_sections
                WHERE section IS NOT NULL
            ] AS sections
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

    def retrieve(
        self,
        chunk_id: str,
        neighbor_limit: int = 5
    ):

        if not chunk_id or not str(chunk_id).strip():
            return None

        if neighbor_limit <= 0:
            neighbor_limit = 5

        try:
            source = self.get_chunk_context(
                chunk_id=chunk_id
            )

            if source is None:
                return None

            related_chunks = self.get_related_chunks(
                chunk_id=chunk_id,
                limit=neighbor_limit
            )

            paper = self.get_paper_context(
                chunk_id=chunk_id
            )

            return {
                "source": source,
                "paper": paper,
                "related_chunks": related_chunks
            }
        except Exception as exc:
            print(f"[GraphRetriever] Neo4j graph context unavailable: {exc}")
            return None

    def close(self):

        if hasattr(self.db, "close"):
            self.db.close()