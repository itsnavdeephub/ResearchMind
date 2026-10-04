from backend.external.discovery import (
    PaperDiscovery
)

from backend.external.paper_registry import (
    PaperRegistry
)


if __name__ == "__main__":

    query = (
        "quantum machine learning "
        "diabetic retinopathy"
    )

    print(
        "\n================================"
    )

    print(
        "     REAL DATABASE TEST"
    )

    print(
        "================================"
    )

    # ---------------------------------
    # 1. Discover real papers
    # ---------------------------------

    discovery = PaperDiscovery()

    papers = discovery.search(
        query=query,
        per_query=5
    )

    print(
        f"\nDiscovered papers: "
        f"{len(papers)}"
    )

    # ---------------------------------
    # 2. Check actual Neo4j
    # ---------------------------------

    registry = PaperRegistry()

    existing = []
    new = []

    for paper in papers:

        exists = registry.exists(
            paper
        )

        if exists:

            existing.append(
                paper
            )

        else:

            new.append(
                paper
            )

    # ---------------------------------
    # 3. Results
    # ---------------------------------

    print(
        "\n================================"
    )

    print(
        "       DATABASE CHECK"
    )

    print(
        "================================"
    )

    print(
        "\nAlready in Neo4j:",
        len(existing)
    )

    print(
        "Not in Neo4j:",
        len(new)
    )

    print(
        "\n========== EXISTING =========="
    )

    for paper in existing:

        print(
            "\nTitle:",
            paper["title"]
        )

        print(
            "DOI:",
            paper["doi"]
        )

    print(
        "\n========== NEW =========="
    )

    for paper in new:

        print(
            "\nTitle:",
            paper["title"]
        )

        print(
            "DOI:",
            paper["doi"]
        )

        print(
            "OpenAlex:",
            paper["openalex_id"]
        )

        print(
            "arXiv:",
            paper["arxiv_id"]
        )

    registry.close()