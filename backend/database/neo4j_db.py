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
                "NEO4J_PASSWORD is not set "
                "in .env"
            )

        self.driver = (
            GraphDatabase.driver(
                self.uri,
                auth=(
                    self.username,
                    self.password
                )
            )
        )

    def verify_connection(self):

        self.driver.verify_connectivity()

        print(
            "Neo4j connection successful."
        )

    def close(self):

        self.driver.close()