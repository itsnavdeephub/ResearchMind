import json
import math
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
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
        """Run Planner and Reader in parallel, then Verifier once Reader finishes.

        Previously all three ran sequentially (Planner → Reader → Verifier),
        adding the full generation time of each call one-after-another.
        Now Planner starts at the same time as Reader so it comes for free.
        Verifier still needs Reader's output but runs immediately after.
        """
        is_comparison = self.comparison.is_comparison_query(query)

        plan_future = None
        summary = None
        plan = []

        with ThreadPoolExecutor(max_workers=2) as pool:
            # Planner and Reader can run simultaneously — they only need
            # (query, evidence) which are already available.
            plan_future = pool.submit(self.planner.plan, query, evidence)

            if is_comparison:
                summary = self.comparison.compare(query, evidence)
            else:
                summary = self.reader.read(query, evidence)

            # Collect plan result (should already be done by now)
            try:
                plan = plan_future.result(timeout=20)
            except Exception:
                plan = [f"Research the question: {query}"]

        # Verifier needs summary → run after Reader but NOT after Planner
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
        self._retriever: ResearchRetriever | None = None
        self._retriever_lock = threading.Lock()

    def _get_retriever(self) -> ResearchRetriever:
        """Lazily initialize and reuse a shared retriever across queries."""
        with self._retriever_lock:
            if self._retriever is None or getattr(self._retriever, "_closed", False):
                self._retriever = ResearchRetriever(embedder=self.embedder)
            else:
                self._retriever.refresh_corpus()
            return self._retriever

    @staticmethod
    def _relevance_probability(item: dict) -> float:
        """Convert BGE cross-encoder logits (or fallback scores) to calibrated [0.0, 1.0]."""
        if "reranker_score" in item and item["reranker_score"] is not None:
            try:
                logit = max(-20.0, min(20.0, float(item["reranker_score"])))
                return 1.0 / (1.0 + math.exp(-logit))
            except (TypeError, ValueError):
                pass
        if "dense_score" in item and item["dense_score"] is not None:
            try:
                return max(0.0, min(1.0, float(item["dense_score"])))
            except (TypeError, ValueError):
                pass
        if "rrf_score" in item and item["rrf_score"] is not None:
            try:
                return max(0.0, min(1.0, float(item["rrf_score"]) / 0.033))
            except (TypeError, ValueError):
                pass
        return 0.0

    @staticmethod
    def _is_synthetic_test_doc(item: dict) -> bool:
        """Ignore synthetic test fixtures that should not appear in user-facing research results."""
        title = str(item.get("title") or item.get("filename") or "").strip().lower()
        return title in {
            "controlled metadata test",
            "minimal_test.pdf",
            "minimal_test",
        }

    @classmethod
    def _deduplicate_evidence(cls, evidence: list[dict]) -> list[dict]:
        """Filter synthetic test docs and deduplicate chunks with identical text."""
        cleaned: list[dict] = []
        seen_text_keys: set[str] = set()
        seen_doc_chunks: set[tuple[str, Any]] = set()
        for item in evidence:
            if not isinstance(item, dict) or cls._is_synthetic_test_doc(item):
                continue
            text = (item.get("text") or "").strip()
            if not text:
                continue
            norm_title = re.sub(r"[^a-z0-9]", "", str(item.get("title") or "").lower())
            chunk_num = item.get("chunk_number")
            if norm_title and chunk_num is not None:
                doc_key = (norm_title, chunk_num)
                if doc_key in seen_doc_chunks:
                    continue
                seen_doc_chunks.add(doc_key)
            text_key = re.sub(r"\s+", " ", text[:260]).strip().lower()
            if text_key in seen_text_keys:
                continue
            seen_text_keys.add(text_key)
            cleaned.append(item)
        return cleaned

    @staticmethod
    def _clean_section_label(section: Any, title: Any = None) -> str:
        """Normalize malformed section headings extracted from PDFs."""
        sec = re.sub(r"\s+", " ", str(section or "")).strip()
        ttl = re.sub(r"\s+", " ", str(title or "")).strip()
        if not sec or sec.lower() in {"document", "body", "none", "null"}:
            return "Relevant Section"
        if ttl and sec.lower() == ttl.lower():
            return "Title & Abstract"
        if "@" in sec or len(sec) > 80 or sec[0].islower():
            return "Paper Excerpt"
        return sec

    @staticmethod
    def _clean_evidence_excerpt(text: str, max_chars: int = 800) -> str:
        """Strip raw HTML/markdown artifacts and truncate cleanly at sentence/word boundaries."""
        if not text:
            return ""
        cleaned = re.sub(r"<!--.*?-->", " ", text, flags=re.S)
        cleaned = re.sub(r"<[^>]+>", " ", cleaned)
        cleaned = cleaned.replace("\\*", "*").replace("\\_", "_")
        cleaned = re.sub(r"\*{1,2}([^*]+)\*{1,2}", r"\1", cleaned)
        cleaned = re.sub(r"\s+", " ", cleaned).strip()
        if len(cleaned) <= max_chars:
            return cleaned
        cut = cleaned[:max_chars]
        last_period = max(cut.rfind(". "), cut.rfind("? "), cut.rfind("! "))
        if last_period >= int(max_chars * 0.55):
            return cut[: last_period + 1].strip()
        last_space = cut.rfind(" ")
        if last_space >= int(max_chars * 0.5):
            return cut[:last_space].rstrip(" ,;:-") + "..."
        return cut + "..."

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
    

    @classmethod
    def _evidence_is_insufficient(
        cls,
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

        # If cross-encoder reranker already sees strong semantic matches,
        # skip slow external paper discovery.
        strong_reranked = sum(
            1 for item in usable_evidence
            if cls._relevance_probability(item) >= 0.45
        )
        if strong_reranked >= 2:
            return False

        paper_ids = {
            item.get("document_id") or item.get("filename")
            for item in usable_evidence
            if item.get("document_id") or item.get("filename")
        }

        # Prioritize distinctive topic terms over generic academic/query words.
        stopwords = {
            "what", "which", "where", "when", "who", "why",
            "how", "does", "did", "are", "is", "the", "a",
            "an", "and", "or", "to", "of", "in", "on", "for",
            "with", "from", "by", "about", "can", "could",
            "would", "should", "explain", "describe", "discuss",
            "summarize", "summary", "overview", "analyze", "analysis",
            "compare", "latest", "research", "paper", "papers",
            "study", "studies", "literature", "evidence",
            "large", "models", "model", "language", "languages",
            "limitations", "limitation", "challenges", "challenge",
            "datasets", "dataset", "metrics", "metric", "evaluation",
            "performance", "accuracy", "method", "methods",
            "methodology", "methodologies", "approach", "approaches",
            "results", "findings", "advantages", "disadvantages",
            "benefits", "drawbacks", "difference", "differences",
            "using", "used", "based", "existing", "current", "main", "major",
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
            try:
                retriever = self._get_retriever()
                raw = retriever.search(
                    query=query,
                    candidate_k=candidate_k,
                    final_k=final_k,
                )
                return self._deduplicate_evidence(raw)
            except Exception as e:
                print(f"[ResearchPipeline] Evidence retrieval error: {e}")
                return []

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

            # Run planner and verifier in parallel (both are independent given summary + evidence)
            with ThreadPoolExecutor(max_workers=2) as pool:
                plan_f = pool.submit(self.agents.planner.plan, query, evidence)
                verif_f = pool.submit(self.agents.verifier.verify, query, summary, evidence[:3])
                try:
                    plan = plan_f.result(timeout=20)
                except Exception:
                    plan = []
                try:
                    verification = verif_f.result(timeout=35)
                except Exception:
                    verification = self.agents.verifier._heuristic_verify(query, summary or "", evidence[:3])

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

        doc_filter = [d for d in (document_ids or []) if d] or None
        search_candidate_k = max(candidate_k, 60) if doc_filter else candidate_k

        embedding_files = self._find_latest_embeddings()
        evidence: list[dict] = []
        if embedding_files:
            try:
                retriever = self._get_retriever()
                raw_evidence = retriever.search(
                    query=claim,
                    candidate_k=search_candidate_k,
                    final_k=final_k,
                    document_ids=doc_filter,
                )
                if doc_filter:
                    doc_set = set(doc_filter)
                    raw_evidence = [e for e in raw_evidence if e.get("document_id") in doc_set]
                evidence = self._deduplicate_evidence(raw_evidence)
            except Exception as e:
                print(f"[ResearchPipeline] Evidence retrieval error during claim verification: {e}")

        # --- Calibrated relevance quality check ---
        # _relevance_probability maps raw BGE reranker logits via sigmoid to [0.0, 1.0].
        # Valid domain matches score >= 0.18 (e.g. 0.32 for retinal overclaims, 0.94+ for direct matches),
        # whereas off-topic corpus mismatches score <= 0.05 (logits <= -3.0).
        MIN_CLAIM_PROB = 0.18

        def _top_prob(ev: list[dict]) -> float:
            if not ev:
                return 0.0
            return max(self._relevance_probability(item) for item in ev)

        top_prob = _top_prob(evidence)
        evidence_is_relevant = bool(evidence) and top_prob >= MIN_CLAIM_PROB

        # Only trigger global paper discovery if the user did NOT restrict to specific papers.
        if not evidence_is_relevant and not doc_filter:
            reason = (
                "No local evidence"
                if not evidence
                else f"Top calibrated relevance too low ({top_prob:.1%} < {MIN_CLAIM_PROB:.0%})"
            )
            print(f"[ResearchPipeline] {reason} for claim. Discovering papers...")
            ingestion = None
            try:
                ingestion = AutomaticIngestion()
                ingestion.run(query=claim, max_results=2)
                if self._find_latest_embeddings():
                    retriever = self._get_retriever()
                    new_evidence = self._deduplicate_evidence(
                        retriever.search(query=claim, candidate_k=candidate_k, final_k=final_k)
                    )
                    new_top = _top_prob(new_evidence)
                    if new_top > top_prob:
                        evidence = new_evidence
                        top_prob = new_top
                        evidence_is_relevant = new_top >= MIN_CLAIM_PROB
                        print(f"[ResearchPipeline] Newly discovered evidence top relevance: {new_top:.1%}")
                    else:
                        print("[ResearchPipeline] Newly discovered evidence did not improve score; keeping existing.")
            except Exception as e:
                print(f"[ResearchPipeline] Live paper ingestion for claim verification failed: {e}")
            finally:
                if ingestion is not None:
                    try:
                        ingestion.close()
                    except Exception:
                        pass

        # If still no relevant evidence found (or selected papers don't address the claim),
        # return a clear UNRESOLVED result instead of passing unrelated papers to the LLM.
        if not evidence or not evidence_is_relevant:
            if doc_filter:
                corpus_note = (
                    "None of the selected papers contain passages relevant to this claim. "
                    "Try selecting different papers or enabling full-corpus search."
                )
            elif evidence:
                top_titles = list(dict.fromkeys(
                    item.get("title") or item.get("filename") or "Unknown paper"
                    for item in evidence[:3]
                ))
                corpus_note = (
                    f"The indexed corpus does not contain papers directly relevant to this claim. "
                    f"Closest library papers ({', '.join(top_titles[:2])}) had very low semantic match ({top_prob:.0%}). "
                    "To verify this claim, upload or index papers covering this topic in the Paper Library."
                )
            else:
                corpus_note = (
                    "No papers have been indexed yet. Upload relevant research PDFs to verify this claim."
                )
            return {
                "verdict": "UNRESOLVED",
                "confidence": 0.0,
                "claim": claim,
                "summary": "No relevant literature found in the indexed corpus for this claim.",
                "rationale": corpus_note,
                "primary_source": None,
                "citation_fidelity": "Cannot verify — no matching literature in current library.",
                "checks": [],
                "evidence_sources": [],
                "corpus_mismatch": True,
            }

        # Keep only genuinely relevant passages so unrelated papers (e.g. 1%-8% tail matches)
        # do not pollute either the LLM verifier or the displayed citation list.
        passage_floor = max(0.15, top_prob * 0.25) if top_prob >= 0.50 else 0.12
        relevant_evidence = [
            item for item in evidence
            if self._relevance_probability(item) >= passage_floor
        ]
        if not relevant_evidence:
            relevant_evidence = evidence[:2]
        relevant_evidence = relevant_evidence[:6]

        # Prepare cleaned passage objects for both LLM verification and UI display
        cleaned_evidence = []
        for item in relevant_evidence:
            title = item.get("title") or item.get("filename") or "Research Paper"
            clean_item = dict(item)
            clean_item["section"] = self._clean_section_label(item.get("section"), title)
            clean_item["text"] = self._clean_evidence_excerpt(item.get("text") or "", max_chars=900)
            cleaned_evidence.append(clean_item)

        verif_result = self.agents.verifier.verify_claim(claim, cleaned_evidence)
        verif_result["claim"] = claim
        primary_src = verif_result.get("primary_source")
        if isinstance(primary_src, dict):
            primary_src["section"] = self._clean_section_label(
                primary_src.get("section"), primary_src.get("title")
            )
            if primary_src.get("excerpt"):
                primary_src["excerpt"] = self._clean_evidence_excerpt(
                    str(primary_src["excerpt"]), max_chars=450
                )
        verif_result["evidence_sources"] = [
            {
                "rank": idx,
                "title": item.get("title") or item.get("filename") or f"Source {idx}",
                "doi": item.get("doi"),
                "publication_year": item.get("publication_year"),
                "section": item.get("section") or "Relevant Section",
                "text": self._clean_evidence_excerpt(item.get("text") or "", max_chars=750),
                "score": round(self._relevance_probability(item), 4),
            }
            for idx, item in enumerate(cleaned_evidence, start=1)
        ]
        return verif_result
