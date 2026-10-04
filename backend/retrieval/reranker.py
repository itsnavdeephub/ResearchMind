
from __future__ import annotations

from typing import Any, Dict, List, Optional

import torch
from transformers import (
    AutoModelForSequenceClassification,
    AutoTokenizer,
)


class BGEReranker:
    """
    BGE cross-encoder reranker.

    The reranker does NOT perform retrieval.

    It receives a relatively small candidate set from the
    hybrid retriever and scores:

        query <-> candidate text

    using:

        BAAI/bge-reranker-v2-m3

    Expected candidate format:

        {
            "document_id": "...",
            "chunk_id": "...",
            "chunk_number": 0,
            "text": "...",
            "rrf_score": ...,
            "dense_score": ...,
            "bm25_score": ...
        }

    The reranker preserves the original candidate metadata and
    adds:

        reranker_score
    """

    MODEL_NAME = "BAAI/bge-reranker-v2-m3"

    def __init__(
        self,
        device: Optional[str] = None,
        batch_size: int = 4,
        max_length: int = 512,
    ):
        if batch_size <= 0:
            raise ValueError(
                "batch_size must be greater than zero."
            )

        if max_length <= 0:
            raise ValueError(
                "max_length must be greater than zero."
            )

        # --------------------------------------------------
        # Device
        # --------------------------------------------------

        if device is None:
            device = (
                "cuda"
                if torch.cuda.is_available()
                else "cpu"
            )

        if device not in {"cpu", "cuda"}:
            raise ValueError(
                "device must be either 'cpu', 'cuda', or None."
            )

        if device == "cuda" and not torch.cuda.is_available():
            raise RuntimeError(
                "CUDA was requested, but CUDA is not available."
            )

        self.device = device
        self.batch_size = batch_size
        self.max_length = max_length

        print(
            f"Loading reranker on {self.device}..."
        )

        # --------------------------------------------------
        # Tokenizer
        # --------------------------------------------------

        self.tokenizer = (
            AutoTokenizer.from_pretrained(
                self.MODEL_NAME
            )
        )

        # --------------------------------------------------
        # Model
        # --------------------------------------------------

        self.model = (
            AutoModelForSequenceClassification.from_pretrained(
                self.MODEL_NAME
            )
        )

        self.model.to(
            self.device
        )

        self.model.eval()

        print(
            "BGE reranker loaded."
        )

    # ==========================================================
    # SCORE QUERY-DOCUMENT PAIRS
    # ==========================================================

    def score_pairs(
        self,
        query: str,
        documents: List[str],
        batch_size: Optional[int] = None,
    ) -> List[float]:
        """
        Score query-document pairs.

        Returns exactly one reranker score for every document.
        """

        if not query or not query.strip():
            raise ValueError(
                "Query cannot be empty."
            )

        if not documents:
            return []

        if batch_size is None:
            batch_size = self.batch_size

        if batch_size <= 0:
            raise ValueError(
                "batch_size must be greater than zero."
            )

        scores: List[float] = []

        # --------------------------------------------------
        # Process in batches
        # --------------------------------------------------

        for start in range(
            0,
            len(documents),
            batch_size,
        ):

            batch_documents = documents[
                start:start + batch_size
            ]

            queries = [
                query
                for _ in batch_documents
            ]

            # --------------------------------------------------
            # Tokenize query-document pairs
            # --------------------------------------------------

            inputs = self.tokenizer(
                queries,
                batch_documents,
                padding=True,
                truncation=True,
                max_length=self.max_length,
                return_tensors="pt",
            )

            # --------------------------------------------------
            # Move tensors to device
            # --------------------------------------------------

            inputs = {
                key: value.to(self.device)
                for key, value in inputs.items()
            }

            # --------------------------------------------------
            # Inference
            # --------------------------------------------------

            with torch.no_grad():
                outputs = self.model(
                    **inputs
                )

            logits = outputs.logits

            # BGE reranker normally returns one logit
            # per query-document pair.
            if logits.ndim == 2 and logits.shape[1] == 1:
                batch_scores = (
                    logits[:, 0]
                    .float()
                    .cpu()
                    .tolist()
                )

            else:
                batch_scores = (
                    logits
                    .view(-1)
                    .float()
                    .cpu()
                    .tolist()
                )

            scores.extend(
                float(score)
                for score in batch_scores
            )

        # --------------------------------------------------
        # Safety check
        # --------------------------------------------------

        if len(scores) != len(documents):
            raise RuntimeError(
                "Reranker score count does not match "
                "document count. "
                f"Documents: {len(documents)}, "
                f"Scores: {len(scores)}"
            )

        return scores

    # ==========================================================
    # EXTRACT TEXT
    # ==========================================================

    @staticmethod
    def _get_text(
        candidate: Dict[str, Any],
    ) -> str:
        """
        Extract candidate text.

        Supports:

            {"text": "..."}

        and:

            {"payload": {"text": "..."}}
        """

        if not isinstance(candidate, dict):
            return ""

        # --------------------------------------------------
        # Canonical ResearchMind format
        # --------------------------------------------------

        text = candidate.get(
            "text"
        )

        if isinstance(text, str) and text.strip():
            return text

        # --------------------------------------------------
        # Qdrant payload format
        # --------------------------------------------------

        payload = candidate.get(
            "payload"
        )

        if isinstance(payload, dict):

            text = payload.get(
                "text"
            )

            if isinstance(text, str) and text.strip():
                return text

        return ""

    # ==========================================================
    # EXTRACT CHUNK ID
    # ==========================================================

    @staticmethod
    def _get_chunk_id(
        candidate: Dict[str, Any],
    ) -> Optional[str]:
        """
        Extract canonical chunk_id.
        """

        if not isinstance(candidate, dict):
            return None

        chunk_id = candidate.get(
            "chunk_id"
        )

        if chunk_id:
            return str(chunk_id)

        payload = candidate.get(
            "payload"
        )

        if isinstance(payload, dict):

            chunk_id = payload.get(
                "chunk_id"
            )

            if chunk_id:
                return str(chunk_id)

        return None

    # ==========================================================
    # VALIDATE CANDIDATE
    # ==========================================================

    @staticmethod
    def _validate_candidate(
        candidate: Dict[str, Any],
    ) -> bool:
        """
        Validate the canonical ResearchMind candidate.

        Required:

            document_id
            chunk_id
            chunk_number
            text
        """

        if not isinstance(candidate, dict):
            return False

        document_id = candidate.get(
            "document_id"
        )

        chunk_id = candidate.get(
            "chunk_id"
        )

        chunk_number = candidate.get(
            "chunk_number"
        )

        text = candidate.get(
            "text"
        )

        if not document_id:
            return False

        if not chunk_id:
            return False

        if chunk_number is None:
            return False

        if not isinstance(text, str):
            return False

        if not text.strip():
            return False

        expected_chunk_id = (
            f"{document_id}_chunk_{chunk_number}"
        )

        if str(chunk_id) != expected_chunk_id:
            raise ValueError(
                "Canonical chunk ID mismatch.\n"
                f"Expected: {expected_chunk_id}\n"
                f"Received: {chunk_id}"
            )

        return True

    # ==========================================================
    # RERANK
    # ==========================================================

    def rerank(
        self,
        query: str,
        candidates: List[Dict[str, Any]],
        top_k: int = 5,
    ) -> List[Dict[str, Any]]:
        """
        Rerank hybrid retrieval candidates.

        Input:

            Hybrid/RRF candidates

        Processing:

            candidate text
                 ↓
            BGE cross-encoder
                 ↓
            reranker score
                 ↓
            descending sort

        Output:

            Top-k reranked candidates.

        Original candidate metadata is preserved.
        """

        if not query or not query.strip():
            return []

        if not candidates:
            return []

        if top_k <= 0:
            return []

        # --------------------------------------------------
        # Extract valid candidates
        # --------------------------------------------------

        valid_candidates: List[
            Dict[str, Any]
        ] = []

        documents: List[str] = []

        seen_chunk_ids = set()

        for candidate in candidates:

            if not isinstance(candidate, dict):
                continue

            # Validate canonical identity.
            if not self._validate_candidate(
                candidate
            ):
                continue

            chunk_id = self._get_chunk_id(
                candidate
            )

            if not chunk_id:
                continue

            # Prevent duplicate chunks from entering
            # the reranker.
            if chunk_id in seen_chunk_ids:
                continue

            text = self._get_text(
                candidate
            )

            if not text:
                continue

            seen_chunk_ids.add(
                chunk_id
            )

            valid_candidates.append(
                candidate
            )

            documents.append(
                text
            )

        if not valid_candidates:
            return []

        # --------------------------------------------------
        # Score candidates
        # --------------------------------------------------

        scores = self.score_pairs(
            query=query,
            documents=documents,
        )

        if len(scores) != len(valid_candidates):
            raise RuntimeError(
                "Number of reranker scores does not "
                "match number of valid candidates."
            )

        # --------------------------------------------------
        # Attach reranker score
        # --------------------------------------------------

        reranked: List[
            Dict[str, Any]
        ] = []

        for candidate, score in zip(
            valid_candidates,
            scores,
        ):

            item = dict(
                candidate
            )

            item[
                "reranker_score"
            ] = float(score)

            reranked.append(
                item
            )

        # --------------------------------------------------
        # Sort by reranker score
        # --------------------------------------------------

        reranked.sort(
            key=lambda item: (
                -item["reranker_score"],
                str(item["chunk_id"]),
            )
        )

        return reranked[:top_k]

    # ==========================================================
    # CLOSE
    # ==========================================================

    def close(self):
        """
        Release model resources where possible.
        """

        if hasattr(
            self,
            "model",
        ):
            del self.model

        if hasattr(
            self,
            "tokenizer",
        ):
            del self.tokenizer

        if (
            getattr(
                self,
                "device",
                None,
            ) == "cuda"
            and torch.cuda.is_available()
        ):
            torch.cuda.empty_cache()

