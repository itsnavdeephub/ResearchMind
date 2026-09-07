import json
from pathlib import Path

from backend.database.neo4j_db import (
    Neo4jDatabase
)


EMBEDDINGS_FILE = Path(
    "data/embeddings/"
    "b9740e63-392c-490a-9498-6e9ece9144d4"
    "_embeddings.json"
)


class PaperGraphIngestor:

    def __init__(self):

        self.db = Neo4jDatabase()

    def load_chunks(self):

        with open(
            EMBEDDINGS_FILE,
            "r",
            encoding="utf-8"
        ) as file:

            return json.load(file)

    def insert_paper(
        self,
        chunks
    ):

        if not chunks:

            return

        first = chunks[0]

        paper_query = """

        MERGE (p:Paper {
            id: $document_id
        })

        SET
            p.title = $title,
            p.doi = $doi,
            p.filename = $filename,
            p.publication_year =
                $publication_year

        """

        with self.db.driver.session(
            database=self.db.database
        ) as session:

            session.run(
                paper_query,
                document_id=
                    first["document_id"],
                title=
                    first.get("title"),
                doi=
                    first.get("doi"),
                filename=
                    first.get("filename"),
                publication_year=
                    first.get(
                        "publication_year"
                    )
            )

        print(
            "Paper node created."
        )

    def insert_sections(
        self,
        chunks
    ):

        sections = {}

        for chunk in chunks:

            section = chunk.get(
                "section"
            )

            if not section:

                continue

            sections[section] = (
                chunk.get(
                    "section_level"
                )
            )

        query = """

        MATCH (p:Paper {
            id: $document_id
        })

        MERGE (s:Section {
            id: $section_id
        })

        SET
            s.name = $section_name,
            s.level = $level

        MERGE (p)-[:HAS_SECTION]->(s)

        """

        with self.db.driver.session(
            database=self.db.database
        ) as session:

            for section_name, level in (
                sections.items()
            ):

                section_id = (
                    f"{chunks[0]['document_id']}"
                    f":section:"
                    f"{section_name}"
                )

                session.run(
                    query,
                    document_id=
                        chunks[0][
                            "document_id"
                        ],
                    section_id=
                        section_id,
                    section_name=
                        section_name,
                    level=level
                )

        print(
            f"Sections created: "
            f"{len(sections)}"
        )

    def insert_chunks(
        self,
        chunks
    ):

        query = """

        MATCH (p:Paper {
            id: $document_id
        })

        MERGE (c:Chunk {
            id: $chunk_id
        })

        SET
            c.number = $chunk_number,
            c.text = $text

        MERGE (p)-[:HAS_CHUNK]->(c)

        WITH c

        MATCH (s:Section {
            id: $section_id
        })

        MERGE (c)-[:BELONGS_TO]->(s)

        """

        with self.db.driver.session(
            database=self.db.database
        ) as session:

            for chunk in chunks:

                section_name = chunk.get(
                    "section"
                )

                section_id = (
                    f"{chunk['document_id']}"
                    f":section:"
                    f"{section_name}"
                )

                session.run(
                    query,
                    document_id=
                        chunk["document_id"],
                    chunk_id=
                        chunk["chunk_id"],
                    chunk_number=
                        chunk["chunk_number"],
                    text=
                        chunk["text"],
                    section_id=
                        section_id
                )

        print(
            f"Chunks created: "
            f"{len(chunks)}"
        )

    def run(self):

        chunks = self.load_chunks()

        print(
            f"Loaded {len(chunks)} chunks."
        )

        self.insert_paper(
            chunks
        )

        self.insert_sections(
            chunks
        )

        self.insert_chunks(
            chunks
        )


if __name__ == "__main__":

    ingestor = PaperGraphIngestor()

    try:

        ingestor.run()

    finally:

        ingestor.db.close()