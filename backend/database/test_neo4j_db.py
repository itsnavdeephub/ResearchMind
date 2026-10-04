from backend.database.neo4j_db import (
    Neo4jDatabase
)


if __name__ == "__main__":

    db = Neo4jDatabase()

    try:

        db.verify_connection()

    finally:

        db.close()