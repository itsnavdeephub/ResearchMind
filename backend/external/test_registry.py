from backend.external.paper_registry import (
    PaperRegistry
)


if __name__ == "__main__":

    registry = PaperRegistry()

    test_paper = {

        "title":
            "Quantum mechanics in drug design: "
            "Progress, challenges, and future frontiers",

        "doi":
            "10.1080/19420889.2025.2603140",

        "publication_year":
            2026
    }

    exists = registry.exists(
        test_paper
    )

    print(
        "\n================================"
    )

    print(
        "       PAPER REGISTRY"
    )

    print(
        "================================"
    )

    print(
        "\nPaper already exists:",
        exists
    )

    registry.close()