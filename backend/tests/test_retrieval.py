from services.retrieval import RetrievalStore


class FixedEmbeddings:
    def encode(self, texts):
        if isinstance(texts, str):
            texts = [texts]
        return [[1.0, 0.0] for _ in texts]


def chunk(chunk_id, text):
    return {
        "id": chunk_id,
        "text": text,
        "filename": f"{chunk_id}.txt",
        "document_type": "resume",
        "section": "Experience",
        "page": None,
    }


def test_full_analysis_ids_prevent_collection_collisions_and_cross_deletion(tmp_path):
    store = RetrievalStore(str(tmp_path / "chroma"), FixedEmbeddings())
    first_id = "12345678-0000-0000-0000-000000000001"
    second_id = "12345678-0000-0000-0000-000000000002"
    first_chunk = chunk("first-chunk", "First account evidence")
    second_chunk = chunk("second-chunk", "Second account evidence")

    store.index_document(first_id, [first_chunk])
    store.index_document(second_id, [second_chunk])

    assert store.retrieve_for_query(first_id, "evidence")[0]["text"] == first_chunk["text"]
    assert store.retrieve_for_query(second_id, "evidence")[0]["text"] == second_chunk["text"]
    store.delete_analysis(first_id)
    assert store.retrieve_for_query(first_id, "evidence") == []
    assert store.retrieve_for_query(second_id, "evidence")[0]["text"] == second_chunk["text"]


def test_legacy_collection_is_used_only_for_its_recorded_analysis(tmp_path):
    store = RetrievalStore(str(tmp_path / "chroma"), FixedEmbeddings())
    legacy_id = "legacy01-0000-0000-0000-000000000001"
    other_id = "legacy01-0000-0000-0000-000000000002"
    legacy_chunk = chunk("legacy-chunk", "Legacy resume evidence")
    collection = store.client.get_or_create_collection(
        name="analysis_legacy01",
        metadata={"analysis_id": legacy_id, "hnsw:space": "cosine"},
    )
    collection.upsert(
        ids=[legacy_chunk["id"]],
        documents=[legacy_chunk["text"]],
        embeddings=[[1.0, 0.0]],
        metadatas=[{
            "analysis_id": legacy_id,
            "filename": legacy_chunk["filename"],
            "document_type": legacy_chunk["document_type"],
            "section": legacy_chunk["section"],
            "page": None,
        }],
    )

    assert store.retrieve_for_query(legacy_id, "evidence")[0]["text"] == legacy_chunk["text"]
    assert store.retrieve_for_query(other_id, "evidence") == []
    store.delete_analysis(other_id)
    assert store.retrieve_for_query(legacy_id, "evidence")[0]["text"] == legacy_chunk["text"]
    store.delete_analysis(legacy_id)
    assert store.retrieve_for_query(legacy_id, "evidence") == []
