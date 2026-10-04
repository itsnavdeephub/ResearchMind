from backend.retrieval.reranker import (
    BGEReranker
)


if __name__ == "__main__":

    query = (
        "What are the major challenges "
        "of quantum mechanics in drug design?"
    )

    documents = [

        """
        Quantum mechanics has become important
        in computational drug discovery, but
        computational cost, scalability and
        applicability remain major challenges.
        """,

        """
        Quantum mechanics can describe molecular
        electronic structure and chemical interactions
        with high accuracy.
        """,

        """
        Machine learning models can accelerate
        molecular property prediction and drug
        discovery workflows.
        """,

        """
        Regulatory frameworks and computational
        sustainability remain important challenges
        for quantum mechanical methods.
        """
    ]

    print(
        "\n================================"
    )

    print(
        "       BGE RERANKER TEST"
    )

    print(
        "================================"
    )

    print(
        "\nQuery:"
    )

    print(
        query
    )

    reranker = BGEReranker()

    scores = reranker.score_pairs(
        query=query,
        documents=documents
    )

    for i, score in enumerate(
        scores,
        start=1
    ):

        print(
            f"\nDocument {i}"
        )

        print(
            "Score:",
            round(score, 4)
        )

        print(
            documents[i - 1].strip()
        )