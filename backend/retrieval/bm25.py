from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from rank_bm25 import BM25Okapi


class BM25Retriever:
    """
    Dynamic corpus-wide BM25 retriever.

    Loads all *_embeddings.json files from embeddings_dir.

    Each chunk must contain:
        document_id
        chunk_id
        chunk_number
        text

    Keeps the result format compatible with HybridRetriever:
        {
            "score": float,
            "chunk": dict
        }
    """

    def __init__(
        self,
        embeddings_dir: str = "data/embeddings",
    ):
        self.embeddings_dir = Path(embeddings_dir)

        if not self.embeddings_dir.exists():
            raise FileNotFoundError(
                f"Embeddings directory not found: "
                f"{self.embeddings_dir}"
            )

        self.documents: Dict[str, Dict[str, Any]] = {}
        self.chunks: List[Dict[str, Any]] = []
        self.bm25: Optional[BM25Okapi] = None
        self.tokenized_corpus: List[List[str]] = []
        self._corpus_signature: tuple[tuple[str, int, int], ...] = ()

        self.refresh()

    # ==========================================
    # LOAD / REFRESH CORPUS
    # ==========================================

    def _compute_signature(self) -> tuple[tuple[str, int, int], ...]:
        """Compute lightweight file signature to avoid re-reading unchanged corpus files."""
        sig = []
        for path in sorted(self.embeddings_dir.glob("*_embeddings.json")):
            try:
                st = path.stat()
                sig.append((path.name, st.st_mtime_ns, st.st_size))
            except OSError:
                continue
        return tuple(sig)

    def refresh_if_needed(self) -> bool:
        """Refresh BM25 index only when embedding files on disk changed."""
        current_sig = self._compute_signature()
        if current_sig == self._corpus_signature and self.bm25 is not None:
            return False
        self.refresh()
        return True

    def refresh(self) -> None:
        """
        Discover and load all embedding files dynamically.

        Call this after adding new embedding JSON files
        if the BM25Retriever instance is already running.
        """
        embedding_files = sorted(
            self.embeddings_dir.glob("*_embeddings.json")
        )

        if not embedding_files:
            self.documents.clear()
            self.chunks.clear()
            self.bm25 = None
            self.tokenized_corpus = []
            print(
                "[BM25Retriever] No embedding files found in "
                f"{self.embeddings_dir}. Corpus is empty."
            )
            return

        self.documents.clear()
        self.chunks.clear()

        seen_chunk_ids = set()
        seen_document_chunk_numbers = set()

        for path in embedding_files:
            try:
                with path.open(
                    "r",
                    encoding="utf-8",
                ) as file:
                    records = json.load(file)

            except (json.JSONDecodeError, OSError) as exc:
                raise RuntimeError(
                    f"Could not load embedding file "
                    f"{path}: {exc}"
                ) from exc

            if not isinstance(records, list):
                raise ValueError(
                    f"Embedding file must contain a list: "
                    f"{path}"
                )

            file_document_ids = set()

            for chunk in records:
                if not isinstance(chunk, dict):
                    raise ValueError(
                        f"{path.name}: chunk must be a dictionary"
                    )

                document_id = chunk.get("document_id")
                chunk_id = chunk.get("chunk_id")
                chunk_number = chunk.get("chunk_number")
                text = chunk.get("text")

                if not document_id:
                    raise ValueError(
                        f"{path.name}: missing document_id"
                    )

                if not chunk_id:
                    raise ValueError(
                        f"{path.name}: missing chunk_id"
                    )

                if not isinstance(chunk_number, int):
                    raise ValueError(
                        f"{path.name}: invalid chunk_number "
                        f"for {chunk_id}"
                    )

                if not isinstance(text, str) or not text.strip():
                    raise ValueError(
                        f"{path.name}: empty or invalid text "
                        f"for {chunk_id}"
                    )

                expected_chunk_id = (
                    f"{document_id}_chunk_{chunk_number}"
                )

                if chunk_id != expected_chunk_id:
                    raise ValueError(
                        f"{path.name}: non-canonical chunk ID. "
                        f"Expected {expected_chunk_id}, "
                        f"received {chunk_id}"
                    )

                pair = (document_id, chunk_number)

                if chunk_id in seen_chunk_ids:
                    raise ValueError(
                        f"Duplicate chunk_id: {chunk_id}"
                    )

                if pair in seen_document_chunk_numbers:
                    raise ValueError(
                        f"Duplicate document/chunk number: {pair}"
                    )

                normalized_chunk = dict(chunk)
                self.chunks.append(normalized_chunk)

                seen_chunk_ids.add(chunk_id)
                seen_document_chunk_numbers.add(pair)
                file_document_ids.add(document_id)

                # Create or update document-level metadata.
                if document_id not in self.documents:
                    self.documents[document_id] = {
                        "document_id": document_id,
                        "filename": chunk.get("filename"),
                        "title": chunk.get("title"),
                        "doi": chunk.get("doi"),
                        "publication_year": chunk.get(
                            "publication_year"
                        ),
                        "chunk_count": 0,
                        "source_file": str(path),
                    }

                self.documents[document_id]["chunk_count"] += 1

            print(
                f"Loaded {len(records)} chunks from {path.name}"
            )

        if not self.chunks:
            raise RuntimeError(
                "No valid chunks found in embedding files."
            )

        self.tokenized_corpus = [
            self.tokenize(chunk["text"])
            for chunk in self.chunks
        ]

        self.bm25 = BM25Okapi(
            self.tokenized_corpus
        )
        self._corpus_signature = self._compute_signature()

        print(
            f"BM25 index created: "
            f"{len(self.documents)} documents, "
            f"{len(self.chunks)} chunks, "
            f"{len(embedding_files)} embedding files."
        )

    # ==========================================
    # TOKENIZATION
    # ==========================================

    @staticmethod
    def tokenize(text: str) -> List[str]:
        """
        Lowercase and tokenize text into alphanumeric terms.
        """
        return re.findall(
            r"\b[a-zA-Z0-9]+\b",
            text.lower(),
        )

    # ==========================================
    # SEARCH
    # ==========================================

    def search(
        self,
        query: str,
        top_k: int = 10,
        document_ids: Optional[set[str] | list[str]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Search the dynamically loaded BM25 corpus.

        Returns a result format compatible with
        HybridRetriever.reciprocal_rank_fusion().
        """
        if not query or not query.strip():
            return []

        if top_k <= 0:
            return []

        if self.bm25 is None or not self.chunks:
            return []

        query_tokens = self.tokenize(query)

        if not query_tokens:
            return []

        doc_filter = {str(d) for d in document_ids if d} if document_ids else None

        scores = self.bm25.get_scores(query_tokens)

        ranked_indices = sorted(
            range(len(scores)),
            key=lambda i: scores[i],
            reverse=True,
        )

        results: List[Dict[str, Any]] = []

        for index in ranked_indices:
            if len(results) >= top_k:
                break

            raw_chunk = self.chunks[index]
            if doc_filter is not None and str(raw_chunk.get("document_id") or "") not in doc_filter:
                continue

            chunk = dict(raw_chunk)

            results.append({
                "score": float(scores[index]),
                "chunk": chunk,
            })

        return results

    # Backward-compatible alias.
    def retrieve(
        self,
        query: str,
        top_k: int = 10,
    ) -> List[Dict[str, Any]]:
        return self.search(
            query=query,
            top_k=top_k,
        )

    # ==========================================
    # CORPUS HELPERS
    # ==========================================

    def count(self) -> int:
        return len(self.chunks)

    def document_count(self) -> int:
        return len(self.documents)

    def get_document(
        self,
        document_id: str,
    ) -> Optional[Dict[str, Any]]:
        return self.documents.get(document_id)

    def get_chunk(
        self,
        chunk_id: str,
    ) -> Optional[Dict[str, Any]]:
        for chunk in self.chunks:
            if chunk["chunk_id"] == chunk_id:
                return dict(chunk)

        return None

    # ==========================================
    # CLEANUP
    # ==========================================

    def close(self) -> None:
        """
        BM25Okapi does not require explicit cleanup.
        """
        return None