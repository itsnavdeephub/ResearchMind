from backend.database.neo4j_db import (
    Neo4jDatabase
)

from backend.external.paper_identity import (
    PaperIdentity
)


class PaperRegistry:

    def __init__(self):

        self.db = Neo4jDatabase()

    def exists(
            self,
            paper
    ):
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
                            'https://doi.org/',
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

                return True

            return False

    def close(self):

        self.db.close()