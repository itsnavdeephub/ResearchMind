from __future__ import annotations

from backend.database.neo4j_db import Neo4jDatabase
from backend.external.paper_identity import PaperIdentity

# Neo4j errors — imported lazily so the module loads even without the driver.
try:
    from neo4j.exceptions import Neo4jError, ServiceUnavailable, SessionExpired
    _NEO4J_ERRORS = (Neo4jError, ServiceUnavailable, SessionExpired)
except ImportError:  # pragma: no cover
    _NEO4J_ERRORS = (Exception,)


class PaperRegistry:

    # Set to True when Neo4j is confirmed unreachable so we stop trying.
    _neo4j_unavailable: bool = False

    def __init__(self):
        try:
            self.db = Neo4jDatabase()
        except Exception as exc:
            print(f"[PaperRegistry] Neo4j init failed (will skip graph checks): {exc}")
            self.db = None
            PaperRegistry._neo4j_unavailable = True

    def get_existing_paper(
            self,
            paper
    ):
        # Skip Neo4j query if the database is known to be unavailable.
        if PaperRegistry._neo4j_unavailable or self.db is None:
            return None

        doi = PaperIdentity.normalize_doi(
            paper.get("doi")
        )

        arxiv_id = PaperIdentity.normalize_arxiv_id(
            paper.get("arxiv_id")
        )

        openalex_id = paper.get(
            "openalex_id"
        )

        title = PaperIdentity.normalize_title(
            paper.get("title")
        )

        year = paper.get(
            "publication_year"
        )

        query = """

        MATCH (p:Paper)

        WHERE

            (
                $doi IS NOT NULL
                AND p.doi IS NOT NULL
                AND toLower(
                    replace(
                        replace(
                            replace(
                                p.doi,
                                'https://doi.org/',
                                ''
                            ),
                            'http://doi.org/',
                            ''
                        ),
                        'doi:',
                        ''
                    )
                ) = $doi
            )

            OR

            (
                $arxiv_id IS NOT NULL
                AND p.arxiv_id IS NOT NULL
                AND p.arxiv_id = $arxiv_id
            )

            OR

            (
                $openalex_id IS NOT NULL
                AND p.openalex_id IS NOT NULL
                AND p.openalex_id = $openalex_id
            )

            OR

            (
                $title <> ''
                AND p.title IS NOT NULL
                AND toLower(p.title) = $title
                AND (
                    $year IS NULL
                    OR p.publication_year = $year
                )
            )

        RETURN
            p.id AS id,
            p.title AS title,
            p.doi AS doi

        LIMIT 1

        """

        try:
            with self.db.driver.session(
                    database=self.db.database
            ) as session:
                record = session.run(
                    query,
                    doi=doi,
                    arxiv_id=arxiv_id,
                    openalex_id=openalex_id,
                    title=title,
                    year=year
                ).single()

                if record:
                    print(
                        "\nExisting paper found:"
                    )

                    print(
                        "Title:",
                        record["title"]
                    )

                    print(
                        "DOI:",
                        record["doi"]
                    )

                    return {
                        "document_id": record["id"],
                        "title": record["title"],
                        "doi": record["doi"]
                    }

                return None

        except _NEO4J_ERRORS as exc:
            # Mark Neo4j as unavailable so subsequent calls are skipped.
            print(
                f"[PaperRegistry] Neo4j unreachable — skipping registry check: {exc}"
            )
            PaperRegistry._neo4j_unavailable = True
            return None

        except Exception as exc:
            # Unexpected error — log and continue rather than crashing the pipeline.
            print(
                f"[PaperRegistry] Unexpected error during registry check: {exc}"
            )
            return None

    def exists(self, paper) -> bool:
        return self.get_existing_paper(paper) is not None

    def close(self):
        if self.db is not None:
            try:
                self.db.close()
            except Exception as exc:
                print(f"[PaperRegistry] Error closing Neo4j driver: {exc}")
            finally:
                self.db = None