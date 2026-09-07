import torch

from transformers import (
    AutoTokenizer,
    AutoModelForSequenceClassification
)


class BGEReranker:

    MODEL_NAME = (
        "BAAI/bge-reranker-v2-m3"
    )

    def __init__(
        self,
        device=None
    ):

        # -----------------------------
        # Select device
        # -----------------------------

        if device is None:

            device = (
                "cuda"
                if torch.cuda.is_available()
                else "cpu"
            )

        self.device = device

        print(
            f"Loading reranker on "
            f"{self.device}..."
        )

        # -----------------------------
        # Tokenizer
        # -----------------------------

        self.tokenizer = (
            AutoTokenizer.from_pretrained(
                self.MODEL_NAME
            )
        )

        # -----------------------------
        # Model
        # -----------------------------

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

    # ---------------------------------
    # Score query-document pairs
    # ---------------------------------

    def score_pairs(
        self,
        query: str,
        documents: list[str],
        batch_size: int = 4
    ):

        scores = []

        for start in range(
            0,
            len(documents),
            batch_size
        ):

            batch_documents = documents[
                start:start + batch_size
            ]

            queries = [
                query
                for _ in batch_documents
            ]

            inputs = self.tokenizer(
                queries,
                batch_documents,
                padding=True,
                truncation=True,
                max_length=512,
                return_tensors="pt"
            )

            inputs = {
                key: value.to(
                    self.device
                )
                for key, value in inputs.items()
            }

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

        return scores

    # ---------------------------------
    # Rerank candidates
    # ---------------------------------

    def rerank(
        self,
        query: str,
        candidates: list[dict],
        top_k: int = 5
    ):

        if not candidates:

            return []

        documents = [

            candidate[
                "payload"
            ].get(
                "text",
                ""
            )

            for candidate in candidates

        ]

        scores = self.score_pairs(
            query=query,
            documents=documents
        )

        reranked = []

        for candidate, score in zip(
            candidates,
            scores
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

        reranked.sort(
            key=lambda x:
                x["reranker_score"],
            reverse=True
        )

        return reranked[
            :top_k
        ]