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

                try:
                    graph_ingestor = PaperGraphIngestor(
                        str(processed_path)
                    )
                    graph_ingestor.run()
                    print("Neo4j indexing complete.")
                except Exception as exc:
                    print(f"[AutomaticIngestion] Warning: Neo4j indexing failed (continuing without graph): {exc}")
                finally:
                    if graph_ingestor is not None:
                        try:
                            graph_ingestor.db.close()
                        except Exception:
                            pass
                    graph_ingestor = None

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


    def process_paper(self, paper: dict):
        """Process one paper selected from Paper Search."""
        title = paper.get("title") or "Unknown title"

        if not any(
            paper.get(key)
            for key in ("doi", "arxiv_id", "openalex_id", "title")
        ):
            raise ValueError("Paper must have an identifier or title.")

        existing_paper = self.registry.get_existing_paper(paper)
        if existing_paper:
            return {
                "status": "already_registered",
                "title": existing_paper.get("title") or title,
                "document_id": existing_paper.get("document_id"),
                "message": (
                    "This paper is already registered and available for extraction."
                ),
            }

        pdf_path = self.downloader.download(paper)

        if not pdf_path:
            err = getattr(self.downloader, "last_error", None) or {}
            msg = err.get("message") or "No downloadable PDF was found for this paper."
            err_type = err.get("type") or "no_pdf"
            return {
                "status": "challenge_blocked" if err_type == "challenge_blocked" else "no_pdf",
                "title": title,
                "error_type": err_type,
                "message": msg,
                "pdf_url": paper.get("pdf_url") or paper.get("landing_page"),
            }

        graph_ingestor = None

        try:
            try:
                document = process_document(
                    pdf_path,
                    paper_metadata=paper,
                )
            except ValueError as exc:
                if "not a valid PDF" in str(exc) or "PDF not found" in str(exc):
                    if pdf_path and Path(pdf_path).exists():
                        Path(pdf_path).unlink(missing_ok=True)
                    return {
                        "status": "no_pdf",
                        "title": title,
                        "message": "The publisher link did not provide an open-access PDF (an access gate, login, or challenge page was returned).",
                    }
                raise

            document_id = document["document_id"]

            if not document.get("chunks"):
                raise ValueError("Document contains no chunks.")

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

            if not embedded_chunks:
                raise ValueError("No embeddings were generated.")

            self.qdrant.insert_chunks(embedded_chunks)

            processed_path = (
                Path("data/processed")
                / f"{document_id}.json"
            )

            try:
                graph_ingestor = PaperGraphIngestor(
                    str(processed_path)
                )
                graph_ingestor.run()
                print("Neo4j indexing complete.")
            except Exception as exc:
                print(f"[AutomaticIngestion] Warning: Neo4j indexing failed (continuing without graph): {exc}")
            finally:
                if graph_ingestor is not None:
                    try:
                        graph_ingestor.db.close()
                    except Exception:
                        pass
                graph_ingestor = None

            return {
                "status": "processed",
                "title": document.get("title") or title,
                "document_id": document_id,
                "sections": len(document.get("sections", [])),
                "chunks": len(document.get("chunks", [])),
                "embedded_chunks": len(embedded_chunks),
                "message": "Paper processed and indexed successfully.",
            }

        finally:
            if graph_ingestor is not None:
                try:
                    graph_ingestor.db.close()
                except Exception:
                    pass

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