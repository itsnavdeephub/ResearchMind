from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from rank_bm25 import BM25Okapi


class BM25Retriever:
    """
    Corpus-wide BM25 retriever.

    Source of truth:
        data/processed/*.json

    Each processed document contains:
        document_id
        chunks[]

    Each chunk contains:
        chunk_id
        chunk_number
        document_id
        text
        section
        section_level
        title
        doi
        publication_year

    BM25 must preserve the canonical chunk_id assigned during ingestion.
    """

    def __init__(
        self,
        processed_dir: str = "data/processed",
    ):
        self.processed_dir = Path(processed_dir)

        if not self.processed_dir.exists():
            raise FileNotFoundError(
                f"Processed directory not found: {self.processed_dir}"
            )

        self.documents: Dict[str, Dict[str, Any]] = {}
        self.chunks: List[Dict[str, Any]] = []

        self._load_processed_documents()

        if not self.chunks:
            raise RuntimeError(
                f"No valid chunks found in {self.processed_dir}"
            )

        self.tokenized_corpus = [
            self._tokenize(chunk["text"])
            for chunk in self.chunks
        ]

        self.bm25 = BM25Okapi(self.tokenized_corpus)

        print(
            f"Processed documents: {len(self.documents)}"
        )
        print(
            f"Unique BM25 chunks: {len(self.chunks)}"
        )

    # ------------------------------------------------------------------
    # Loading
    # ------------------------------------------------------------------

    def _load_processed_documents(self) -> None:
        """
        Load all processed JSON documents.

        Duplicate chunk_ids are ignored so the BM25 corpus contains
        exactly one entry per canonical chunk.
        """

        seen_chunk_ids = set()

        files = sorted(
            self.processed_dir.glob("*.json")
        )

        for path in files:
            try:
                with path.open(
                    "r",
                    encoding="utf-8",
                ) as f:
                    document = json.load(f)

            except (json.JSONDecodeError, OSError) as exc:
                print(
                    f"Skipping invalid processed file "
                    f"{path.name}: {exc}"
                )
                continue

            if not isinstance(document, dict):
                print(
                    f"Skipping {path.name}: "
                    f"expected JSON object"
                )
                continue

            document_id = document.get("document_id")

            if not document_id:
                print(
                    f"Skipping {path.name}: "
                    f"missing document_id"
                )
                continue

            chunks = document.get("chunks")

            if not isinstance(chunks, list):
                print(
                    f"Skipping {path.name}: "
                    f"'chunks' is not a list"
                )
                continue

            valid_document_chunks = 0

            for chunk in chunks:

                if not isinstance(chunk, dict):
                    continue

                chunk_id = chunk.get("chunk_id")
                chunk_number = chunk.get("chunk_number")
                text = chunk.get("text")

                if not chunk_id:
                    raise ValueError(
                        f"{path.name}: chunk is missing chunk_id"
                    )

                if chunk_number is None:
                    raise ValueError(
                        f"{path.name}: "
                        f"{chunk_id} is missing chunk_number"
                    )

                if not isinstance(text, str) or not text.strip():
                    continue

                expected_chunk_id = (
                    f"{document_id}_chunk_{chunk_number}"
                )

                if chunk_id != expected_chunk_id:
                    raise ValueError(
                        "Canonical chunk ID mismatch: "
                        f"expected '{expected_chunk_id}', "
                        f"got '{chunk_id}'"
                    )

                if chunk_id in seen_chunk_ids:
                    print(
                        f"Skipping duplicate chunk: {chunk_id}"
                    )
                    continue

                normalized_chunk = dict(chunk)

                # Ensure document-level metadata is preserved even if
                # an older chunk does not contain it.
                normalized_chunk.setdefault(
                    "document_id",
                    document_id,
                )

                normalized_chunk.setdefault(
                    "title",
                    document.get("title"),
                )

                normalized_chunk.setdefault(
                    "doi",
                    document.get("doi"),
                )

                normalized_chunk.setdefault(
                    "publication_year",
                    document.get("publication_year"),
                )

                normalized_chunk.setdefault(
                    "filename",
                    document.get("filename"),
                )

                self.chunks.append(normalized_chunk)
                seen_chunk_ids.add(chunk_id)

                valid_document_chunks += 1

            if valid_document_chunks:
                self.documents[document_id] = {
                    "document_id": document_id,
                    "filename": document.get("filename"),
                    "title": document.get("title"),
                    "abstract": document.get("abstract"),
                    "doi": document.get("doi"),
                    "publication_year": document.get(
                        "publication_year"
                    ),
                    "chunk_count": valid_document_chunks,
                    "source_file": str(path),
                }

    # ------------------------------------------------------------------
    # Tokenization
    # ------------------------------------------------------------------

    @staticmethod
    def _tokenize(text: str) -> List[str]:
        """
        Deterministic lightweight tokenizer.

        Lowercases text and keeps alphanumeric terms.
        """

        return re.findall(
            r"\b[a-zA-Z0-9]+\b",
            text.lower(),
        )

    # ------------------------------------------------------------------
    # Search
    # ------------------------------------------------------------------

    def search(
        self,
        query: str,
        top_k: int = 10,
    ) -> List[Dict[str, Any]]:
        """
        Search the complete BM25 corpus.

        Returns canonical chunk records with:
            bm25_score
        """

        if not query or not query.strip():
            return []

        if top_k <= 0:
            return []

        query_tokens = self._tokenize(query)

        if not query_tokens:
            return []

        scores = self.bm25.get_scores(query_tokens)

        ranked_indices = sorted(
            range(len(scores)),
            key=lambda i: scores[i],
            reverse=True,
        )

        results: List[Dict[str, Any]] = []

        for index in ranked_indices[:top_k]:
            chunk = dict(self.chunks[index])

            chunk["bm25_score"] = float(
                scores[index]
            )

            results.append(chunk)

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

    # ------------------------------------------------------------------
    # Corpus helpers
    # ------------------------------------------------------------------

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

    # ------------------------------------------------------------------
    # Cleanup
    # ------------------------------------------------------------------

    def close(self) -> None:
        """
        BM25Okapi does not require an explicit close operation.
        Kept for interface compatibility.
        """
        return None