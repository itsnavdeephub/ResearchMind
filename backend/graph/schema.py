from backend.database.neo4j_db import (
    Neo4jDatabase
)


class GraphSchema:

    def __init__(self):

        self.db = Neo4jDatabase()

    def create_constraints(self):

        queries = [

            """
            CREATE CONSTRAINT paper_id_unique
            IF NOT EXISTS
            FOR (p:Paper)
            REQUIRE p.id IS UNIQUE
            """,

            """
            CREATE CONSTRAINT author_id_unique
            IF NOT EXISTS
            FOR (a:Author)
            REQUIRE a.id IS UNIQUE
            """,

            """
            CREATE CONSTRAINT section_id_unique
            IF NOT EXISTS
            FOR (s:Section)
            REQUIRE s.id IS UNIQUE
            """,

            """
            CREATE CONSTRAINT chunk_id_unique
            IF NOT EXISTS
            FOR (c:Chunk)
            REQUIRE c.id IS UNIQUE
            """
        ]

        with self.db.driver.session(
            database=self.db.database
        ) as session:

            for query in queries:

                session.run(query)

        print(
            "Neo4j constraints created."
        )


if __name__ == "__main__":

    schema = GraphSchema()

    try:

        schema.create_constraints()

    finally:

        schema.db.close()