import json
import re
from pathlib import Path

from rank_bm25 import BM25Okapi


class BM25Retriever:

    def __init__(
        self,
        embeddings_file: str
    ):

        self.embeddings_file = Path(
            embeddings_file
        )

        self.chunks = []

        self.bm25 = None

        self._load_chunks()

        self._build_index()

    # ---------------------------------
    # Load chunks
    # ---------------------------------

    def _load_chunks(self):

        if not self.embeddings_file.exists():

            raise FileNotFoundError(
                f"File not found: "
                f"{self.embeddings_file}"
            )

        with open(
            self.embeddings_file,
            "r",
            encoding="utf-8"
        ) as file:

            self.chunks = json.load(
                file
            )

        print(
            f"Loaded {len(self.chunks)} chunks."
        )

    # ---------------------------------
    # Tokenization
    # ---------------------------------

    @staticmethod
    def tokenize(
        text: str
    ):

        text = text.lower()

        tokens = re.findall(
            r"\b[a-zA-Z0-9][a-zA-Z0-9_.-]*\b",
            text
        )

        return tokens

    # ---------------------------------
    # Build BM25 index
    # ---------------------------------

    def _build_index(self):

        tokenized_documents = [

            self.tokenize(
                chunk["text"]
            )

            for chunk in self.chunks

        ]

        self.bm25 = BM25Okapi(
            tokenized_documents
        )

        print(
            "BM25 index created."
        )

    # ---------------------------------
    # Search
    # ---------------------------------

    def search(
        self,
        query: str,
        top_k: int = 5
    ):

        query_tokens = self.tokenize(
            query
        )

        scores = self.bm25.get_scores(
            query_tokens
        )

        ranked_indices = sorted(
            range(len(scores)),
            key=lambda i: scores[i],
            reverse=True
        )

        results = []

        for index in ranked_indices[
            :top_k
        ]:

            chunk = self.chunks[
                index
            ]

            results.append({

                "score": float(
                    scores[index]
                ),

                "chunk": chunk

            })

        return results