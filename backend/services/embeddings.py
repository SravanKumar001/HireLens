class EmbeddingService:
    model_name = "all-MiniLM-L6-v2"

    def __init__(self, *, download=False):
        from sentence_transformers import SentenceTransformer

        self.model = SentenceTransformer(self.model_name, local_files_only=not download)

    def encode(self, texts):
        if isinstance(texts, str):
            texts = [texts]
        return self.model.encode(texts, normalize_embeddings=True).tolist()


if __name__ == "__main__":
    EmbeddingService(download=True)
    print("The local embedding model is ready.")
