from backend.external.arxiv_client import (
    ArxivClient
)


if __name__ == "__main__":

    client = ArxivClient()

    results = client.search(
        query=(
            "quantum machine learning "
            "drug discovery"
        ),
        max_results=10
    )

    print(
        "\n================================"
    )

    print(
        "         arXiv RESULTS"
    )

    print(
        "================================"
    )

    print(
        f"\nFound: {len(results)} papers"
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
            "arXiv ID:",
            paper["arxiv_id"]
        )

        print(
            "Published:",
            paper["published"]
        )

        print(
            "PDF:",
            paper["pdf_url"]
        )