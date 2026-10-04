from backend.database.neo4j_db import Neo4jDatabase


def main():
    db = Neo4jDatabase()

    try:
        db.verify_connection()

        with db.driver.session(
            database=db.database
        ) as session:
            result = session.run(
                "RETURN 1 AS test"
            )

            record = result.single()

            print("\nDATABASE CHECK:")
            print(dict(record))

    finally:
        db.close()


if __name__ == "__main__":
    main()