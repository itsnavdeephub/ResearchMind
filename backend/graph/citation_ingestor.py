import json
from pathlib import Path

from backend.database.neo4j_db import Neo4jDatabase

from backend.graph.reference_parser import (
    ReferenceParser
)

from backend.external.paper_identity import (
    normalize_doi
)


class CitationIngestor:
    """
    Ingest parsed paper references into Neo4j.

    Input:
        A canonical *_embeddings.json file containing
        document chunks.

    Output:

        (Paper)-[:CITES]->(Paper)

    Reference paper identity priority:

        DOI
        ↓
        local source-paper + reference number fallback
    """

    def __init__(
        self,
        embeddings_file=None
    ):
        self.db = Neo4jDatabase()

        self.embeddings_file = (
            Path(embeddings_file)
            if embeddings_file
            else None
        )

    # ==========================================================
    # LOAD CHUNKS
    # ==========================================================

    def load_chunks(
        self,
        embeddings_file=None
    ):
        """
        Load canonical chunks from the supplied JSON file.
        """

        file_path = (
            Path(embeddings_file)
            if embeddings_file
            else self.embeddings_file
        )

        if file_path is None:
            raise ValueError(
                "No embeddings file supplied. "
                "Pass embeddings_file explicitly."
            )

        if not file_path.exists():
            raise FileNotFoundError(
                f"Embeddings file not found: "
                f"{file_path}"
            )

        with file_path.open(
            "r",
            encoding="utf-8"
        ) as file:

            chunks = json.load(file)

        if not isinstance(
            chunks,
            list
        ):
            raise ValueError(
                "Embeddings file must contain "
                "a list of chunks."
            )

        return chunks

    # ==========================================================
    # VALIDATE DOCUMENT
    # ==========================================================

    @staticmethod
    def validate_chunks(
        chunks
    ):
        """
        Validate that all chunks belong to one canonical
        document and have valid identities.
        """

        if not chunks:
            raise ValueError(
                "No chunks found."
            )

        document_ids = {
            chunk.get(
                "document_id"
            )
            for chunk in chunks
        }

        if len(document_ids) != 1:
            raise ValueError(
                "All chunks must belong to exactly "
                "one document."
            )

        document_id = next(
            iter(document_ids)
        )

        if not document_id:
            raise ValueError(
                "Chunks are missing document_id."
            )

        return document_id

    # ==========================================================
    # REFERENCE TEXT
    # ==========================================================

    def get_reference_text(
        self,
        chunks
    ):
        """
        Extract text from the References section.
        """

        reference_chunks = [
            chunk
            for chunk in chunks
            if chunk.get(
                "section",
                ""
            ).strip().lower()
            == "references"
        ]

        return " ".join(
            chunk.get(
                "text",
                ""
            )
            for chunk in reference_chunks
        )

    # ==========================================================
    # REFERENCE ID
    # ==========================================================

    @staticmethod
    def build_reference_id(
        document_id,
        reference
    ):
        """
        Build a deterministic reference-paper ID.

        DOI is preferred because it identifies the cited
        paper independently of the source paper.

        Without DOI, the reference number is scoped to
        the citing document.
        """

        raw_doi = reference.get(
            "doi"
        )

        normalized_doi = normalize_doi(
            raw_doi
        )

        if normalized_doi:

            return (
                "doi:"
                + normalized_doi
            )

        reference_number = reference.get(
            "reference_number"
        )

        if reference_number is None:
            raise ValueError(
                "Reference is missing "
                "'reference_number'."
            )

        return (
            f"{document_id}:"
            f"reference:"
            f"{reference_number}"
        )

    # ==========================================================
    # CREATE CITATION
    # ==========================================================

    def create_citation(
        self,
        document_id,
        reference
    ):
        """
        Create/update the cited Paper node and the CITES
        relationship.
        """

        reference_id = (
            self.build_reference_id(
                document_id,
                reference
            )
        )

        normalized_doi = normalize_doi(
            reference.get(
                "doi"
            )
        )

        reference_number = reference.get(
            "reference_number"
        )

        title = (
            reference.get(
                "title"
            )
            or ""
        )

        query = """
        MATCH (p:Paper {
            id: $document_id
        })

        MERGE (r:Paper {
            id: $reference_id
        })

        SET
            r.title = $title,
            r.doi = $doi,
            r.reference_number = $reference_number,
            r.external = true

        MERGE (p)-[rel:CITES {
            reference_number:
                $reference_number
        }]->(r)

        RETURN r.id AS reference_id
        """

        with self.db.driver.session(
            database=self.db.database
        ) as session:

            session.run(
                query,
                document_id=document_id,
                reference_id=reference_id,
                title=title,
                doi=normalized_doi,
                reference_number=reference_number
            )

        return reference_id

    # ==========================================================
    # RUN
    # ==========================================================

    def run(
        self,
        embeddings_file=None
    ):
        """
        Execute:

            chunks
              ↓
            References section
              ↓
            ReferenceParser
              ↓
            Neo4j CITES relationships
        """

        chunks = self.load_chunks(
            embeddings_file
        )

        document_id = (
            self.validate_chunks(
                chunks
            )
        )

        print(
            f"Document ID: {document_id}"
        )

        reference_text = (
            self.get_reference_text(
                chunks
            )
        )

        if not reference_text.strip():

            print(
                "No References section found."
            )

            return 0

        references = (
            ReferenceParser.parse(
                reference_text
            )
        )

        print(
            f"References parsed: "
            f"{len(references)}"
        )

        created = 0

        for reference in references:

            self.create_citation(
                document_id,
                reference
            )

            created += 1

        print(
            f"Citation relationships processed: "
            f"{created}"
        )

        print(
            "Citation graph created."
        )

        return created

    # ==========================================================
    # CLOSE
    # ==========================================================

    def close(self):
        self.db.close()


if __name__ == "__main__":

    import sys

    if len(sys.argv) != 2:

        print(
            "Usage:"
        )

        print(
            "python -m backend.graph.citation_ingestor "
            "<embeddings_file>"
        )

        raise SystemExit(1)

    embeddings_file = sys.argv[1]

    ingestor = CitationIngestor(
        embeddings_file
    )

    try:

        ingestor.run()

    finally:

        ingestor.close()