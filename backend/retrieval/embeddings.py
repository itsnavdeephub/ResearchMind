import threading

from sentence_transformers import SentenceTransformer


class BGEEmbedder:
    """Thread-safe BGE-M3 embedder with process-wide model caching."""

    _model_cache: dict[str, SentenceTransformer] = {}
    _model_locks: dict[str, threading.Lock] = {}
    _cache_lock = threading.Lock()

    def __init__(
        self,
        model_name: str = "BAAI/bge-m3"
    ):
        self.model_name = model_name
        with BGEEmbedder._cache_lock:
            if model_name not in BGEEmbedder._model_cache:
                BGEEmbedder._model_cache[model_name] = SentenceTransformer(
                    model_name
                )
                BGEEmbedder._model_locks[model_name] = threading.Lock()
            self.model = BGEEmbedder._model_cache[model_name]
            self._infer_lock = BGEEmbedder._model_locks[model_name]

    def encode_documents(
        self,
        texts: list[str]
    ) -> list[list[float]]:
        with self._infer_lock:
            embeddings = self.model.encode(
                texts,
                batch_size=4,
                normalize_embeddings=True,
                show_progress_bar=False
            )

        return embeddings.tolist()

    def encode_query(
        self,
        query: str
    ) -> list[float]:
        with self._infer_lock:
            embedding = self.model.encode(
                query,
                normalize_embeddings=True
            )

        return embedding.tolist()