from sentence_transformers import SentenceTransformer


class BGEEmbedder:

    def __init__(
        self,
        model_name: str = "BAAI/bge-m3"
    ):
        self.model_name = model_name

        self.model = SentenceTransformer(
            model_name
        )

    def encode_documents(
        self,
        texts: list[str]
    ) -> list[list[float]]:

        embeddings = self.model.encode(
            texts,
            batch_size=4,
            normalize_embeddings=True,
            show_progress_bar=True
        )

        return embeddings.tolist()

    def encode_query(
        self,
        query: str
    ) -> list[float]:

        embedding = self.model.encode(
            query,
            normalize_embeddings=True
        )

        return embedding.tolist()