from pathlib import Path

from backend.database.qdrant_db import QdrantDatabase
from backend.external.discovery import (
    PaperDiscovery
)
from backend.external.paper_registry import (
    PaperRegistry
)
from backend.external.pdf_downloader import (
    PDFDownloader
)
from backend.graph.ingest_graph import PaperGraphIngestor
from backend.ingestion.pipeline import (
    process_document
)
from backend.retrieval.embed_documents import DocumentEmbedder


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

        self.embedder = None
        self.qdrant = QdrantDatabase()

    def run(self, query: str, max_results: int = 10):
        print("\n================================")
        print("      AUTOMATIC INGESTION")
        print("================================")

        papers = self.discovery.search(
            query=query,
            per_query=max_results
        )

        print(f"\nDiscovered: {len(papers)} papers")

        processed = 0
        skipped = 0
        no_pdf = 0
        failed = 0

        for paper in papers:
            title = paper.get("title", "Unknown title")

            print("\n--------------------------------")
            print("Paper:", title)

            if self.registry.exists(paper):
                print("Already in registry.")
                skipped += 1
                continue

            pdf_path = self.downloader.download(paper)

            if not pdf_path:
                print("PDF unavailable or download failed.")
                no_pdf += 1
                continue

            graph_ingestor = None

            try:
                # 1. Process PDF
                print("\nSending PDF to MinerU...")
                document = process_document(
                    pdf_path,
                    paper_metadata=paper,
                )

                document_id = document["document_id"]
                print("Document processed:", document_id)

                if not document.get("chunks"):
                    raise ValueError("Document contains no chunks.")

                # 2. Generate and save embeddings
                if self.embedder is None:
                    self.embedder = DocumentEmbedder()

                embeddings_path = (
                        Path("data/embeddings")
                        / f"{document_id}_embeddings.json"
                )
                embeddings_path.parent.mkdir(
                    parents=True,
                    exist_ok=True
                )

                embedded_chunks = self.embedder.embed_and_save(
                    document,
                    embeddings_path
                )

                print(
                    f"Embeddings generated: {len(embedded_chunks)}"
                )

                # 3. Insert vectors into Qdrant
                self.qdrant.insert_chunks(embedded_chunks)
                print("Qdrant indexing complete.")

                # 4. Insert paper, sections and chunks into Neo4j
                processed_path = (
                        Path("data/processed")
                        / f"{document_id}.json"
                )

                graph_ingestor = PaperGraphIngestor(
                    str(processed_path)
                )
                graph_ingestor.run()
                print("Neo4j indexing complete.")

                # Count as processed only after all stages succeed
                processed += 1

            except Exception as e:
                failed += 1
                print(f"\nIngestion failed for: {title}")
                print(f"Error: {e}")
                print(
                    "Some stages may already have completed. "
                    "Check the indexes before retrying."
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

        qdrant_points = self.qdrant.count()
        print("Qdrant points:", qdrant_points)

        return {
            "discovered": len(papers),
            "processed": processed,
            "skipped": skipped,
            "no_pdf": no_pdf,
            "failed": failed,
            "qdrant_points": qdrant_points,
        }


    def close(self):
        self.registry.close()

        if self.qdrant is not None:
            self.qdrant.close()
            self.qdrant = None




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