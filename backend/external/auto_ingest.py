from backend.external.discovery import (
    PaperDiscovery
)

from backend.external.paper_registry import (
    PaperRegistry
)

from backend.external.pdf_downloader import (
    PDFDownloader
)

from backend.ingestion.pipeline import (
    process_document
)


class AutomaticIngestion:

    def __init__(self):

        self.discovery = (
            PaperDiscovery()
        )

        self.registry = (
            PaperRegistry()
        )

        self.downloader = (
            PDFDownloader()
        )

    def run(
        self,
        query: str,
        max_results: int = 10
    ):

        print(
            "\n================================"
        )

        print(
            "      AUTOMATIC INGESTION"
        )

        print(
            "================================"
        )

        # -----------------------------
        # Discovery
        # -----------------------------

        papers = (
            self.discovery.search(
                query=query,
                per_query=max_results
            )
        )

        print(
            f"\nDiscovered: "
            f"{len(papers)} papers"
        )

        processed = 0
        skipped = 0
        no_pdf = 0

        # -----------------------------
        # Process candidates
        # -----------------------------

        for paper in papers:

            title = paper.get(
                "title"
            )

            print(
                "\n--------------------------------"
            )

            print(
                "Paper:",
                title
            )

            # -------------------------
            # Deduplication
            # -------------------------

            if self.registry.exists(
                paper
            ):

                print(
                    "Already in database."
                )

                skipped += 1

                continue

            # -------------------------
            # PDF check
            # -------------------------

            if not paper.get(
                "pdf_url"
            ):

                print(
                    "No accessible PDF."
                )

                no_pdf += 1

                continue

            # -------------------------
            # Download
            # -------------------------

            pdf_path = (
                self.downloader.download(
                    paper
                )
            )

            if not pdf_path:

                no_pdf += 1

                continue

            # -------------------------
            # MinerU pipeline
            # -------------------------

            print(
                "\nSending PDF to MinerU..."
            )

            try:

                document = (
                    process_document(
                        pdf_path
                    )
                )

                print(
                    "MinerU processing complete."
                )

                processed += 1

            except Exception as e:

                print(
                    "\nMinerU failed:"
                )

                print(
                    str(e)
                )

        print(
            "\n================================"
        )

        print(
            "       INGESTION SUMMARY"
        )

        print(
            "================================"
        )

        print(
            "Processed:",
            processed
        )

        print(
            "Already existed:",
            skipped
        )

        print(
            "No PDF:",
            no_pdf
        )

    def close(self):

        self.registry.close()


if __name__ == "__main__":

    ingestion = (
        AutomaticIngestion()
    )

    try:

        ingestion.run(
            query=(
                "quantum machine learning "
                "diabetic retinopathy"
            ),
            max_results=5
        )

    finally:

        ingestion.close()