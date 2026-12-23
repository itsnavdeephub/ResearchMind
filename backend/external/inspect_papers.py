from backend.database.neo4j_db import Neo4jDatabase


if __name__ == "__main__":

    db = Neo4jDatabase()

    query = """
    MATCH (p:Paper)
    RETURN
        p.id AS id,
        p.title AS title,
        p.doi AS doi,
        p.publication_year AS year,
        p.arxiv_id AS arxiv_id,
        p.openalex_id AS openalex_id
    ORDER BY p.title
    """

    with db.driver.session(
        database=db.database
    ) as session:

        records = session.run(query)

        print("\n================================")
        print("       REAL NEO4J PAPERS")
        print("================================")

        count = 0

        for record in records:

            count += 1

            print(
                f"\n========== PAPER {count} =========="
            )

            print("ID:", record["id"])
            print("Title:", record["title"])
            print("DOI:", record["doi"])
            print("Year:", record["year"])
            print("arXiv:", record["arxiv_id"])
            print("OpenAlex:", record["openalex_id"])

        print(
            f"\nTotal Paper nodes: {count}"
        )

    db.close()