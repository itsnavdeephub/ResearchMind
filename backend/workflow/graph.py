import json
from pathlib import Path
import re
from backend.agents.comparison import ComparisonAgent
from backend.agents.planner import PlannerAgent
from backend.agents.reader import ReaderAgent
from backend.agents.verifier import VerifierAgent
from backend.database.qdrant_db import QdrantDatabase
from backend.graph.ingest_graph import PaperGraphIngestor
from backend.ingestion.pipeline import process_document
from backend.retrieval.embeddings import BGEEmbedder
from backend.retrieval.rag_retriever import ResearchRetriever
from backend.external.auto_ingest import AutomaticIngestion


class ResearchAgentTeam:
    """Coordinate the agent layer over retrieved evidence."""

    def __init__(self):
        self.planner = PlannerAgent()
        self.reader = ReaderAgent()
        self.comparison = ComparisonAgent()
        self.verifier = VerifierAgent()

    def run(self, query: str, evidence: list[dict]) -> dict:
        plan = self.planner.plan(query, evidence)
        if self.comparison.is_comparison_query(query):
            summary = self.comparison.compare(query, evidence)
        else:
            summary = self.reader.read(query, evidence)
        verification = self.verifier.verify(query, summary, evidence)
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
                    "chunk_id": f"{document['document_id']}_chunk_{chunk['chunk_number']}",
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
            try:
                qdrant_db.close()
            except Exception:
                pass

        processed_path = Path("data/processed") / f"{document['document_id']}.json"
        graph_ingestor = None
        try:
            graph_ingestor = PaperGraphIngestor(str(processed_path))
            graph_ingestor.run()
        except Exception as exc:
            print(f"[ResearchPipeline] Warning: Neo4j indexing failed: {exc}")
        finally:
            if graph_ingestor is not None:
                try:
                    graph_ingestor.db.close()
                except Exception:
                    pass

        return {
            "document": document,
            "indexed_chunks": len(embedded_chunks),
            "embeddings_file": str(embedding_file),
        }
    

    @staticmethod
    def _evidence_is_insufficient(
        query: str,
        evidence: list[dict],
    ) -> bool:
        if not evidence:
            return True

        usable_evidence = [
            item for item in evidence
            if isinstance(item, dict)
            and len((item.get("text") or "").strip()) >= 150
        ]

        if len(usable_evidence) < 2:
            return True

        paper_ids = {
            item.get("document_id") or item.get("filename")
            for item in usable_evidence
            if item.get("document_id") or item.get("filename")
        }

        
        # Prioritize distinctive topic terms over generic words.
        stopwords = {
            "what", "which", "where", "when", "who", "why",
            "how", "does", "did", "are", "is", "the", "a",
            "an", "and", "or", "to", "of", "in", "on", "for",
            "with", "from", "by", "about", "can", "could",
            "would", "should", "explain", "describe", "discuss",
            "compare", "latest", "research", "paper", "papers",
            "large", "models", "model", "language", "languages",
        }

        query_terms = {
            token for token in re.findall(r"[a-z0-9]+", query.lower())
            if len(token) > 2 and token not in stopwords
        }

        if not query_terms:
            return False

        relevant_chunks = 0

        for item in usable_evidence:
            text = (item.get("text") or "").lower()
            title = (item.get("title") or "").lower()
            content = set(
                re.findall(r"[a-z0-9]+", f"{title} {text}")
            )

            matched_terms = query_terms.intersection(content)
            coverage = len(matched_terms) / len(query_terms)

            # Require at least 60% of distinctive query terms.
            # For a single distinctive term, require that term.
            if coverage >= 0.6:
                relevant_chunks += 1
            print(
                "[EvidenceCheck] Paper:",
                item.get("title") or item.get("filename"),
            )
            print(
                "[EvidenceCheck] Excerpt:",
                (item.get("text") or "")[:250].replace("\n", " "),
            )       

        
        print(
            f"[EvidenceCheck] Distinctive query terms: "
            f"{sorted(query_terms)}"
        )
        print(
            f"[EvidenceCheck] Relevant chunks: "
            f"{relevant_chunks}/{len(usable_evidence)}"
        )
        print(f"[EvidenceCheck] Distinct papers: {len(paper_ids)}")

        return relevant_chunks < 2

    def answer_query(
        self,
        query: str,
        candidate_k: int = 20,
        final_k: int = 5,
    ) -> dict:
        if self.agents.comparison.is_comparison_query(query):
            candidate_k = max(candidate_k, 40)
            final_k = max(final_k, 20)

        embedding_files = self._find_latest_embeddings()

        def retrieve_evidence():
            if not self._find_latest_embeddings():
                return []
            retriever = ResearchRetriever()
            try:
                return retriever.search(
                    query=query,
                    candidate_k=candidate_k,
                    final_k=final_k,
                )
            except Exception as e:
                print(f"[ResearchPipeline] Evidence retrieval error: {e}")
                return []
            finally:
                try:
                    retriever.close()
                except Exception:
                    pass

        print("\n[ResearchPipeline] Searching existing evidence...")
        evidence = retrieve_evidence() if embedding_files else []

        # Automatically discover papers only if evidence is absent or insufficient
        if not evidence or self._evidence_is_insufficient(query, evidence):
            print(
                "[ResearchPipeline] Evidence is insufficient. "
                "Automatically discovering papers..."
            )

            ingestion = None
            ingestion_result = None

            try:
                ingestion = AutomaticIngestion()
                ingestion_result = ingestion.run(
                    query=query,
                    max_results=3,
                )
            except Exception as exc:
                print(f"[ResearchPipeline] Automatic ingestion failed: {exc}")
            finally:
                if ingestion is not None:
                    try:
                        ingestion.close()
                    except Exception as exc:
                        print(
                            f"[ResearchPipeline] Ingestion cleanup warning: {exc}"
                        )

            newly_indexed = (
                ingestion_result.get("processed", 0)
                if isinstance(ingestion_result, dict)
                else 0
            )

            if newly_indexed > 0:
                print(
                    f"[ResearchPipeline] Indexed {newly_indexed} new paper(s). "
                    "Retrieving evidence again..."
                )
                evidence = retrieve_evidence()
            else:
                print(
                    "[ResearchPipeline] No new papers indexed. "
                    "Using existing evidence."
                )
        else:
            print("[ResearchPipeline] Sufficient evidence found in local corpus.")

        if self.agents.comparison.is_comparison_query(query):
            comp_res = self.agents.comparison.compare_structured(query, evidence=evidence)
            comp_sources = comp_res.get("sources", [])
            if comp_sources:
                evidence = comp_sources
            summary = comp_res.get("full_answer") or comp_res.get("markdown_table")
            plan = self.agents.planner.plan(query, evidence)
            verification = self.agents.verifier.verify(query, summary, evidence[:3])
            return {
                "plan": plan,
                "summary": summary,
                "verification": verification,
                "results": evidence,
                "comparison_table": comp_res.get("comparison_table", []),
                "markdown_table": comp_res.get("markdown_table", ""),
            }

        return self.agents.run(query, evidence)

    def verify_claim(
        self,
        claim: str,
        document_ids: list[str] | None = None,
        candidate_k: int = 30,
        final_k: int = 8,
    ) -> dict:
        """Verify an empirical claim against indexed literature and return a structured audit."""
        claim = claim.strip()
        if not claim:
            return {
                "verdict": "UNRESOLVED",
                "confidence": 0.0,
                "summary": "No claim provided.",
                "rationale": "Claim text was empty.",
                "evidence_sources": [],
            }

        embedding_files = self._find_latest_embeddings()
        evidence = []
        if embedding_files:
            retriever = ResearchRetriever()
            try:
                raw_evidence = retriever.search(
                    query=claim,
                    candidate_k=candidate_k,
                    final_k=final_k,
                )
                if document_ids:
                    doc_set = set(document_ids)
                    evidence = [e for e in raw_evidence if e.get("document_id") in doc_set]
                    if not evidence:
                        evidence = raw_evidence
                else:
                    evidence = raw_evidence
            except Exception as e:
                print(f"[ResearchPipeline] Evidence retrieval error during claim verification: {e}")
            finally:
                try:
                    retriever.close()
                except Exception:
                    pass

        # If evidence is completely empty or insufficient, discover relevant literature
        if not evidence or len(evidence) < 1:
            print("[ResearchPipeline] No local evidence for claim. Discovering papers...")
            ingestion = None
            try:
                ingestion = AutomaticIngestion()
                ingestion.run(query=claim, max_results=2)
                if self._find_latest_embeddings():
                    retriever = ResearchRetriever()
                    try:
                        evidence = retriever.search(query=claim, candidate_k=candidate_k, final_k=final_k)
                    finally:
                        try:
                            retriever.close()
                        except Exception:
                            pass
            except Exception as e:
                print(f"[ResearchPipeline] Live paper ingestion for claim verification failed: {e}")
            finally:
                if ingestion is not None:
                    try:
                        ingestion.close()
                    except Exception:
                        pass

        verif_result = self.agents.verifier.verify_claim(claim, evidence)
        verif_result["claim"] = claim
        verif_result["evidence_sources"] = [
            {
                "rank": idx,
                "title": item.get("title") or item.get("filename") or f"Source {idx}",
                "doi": item.get("doi"),
                "publication_year": item.get("publication_year"),
                "section": item.get("section") or "Relevant Section",
                "text": (item.get("text") or "").strip()[:800],
                "score": round(float(item.get("reranker_score") or item.get("rrf_score") or 0.0), 4),
            }
            for idx, item in enumerate(evidence[:6], start=1)
        ]
        return verif_result
