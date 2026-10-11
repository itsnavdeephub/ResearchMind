
import argparse
from pathlib import Path

from backend.database.qdrant_db import QdrantDatabase
from backend.external.discovery import PaperDiscovery
from backend.external.paper_registry import PaperRegistry
from backend.external.pdf_downloader import PDFDownloader
from backend.graph.ingest_graph import PaperGraphIngestor
from backend.ingestion.pipeline import process_document
from backend.retrieval.embed_documents import DocumentEmbedder


class AutomaticIngestion:

    def __init__(self):
        self.discovery = PaperDiscovery()
        self.registry = PaperRegistry()
        self.downloader = PDFDownloader()
        self.embedder = None
        self.qdrant = QdrantDatabase()

    def run(
        self,
        query: str,
        max_results: int = 25,
        max_to_ingest: int = 10,
        include_related: bool = False,
    ):
        query = query.strip()

        if not query:
            raise ValueError("Research query cannot be empty.")

        if not 1 <= max_results <= 100:
            raise ValueError("max_results must be between 1 and 100.")

        if max_to_ingest < 0:
            raise ValueError("max_to_ingest cannot be negative.")

        print("\n================================")
        print("      AUTOMATIC INGESTION")
        print("================================")
        print("Research query:", query)

        # Discover direct and related papers.
        papers = self.discovery.search(
            query=query,
            per_query=max_results,
        )

        direct_papers = [
            paper for paper in papers
            if paper.get("relevance") == "direct"
        ]

        related_papers = [
            paper for paper in papers
            if paper.get("relevance") == "related"
        ]

        print("\nDirectly relevant:", len(direct_papers))
        print("Related background:", len(related_papers))

        selected_papers = direct_papers

        # Offer related papers if no direct matches exist.
        if include_related:
            selected_papers = direct_papers + related_papers

        elif not direct_papers and related_papers:
            print("\nNo directly relevant papers were found.")
            print("Related papers are available for review.")

            try:
                answer = input(
                    "Ingest related papers instead? [y/N]: "
                ).strip().lower()
            except EOFError:
                answer = "n"

            if answer in ("y", "yes"):
                selected_papers = related_papers
            else:
                print("Related papers were not selected.")

        # Sort by relevance score when available.
        selected_papers.sort(
            key=lambda paper: paper.get("relevance_score", 0.0),
            reverse=True,
        )

        selected_papers = selected_papers[:max_to_ingest]

        print(
            "\nPapers selected for ingestion:",
            len(selected_papers),
        )

        processed = 0
        skipped = 0
        no_pdf = 0
        failed = 0

        for paper in selected_papers:
            title = paper.get("title", "Unknown title")

            print("\n--------------------------------")
            print("Paper:", title)

            graph_ingestor = None

            try:
                # 1. Avoid duplicate ingestion.
                if self.registry.exists(paper):
                    print("Paper already exists in registry.")
                    skipped += 1
                    continue

                # 2. Check PDF availability.
                if not paper.get("pdf_url"):
                    print("No accessible PDF URL.")
                    no_pdf += 1
                    continue

                # 3. Download the PDF.
                pdf_path = self.downloader.download(paper)

                if not pdf_path:
                    print("PDF download failed.")
                    no_pdf += 1
                    continue

                # 4. Parse the PDF with MinerU.
                print("\nSending PDF to MinerU...")

                document = process_document(
                    pdf_path,
                    paper_metadata=paper,
                )

                document_id = document["document_id"]

                if not document.get("chunks"):
                    raise ValueError(
                        "Processed document contains no chunks."
                    )

                print("Document processed:", document_id)

                # 5. Generate embeddings.
                if self.embedder is None:
                    self.embedder = DocumentEmbedder()

                embeddings_path = (
                    Path("data/embeddings")
                    / f"{document_id}_embeddings.json"
                )

                embeddings_path.parent.mkdir(
                    parents=True,
                    exist_ok=True,
                )

                embedded_chunks = self.embedder.embed_and_save(
                    document,
                    embeddings_path,
                )

                print(
                    "Embeddings generated:",
                    len(embedded_chunks),
                )

                # 6. Index chunks in Qdrant.
                self.qdrant.insert_chunks(embedded_chunks)

                print("Qdrant indexing complete.")

                # 7. Index the paper in Neo4j.
                processed_path = (
                    Path("data/processed")
                    / f"{document_id}.json"
                )

                graph_ingestor = PaperGraphIngestor(
                    str(processed_path)
                )

                try:
                    graph_ingestor.run()
                finally:
                    graph_ingestor.db.close()
                    graph_ingestor = None

                print("Neo4j indexing complete.")

                processed += 1

            except Exception as exc:
                failed += 1

                print("\nIngestion failed for:", title)
                print("Error:", exc)
                print(
                    "Some stages may already have completed. "
                    "Check your indexes before retrying."
                )

            finally:
                if graph_ingestor is not None:
                    graph_ingestor.db.close()

        print("\n================================")
        print("       INGESTION SUMMARY")
        print("================================")
        print("Fully processed:", processed)
        print("Already existed:", skipped)
        print("No PDF / download failed:", no_pdf)
        print("Failed:", failed)
        print("Qdrant points:", self.qdrant.count())

    def close(self):
        try:
            self.registry.close()
        finally:
            if self.qdrant is not None:
                self.qdrant.close()
                self.qdrant = None


def main():
    parser = argparse.ArgumentParser(
        description="Discover and ingest research papers."
    )

    parser.add_argument(
        "--query",
        "-q",
        type=str,
        help="Research topic or question.",
    )

    parser.add_argument(
        "--max-results",
        "-n",
        type=int,
        default=25,
        help="Maximum results per source (1-100).",
    )

    parser.add_argument(
        "--max-ingest",
        type=int,
        default=10,
        help="Maximum papers to ingest in one run.",
    )

    parser.add_argument(
        "--include-related",
        action="store_true",
        help="Include related-background papers automatically.",
    )

    args = parser.parse_args()

    if args.query is None:
        query = input(
            "Enter your research topic/question: "
        ).strip()
    else:
        query = args.query.strip()

    if not query:
        parser.error("Research query cannot be empty.")

    if not 1 <= args.max_results <= 100:
        parser.error("--max-results must be between 1 and 100.")

    if args.max_ingest < 0:
        parser.error("--max-ingest cannot be negative.")

    ingestion = AutomaticIngestion()

    try:
        ingestion.run(
            query=query,
            max_results=args.max_results,
            max_to_ingest=args.max_ingest,
            include_related=args.include_related,
        )
    finally:
        ingestion.close()


if __name__ == "__main__":
    main()
