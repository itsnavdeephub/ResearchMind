import torch

from transformers import (
    AutoTokenizer,
    AutoModelForSequenceClassification,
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
    """

    MODEL_NAME = (
        "BAAI/bge-reranker-v2-m3"
    )

    def __init__(
            self,
            device=None,
            batch_size=4,
            max_length=512,
    ):

        # --------------------------------------------------
        # Device
        # --------------------------------------------------

        if device is None:
            device = (
                "cuda"
                if torch.cuda.is_available()
                else "cpu"
            )

        self.device = device
        self.batch_size = batch_size
        self.max_length = max_length

        print(
            f"Loading reranker on "
            f"{self.device}..."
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
            AutoModelForSequenceClassification
            .from_pretrained(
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
            documents: list[str],
            batch_size=None,
    ):
        """
        Score query-document pairs.

        Returns one reranker score for every document.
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

        scores = []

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

                batch_scores = (
                    outputs.logits
                    .view(-1)
                    .float()
                    .cpu()
                    .tolist()
                )

            scores.extend(
                batch_scores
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
    def _get_text(candidate: dict) -> str:
        """
        Extract candidate text while supporting both:

            {"text": "..."}

        and Qdrant-style:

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

        if isinstance(text, str):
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

            if isinstance(text, str):
                return text

        return ""

    # ==========================================================
    # EXTRACT CHUNK ID
    # ==========================================================

    @staticmethod
    def _get_chunk_id(candidate: dict):
        """
        Extract canonical chunk_id from either the normal
        ResearchMind result or a Qdrant payload.
        """

        if not isinstance(candidate, dict):
            return None

        chunk_id = candidate.get(
            "chunk_id"
        )

        if chunk_id:
            return chunk_id

        payload = candidate.get(
            "payload"
        )

        if isinstance(payload, dict):
            return payload.get(
                "chunk_id"
            )

        return None

    # ==========================================================
    # RERANK
    # ==========================================================

    def rerank(
            self,
            query: str,
            candidates: list[dict],
            top_k: int = 5,
    ):
        """
        Rerank hybrid retrieval candidates.

        Input:

            candidates
                ↓
            RRF-ranked chunks

        Output:

            BGE-reranked chunks
        """

        if not query or not query.strip():
            return []

        if not candidates:
            return []

        if top_k <= 0:
            return []

        # --------------------------------------------------
        # Extract candidate texts
        # --------------------------------------------------

        valid_candidates = []
        documents = []

        for candidate in candidates:

            text = self._get_text(
                candidate
            )

            if not text:
                continue

            chunk_id = self._get_chunk_id(
                candidate
            )

            if not chunk_id:
                continue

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

        reranked = []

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
            key=lambda item:
            item["reranker_score"],
            reverse=True,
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
                "model"
        ):
            del self.model

        if hasattr(
                self,
                "tokenizer"
        ):
            del self.tokenizer

        if (
                self.device == "cuda"
                and torch.cuda.is_available()
        ):
            torch.cuda.empty_cache()