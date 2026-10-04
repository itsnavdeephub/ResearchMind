import json
import sys
from pathlib import Path

from backend.database.neo4j_db import Neo4jDatabase


class PaperGraphIngestor:

    def __init__(self, embeddings_file: str):
        self.embeddings_file = Path(embeddings_file)
        self.db = Neo4jDatabase()

    def load_document(self):
        if not self.embeddings_file.exists():
            raise FileNotFoundError(
                f"Processed document file not found: "
                f"{self.embeddings_file}"
            )

        with self.embeddings_file.open(
            "r",
            encoding="utf-8"
        ) as file:
            document = json.load(file)

        if not isinstance(document, dict):
            raise ValueError(
                "Processed document must be a JSON object."
            )

        chunks = document.get("chunks")

        if not isinstance(chunks, list):
            raise ValueError(
                "Processed document must contain a 'chunks' list."
            )

        if not chunks:
            raise ValueError(
                "Processed document contains no chunks."
            )

        document_id = document.get("document_id")

        if not document_id:
            raise ValueError(
                "Processed document is missing 'document_id'."
            )

        return document

    def validate_chunks(self, document):
        document_id = document["document_id"]
        chunks = document["chunks"]

        seen_ids = set()
        seen_numbers = set()

        for index, chunk in enumerate(chunks):

            if not isinstance(chunk, dict):
                raise ValueError(
                    f"Chunk {index} must be a JSON object."
                )

            required_fields = [
                "chunk_id",
                "chunk_number",
                "text",
            ]

            for field in required_fields:
                if field not in chunk:
                    raise ValueError(
                        f"Chunk {index} is missing "
                        f"required field '{field}'."
                    )

            chunk_id = chunk["chunk_id"]
            chunk_number = chunk["chunk_number"]

            if not isinstance(chunk_number, int):
                raise ValueError(
                    f"chunk_number must be an integer: {chunk_id}"
                )

            expected_chunk_id = (
                f"{document_id}_chunk_{chunk_number}"
            )

            if chunk_id != expected_chunk_id:
                raise ValueError(
                    f"Invalid chunk ID for chunk {chunk_number}.\n"
                    f"Expected: {expected_chunk_id}\n"
                    f"Found: {chunk_id}"
                )

            if chunk_id in seen_ids:
                raise ValueError(
                    f"Duplicate chunk ID: {chunk_id}"
                )

            if chunk_number in seen_numbers:
                raise ValueError(
                    f"Duplicate chunk number: {chunk_number}"
                )

            if not chunk["text"]:
                raise ValueError(
                    f"Chunk has empty text: {chunk_id}"
                )

            seen_ids.add(chunk_id)
            seen_numbers.add(chunk_number)

        expected_numbers = set(range(len(chunks)))

        if seen_numbers != expected_numbers:
            raise ValueError(
                "Chunk numbers must be globally numbered "
                "from 0 to N-1."
            )

        return document_id

    def insert_paper(self, document, tx=None):

        document_id = document["document_id"]

        query = """
        MERGE (p:Paper {id: $document_id})
        SET
            p.title = $title,
            p.doi = $doi,
            p.openalex_id = $openalex_id,
            p.arxiv_id = $arxiv_id,
            p.filename = $filename,
            p.publication_year = $publication_year,
            p.source = $source,
            p.source_url = $source_url,
            p.paper_url = $paper_url,
            p.pdf_url = $pdf_url
        RETURN p.id AS id
        """

        parameters = {
            "document_id": document_id,
            "title": document.get("title"),
            "doi": document.get("doi"),
            "openalex_id": document.get("openalex_id"),
            "arxiv_id": document.get("arxiv_id"),
            "filename": document.get("filename"),
            "publication_year": document.get(
                "publication_year"
            ),
            "source": document.get("source"),
            "source_url": document.get("source_url"),
            "paper_url": document.get("paper_url"),
            "pdf_url": document.get("pdf_url"),
        }

        if tx is not None:
            record = tx.run(
                query,
                **parameters
            ).single()
        else:
            with self.db.driver.session(
                database=self.db.database
            ) as session:
                record = session.run(
                    query,
                    **parameters
                ).single()

        if record is None:
            raise RuntimeError(
                "Neo4j failed to create/update Paper node."
            )

        if record["id"] != document_id:
            raise RuntimeError(
                "Neo4j returned an unexpected Paper ID."
            )

        return record["id"]

    def insert_sections(self, document, tx=None):

        document_id = document["document_id"]
        chunks = document["chunks"]

        sections = {}

        for chunk in chunks:
            section_name = chunk.get("section")

            if not section_name:
                continue

            sections[section_name] = chunk.get(
                "section_level"
            )

        query = """
        MATCH (p:Paper {id: $document_id})

        MERGE (s:Section {id: $section_id})

        SET
            s.name = $section_name,
            s.level = $level

        MERGE (p)-[:HAS_SECTION]->(s)

        RETURN
            p.id AS paper_id,
            s.id AS section_id
        """

        def insert_with_transaction(transaction):
            created = 0

            for section_name, level in sections.items():

                section_id = (
                    f"{document_id}:section:{section_name}"
                )

                record = transaction.run(
                    query,
                    document_id=document_id,
                    section_id=section_id,
                    section_name=section_name,
                    level=level,
                ).single()

                if record is None:
                    raise RuntimeError(
                        f"Failed to create/update section: "
                        f"{section_name}"
                    )

                if record["paper_id"] != document_id:
                    raise RuntimeError(
                        f"Section linked to wrong Paper: "
                        f"{section_name}"
                    )

                created += 1

            return created

        if tx is not None:
            count = insert_with_transaction(tx)
        else:
            with self.db.driver.session(
                database=self.db.database
            ) as session:
                count = session.execute_write(
                    insert_with_transaction
                )

        print(
            f"Sections created/updated: {count}"
        )

        return count

    def insert_chunks(self, document, tx=None):

        document_id = document["document_id"]
        chunks = document["chunks"]

        chunk_query = """
        MATCH (p:Paper {id: $document_id})

        MERGE (c:Chunk {id: $chunk_id})

        SET
            c.number = $chunk_number,
            c.text = $text,
            c.document_id = $document_id,
            c.section = $section,
            c.section_level = $section_level,
            c.title = $title,
            c.doi = $doi,
            c.publication_year = $publication_year,
            c.source = $source,
            c.source_url = $source_url,
            c.openalex_id = $openalex_id,
            c.arxiv_id = $arxiv_id,
            c.paper_url = $paper_url,
            c.pdf_url = $pdf_url

        MERGE (p)-[:HAS_CHUNK]->(c)

        RETURN
            p.id AS paper_id,
            c.id AS chunk_id
        """

        section_query = """
        MATCH (c:Chunk {id: $chunk_id})
        MATCH (s:Section {id: $section_id})

        MERGE (c)-[:BELONGS_TO]->(s)

        RETURN
            c.id AS chunk_id,
            s.id AS section_id
        """

        def insert_with_transaction(transaction):

            for chunk in chunks:

                record = transaction.run(
                    chunk_query,
                    document_id=document_id,
                    chunk_id=chunk["chunk_id"],
                    chunk_number=chunk["chunk_number"],
                    text=chunk["text"],
                    section=chunk.get("section"),
                    section_level=chunk.get(
                        "section_level"
                    ),
                    title=chunk.get("title"),
                    doi=chunk.get("doi"),
                    publication_year=chunk.get(
                        "publication_year"
                    ),
                    source=chunk.get("source"),
                    source_url=chunk.get(
                        "source_url"
                    ),
                    openalex_id=chunk.get(
                        "openalex_id"
                    ),
                    arxiv_id=chunk.get(
                        "arxiv_id"
                    ),
                    paper_url=chunk.get(
                        "paper_url"
                    ),
                    pdf_url=chunk.get(
                        "pdf_url"
                    ),
                ).single()

                if record is None:
                    raise RuntimeError(
                        f"Failed to create/update chunk: "
                        f"{chunk['chunk_id']}"
                    )

                if record["paper_id"] != document_id:
                    raise RuntimeError(
                        f"Chunk linked to wrong Paper: "
                        f"{chunk['chunk_id']}"
                    )

                if record["chunk_id"] != chunk["chunk_id"]:
                    raise RuntimeError(
                        f"Wrong Chunk ID returned: "
                        f"{chunk['chunk_id']}"
                    )

                section_name = chunk.get("section")

                if section_name:

                    section_id = (
                        f"{document_id}:section:"
                        f"{section_name}"
                    )

                    section_record = transaction.run(
                        section_query,
                        chunk_id=chunk["chunk_id"],
                        section_id=section_id,
                    ).single()

                    if section_record is None:
                        raise RuntimeError(
                            f"Failed to link chunk to section: "
                            f"{chunk['chunk_id']}"
                        )

            verification = transaction.run(
                """
                MATCH (p:Paper {id: $document_id})
                OPTIONAL MATCH (p)-[:HAS_CHUNK]->(c:Chunk)
                RETURN count(c) AS chunk_count
                """,
                document_id=document_id,
            ).single()

            if verification is None:
                raise RuntimeError(
                    "Could not verify Paper/Chunk relationships."
                )

            if verification["chunk_count"] != len(chunks):
                raise RuntimeError(
                    "Neo4j relationship verification failed. "
                    f"Expected {len(chunks)} chunks, "
                    f"found {verification['chunk_count']}."
                )

            return verification["chunk_count"]

        if tx is not None:
            count = insert_with_transaction(tx)
        else:
            with self.db.driver.session(
                database=self.db.database
            ) as session:
                count = session.execute_write(
                    insert_with_transaction
                )

        print(
            f"Chunks created/updated: {count}"
        )

        return count

    def _ingest_transaction(self, tx, document):

        document_id = document["document_id"]

        self.insert_paper(
            document,
            tx=tx
        )

        self.insert_sections(
            document,
            tx=tx
        )

        self.insert_chunks(
            document,
            tx=tx
        )

        final_check = tx.run(
            """
            MATCH (p:Paper {id: $document_id})
            OPTIONAL MATCH (p)-[:HAS_SECTION]->(s:Section)
            WITH p, count(s) AS section_count
            OPTIONAL MATCH (p)-[:HAS_CHUNK]->(c:Chunk)
            RETURN
                p.id AS paper_id,
                section_count,
                count(c) AS chunk_count
            """,
            document_id=document_id,
        ).single()

        if final_check is None:
            raise RuntimeError(
                "Final Neo4j graph verification failed."
            )

        if final_check["paper_id"] != document_id:
            raise RuntimeError(
                "Final Paper identity verification failed."
            )

        if final_check["chunk_count"] != len(
            document["chunks"]
        ):
            raise RuntimeError(
                "Final chunk relationship verification failed. "
                f"Expected {len(document['chunks'])}, "
                f"found {final_check['chunk_count']}."
            )

        return dict(final_check)

    def run(self):

        document = self.load_document()

        document_id = self.validate_chunks(
            document
        )

        print(
            f"Loaded document: {document_id}"
        )

        print(
            f"Loaded chunks: "
            f"{len(document['chunks'])}"
        )

        with self.db.driver.session(
            database=self.db.database
        ) as session:

            result = session.execute_write(
                self._ingest_transaction,
                document
            )

        print(
            f"Paper node created/updated."
        )

        print(
            f"Sections created/updated: "
            f"{result['section_count']}"
        )

        print(
            f"Chunks created/updated: "
            f"{result['chunk_count']}"
        )

        print(
            "Graph ingestion completed."
        )


def main():

    if len(sys.argv) != 2:

        print(
            "Usage:\n"
            "python -m backend.graph.ingest_graph "
            "<processed_document.json>"
        )

        sys.exit(1)

    ingestor = PaperGraphIngestor(
        sys.argv[1]
    )

    try:
        ingestor.run()
    finally:
        ingestor.db.close()


if __name__ == "__main__":
    main()