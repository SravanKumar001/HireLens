import chromadb


class RetrievalStore:
    def __init__(self, persist_directory, embedding_service):
        self.embedding_service = embedding_service
        self.client = chromadb.PersistentClient(path=persist_directory)

    def index_document(self, analysis_id, chunks):
        collection = self.client.get_or_create_collection(
            name=f"analysis_{analysis_id[:8]}",
            metadata={"analysis_id": analysis_id, "hnsw:space": "cosine"},
        )
        if chunks:
            collection.upsert(
                ids=[chunk["id"] for chunk in chunks],
                documents=[chunk["text"] for chunk in chunks],
                embeddings=self.embedding_service.encode([chunk["text"] for chunk in chunks]),
                metadatas=[{
                    "analysis_id": analysis_id,
                    "filename": chunk["filename"],
                    "document_type": chunk["document_type"],
                    "section": chunk["section"],
                    "page": chunk.get("page"),
                } for chunk in chunks],
            )

    def _format_response(self, response):
        results = []
        for ids, docs, metas, distances in zip(
            response["ids"],
            response["documents"],
            response["metadatas"],
            response["distances"],
        ):
            for chunk_id, text, meta, distance in zip(ids, docs, metas, distances):
                results.append({
                    "id": chunk_id,
                    "text": text,
                    "filename": meta["filename"],
                    "section": meta["section"],
                    "document_type": meta["document_type"],
                    "page": meta.get("page"),
                    "distance": distance,
                })
        return results

    def retrieve_for_query(self, analysis_id, query, top_k=3):
        collection = self.client.get_or_create_collection(name=f"analysis_{analysis_id[:8]}")
        count = collection.count()
        if not count or not query.strip():
            return []
        response = collection.query(
            query_embeddings=self.embedding_service.encode(query),
            n_results=min(top_k, count),
            include=["documents", "metadatas", "distances"],
        )
        return self._format_response(response)

    def retrieve(self, analysis_id, jd_chunks, top_k=5):
        if not jd_chunks:
            return []
        query = " ".join(chunk["text"] for chunk in jd_chunks[:3])
        return self.retrieve_for_query(analysis_id, query, top_k)

    def get_chunk(self, analysis_id, chunk_id):
        collection = self.client.get_collection(name=f"analysis_{analysis_id[:8]}")
        response = collection.get(ids=[chunk_id], include=["documents", "metadatas"])
        if not response["ids"]:
            return None
        return {
            "id": chunk_id,
            "text": response["documents"][0],
            "filename": response["metadatas"][0]["filename"],
            "section": response["metadatas"][0]["section"],
            "page": response["metadatas"][0].get("page"),
        }

    def delete_analysis(self, analysis_id):
        name = f"analysis_{analysis_id[:8]}"
        try:
            self.client.delete_collection(name)
        except Exception:
            pass
