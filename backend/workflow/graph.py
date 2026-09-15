import json
from pathlib import Path

from backend.agents.planner import PlannerAgent
from backend.agents.reader import ReaderAgent
from backend.agents.verifier import VerifierAgent
from backend.database.qdrant_db import QdrantDatabase
from backend.graph.ingest_graph import PaperGraphIngestor
from backend.ingestion.pipeline import process_document
from backend.retrieval.embeddings import BGEEmbedder
from backend.retrieval.rag_retriever import ResearchRetriever


class ResearchAgentTeam:
    """Coordinate the agent layer over retrieved evidence."""

    def __init__(self):
        self.planner = PlannerAgent()
        self.reader = ReaderAgent()
        self.verifier = VerifierAgent()

    def run(self, query: str, evidence: list[dict]) -> dict:
        plan = self.planner.plan(query, evidence)
        summary = self.reader.read(query, evidence)
        verification = self.verifier.verify(query, evidence)
        return {
            "plan": plan,
            "summary": summary,
            "verification": verification,
            "results": evidence,
        }


class ResearchPipeline:
    """Coordinate the document ingestion, indexing, and retrieval workflow."""

    def __init__(self, embeddings_dir: str = "data/embeddings"):
        self.embeddings_dir = Path(embeddings_dir)
        self.embeddings_dir.mkdir(parents=True, exist_ok=True)
        self.embedder = BGEEmbedder()
        self.agents = ResearchAgentTeam()

    @staticmethod
    def _find_latest_embeddings() -> list[Path]:
        embeddings_dir = Path("data/embeddings")
        if not embeddings_dir.exists():
            return []
        return sorted(
            embeddings_dir.glob("*_embeddings.json"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )

    def index_document(self, pdf_path: str) -> dict:
        document = process_document(pdf_path)

        embedded_chunks = []
        for chunk in document.get("chunks", []):
            text = (chunk.get("text") or "").strip()
            if not text:
                continue

            embedding = self.embedder.encode_documents([text])[0]
            embedded_chunks.append(
                {
                    "document_id": document["document_id"],
                    "chunk_id": f"{document['document_id']}:{chunk['chunk_number']}",
                    "filename": document["filename"],
                    "title": document.get("title"),
                    "doi": document.get("doi"),
                    "publication_year": document.get("publication_year"),
                    "section": chunk.get("section"),
                    "section_level": chunk.get("section_level"),
                    "chunk_number": chunk.get("chunk_number"),
                    "text": text,
                    "embedding": embedding,
                }
            )

        embedding_file = self.embeddings_dir / f"{document['document_id']}_embeddings.json"
        with open(embedding_file, "w", encoding="utf-8") as file:
            json.dump(embedded_chunks, file, ensure_ascii=False, indent=2)

        qdrant_db = QdrantDatabase()
        try:
            qdrant_db.insert_chunks(embedded_chunks)
        finally:
            qdrant_db.client.close()

        try:
            graph_ingestor = PaperGraphIngestor()
            graph_ingestor.insert_paper(embedded_chunks)
            graph_ingestor.insert_sections(embedded_chunks)
            graph_ingestor.insert_chunks(embedded_chunks)
            graph_ingestor.db.close()
        except Exception:
            pass

        return {
            "document": document,
            "indexed_chunks": len(embedded_chunks),
            "embeddings_file": str(embedding_file),
        }

    def answer_query(self, query: str, candidate_k: int = 20, final_k: int = 5) -> dict:
        embedding_files = self._find_latest_embeddings()
        if not embedding_files:
            raise FileNotFoundError(
                "No embeddings are available yet. Upload and index a PDF before querying the research pipeline."
            )

        latest_file = embedding_files[0]
        retriever = ResearchRetriever(str(latest_file))

        try:
            evidence = retriever.search(
                query=query,
                candidate_k=candidate_k,
                final_k=final_k,
            )
            return self.agents.run(query, evidence)
        finally:
            try:
                retriever.hybrid.qdrant.client.close()
            except Exception:
                pass
