from backend.external.discovery import (
    PaperDiscovery
)


if __name__ == "__main__":

    query = (
        "hybrid quantum classical neural "
        "network classification diabetic "
        "retinopathy"
    )

    discovery = PaperDiscovery()

    results = discovery.search(
        query=query,
        per_query=10
    )

    print(
        "\n================================"
    )

    print(
        "       FINAL DISCOVERY"
    )

    print(
        "================================"
    )

    print(
        f"\nUnique papers found: "
        f"{len(results)}"
    )

    for i, paper in enumerate(
        results,
        start=1
    ):

        print(
            f"\n========== PAPER {i} =========="
        )

        print(
            "Title:",
            paper["title"]
        )

        print(
            "Year:",
            paper["publication_year"]
        )

        print(
            "DOI:",
            paper["doi"]
        )

        print(
            "Open access:",
            paper["is_open_access"]
        )

        print(
            "PDF:",
            paper["pdf_url"]
        )