from backend.external.discovery import (
    PaperDiscovery
)

from backend.external.pdf_downloader import (
    PDFDownloader
)


if __name__ == "__main__":

    query = (
        "quantum machine learning "
        "diabetic retinopathy"
    )

    discovery = PaperDiscovery()

    papers = discovery.search(
        query=query,
        per_query=5
    )

    print(
        "\n================================"
    )

    print(
        "       PDF AVAILABILITY"
    )

    print(
        "================================"
    )

    for i, paper in enumerate(
        papers,
        start=1
    ):

        print(
            f"\n========== PAPER {i} =========="
        )

        print(
            "Title:",
            paper.get(
                "title"
            )
        )

        print(
            "Open access:",
            paper.get(
                "is_open_access"
            )
        )

        print(
            "PDF URL:",
            paper.get(
                "pdf_url"
            )
        )

    # ---------------------------------
    # Download first accessible PDF
    # ---------------------------------

    downloader = PDFDownloader()

    for paper in papers:

        if not paper.get(
            "pdf_url"
        ):

            continue

        path = downloader.download(
            paper
        )

        if path:

            print(
                "\nSuccessfully downloaded:"
            )

            print(
                path
            )

            break

    else:

        print(
            "\nNo accessible PDF "
            "was found in the results."
        )