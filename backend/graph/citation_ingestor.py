import json
from pathlib import Path

from backend.database.neo4j_db import (
    Neo4jDatabase
)

from backend.graph.reference_parser import (
    ReferenceParser
)


EMBEDDINGS_FILE = Path(
    "data/embeddings/"
    "b9740e63-392c-490a-9498-6e9ece9144d4"
    "_embeddings.json"
)


class CitationIngestor:

    def __init__(self):

        self.db = Neo4jDatabase()

    def load_chunks(self):

        with open(
            EMBEDDINGS_FILE,
            "r",
            encoding="utf-8"
        ) as f:

            return json.load(f)

    def get_reference_text(
        self,
        chunks
    ):

        reference_chunks = [

            chunk

            for chunk in chunks

            if chunk.get(
                "section",
                ""
            ).lower() == "references"

        ]

        return " ".join(
            chunk.get(
                "text",
                ""
            )

            for chunk in reference_chunks
        )

    def create_citation(
        self,
        document_id,
        reference
    ):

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
            r.reference_number =
                $reference_number,
            r.external = true

        MERGE (p)-[:CITES {
            reference_number:
                $reference_number
        }]->(r)

        """

        # DOI gives us a stable ID.
        # If DOI doesn't exist, use
        # current paper + reference number.

        if reference["doi"]:

            reference_id = (
                "doi:"
                + reference["doi"].lower()
            )

        else:

            reference_id = (
                f"{document_id}:"
                f"reference:"
                f"{reference['reference_number']}"
            )

        with self.db.driver.session(
            database=self.db.database
        ) as session:

            session.run(
                query,
                document_id=document_id,
                reference_id=reference_id,
                title=reference["title"],
                doi=reference["doi"],
                reference_number=
                    reference[
                        "reference_number"
                    ]
            )

    def run(self):

        chunks = self.load_chunks()

        if not chunks:

            raise ValueError(
                "No chunks found."
            )

        document_id = (
            chunks[0][
                "document_id"
            ]
        )

        reference_text = (
            self.get_reference_text(
                chunks
            )
        )

        references = (
            ReferenceParser.parse(
                reference_text
            )
        )

        print(
            f"References parsed: "
            f"{len(references)}"
        )

        for reference in references:

            self.create_citation(
                document_id,
                reference
            )

        print(
            "Citation graph created."
        )

    def close(self):

        self.db.close()


if __name__ == "__main__":

    ingestor = CitationIngestor()

    try:

        ingestor.run()

    finally:

        ingestor.close()