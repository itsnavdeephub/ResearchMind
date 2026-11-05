import os

from dotenv import load_dotenv
from neo4j import GraphDatabase


load_dotenv()


class Neo4jDatabase:

    def __init__(self):
        self.uri = os.getenv(
            "NEO4J_URI",
            "bolt://localhost:7687"
        )

        self.username = os.getenv(
            "NEO4J_USERNAME",
            "neo4j"
        )

        self.password = os.getenv(
            "NEO4J_PASSWORD"
        )

        self.database = os.getenv(
            "NEO4J_DATABASE",
            "researchmind"
        )

        if not self.password:
            raise ValueError(
                "NEO4J_PASSWORD is not set in .env"
            )

        self.driver = GraphDatabase.driver(
            self.uri,
            auth=(
                self.username,
                self.password
            ),
            connection_timeout=2.0,
            max_transaction_retry_time=2.0,
        )

    def verify_connection(self):
        self.driver.verify_connectivity()

        with self.driver.session(
            database=self.database
        ) as session:
            result = session.run(
                "RETURN 1 AS connected"
            )

            record = result.single()

            if record is None:
                raise RuntimeError(
                    "Neo4j connection test returned no result."
                )

            if record["connected"] != 1:
                raise RuntimeError(
                    "Neo4j connection test failed."
                )

        print("Neo4j connection successful.")
        print(f"Neo4j database configured: {self.database}")

    def close(self):
        if hasattr(self, "driver") and self.driver:
            try:
                self.driver.close()
            except Exception:
                pass
            self.driver = None