import hashlib
import os

from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    PointStruct,
    VectorParams,
)
from sentence_transformers import SentenceTransformer

from src.models import ExtractionResult

_PEOPLE_COLLECTION = os.environ.get("QDRANT_COLLECTION_PEOPLE", "people_profiles")
_ARTICLES_COLLECTION = os.environ.get("QDRANT_COLLECTION_ARTICLES", "articles")
_EMBED_MODEL = os.environ.get("EMBEDDING_MODEL", "all-MiniLM-L6-v2")
_EMBED_DIM = int(os.environ.get("EMBEDDING_DIM", "384"))


class QdrantStore:
    def __init__(self):
        self._client = QdrantClient(
            host=os.environ.get("QDRANT_HOST", "localhost"),
            port=int(os.environ.get("QDRANT_PORT", "6333")),
        )
        self._model = SentenceTransformer(_EMBED_MODEL)
        self._ensure_collections()

    def _ensure_collections(self):
        existing = {c.name for c in self._client.get_collections().collections}
        for name in (_PEOPLE_COLLECTION, _ARTICLES_COLLECTION):
            if name not in existing:
                self._client.create_collection(
                    collection_name=name,
                    vectors_config=VectorParams(size=_EMBED_DIM, distance=Distance.COSINE),
                )

    def _embed(self, texts: list[str]) -> list[list[float]]:
        return self._model.encode(texts, show_progress_bar=False).tolist()

    def store(self, result: ExtractionResult) -> None:
        if result.persons:
            texts = [
                f"{p.name}. {p.title or ''}. {p.company or ''}. {p.bio or ''}".strip()
                for p in result.persons
            ]
            vectors = self._embed(texts)
            points = [
                PointStruct(
                    id=int(hashlib.md5(p.id.encode()).hexdigest()[:8], 16),
                    vector=vec,
                    payload={
                        "person_id": p.id,
                        "name": p.name,
                        "title": p.title,
                        "company": p.company,
                        "bio": p.bio,
                    },
                )
                for p, vec in zip(result.persons, vectors)
            ]
            self._client.upsert(collection_name=_PEOPLE_COLLECTION, points=points)

        if result.articles:
            chunk_size = 500
            all_points = []
            for art in result.articles:
                words = art.content.split()
                chunks = [
                    " ".join(words[i : i + chunk_size])
                    for i in range(0, len(words), chunk_size)
                ]
                if not chunks:
                    continue
                vecs = self._embed(chunks)
                for idx, (chunk, vec) in enumerate(zip(chunks, vecs)):
                    chunk_id = int(
                        hashlib.md5(f"{art.id}-{idx}".encode()).hexdigest()[:8], 16
                    )
                    all_points.append(
                        PointStruct(
                            id=chunk_id,
                            vector=vec,
                            payload={
                                "article_id": art.id,
                                "url": art.url,
                                "title": art.title,
                                "chunk_index": idx,
                                "text": chunk,
                            },
                        )
                    )
            if all_points:
                self._client.upsert(collection_name=_ARTICLES_COLLECTION, points=all_points)

    def search_people(self, query: str, top_k: int = 10) -> list[dict]:
        vec = self._embed([query])[0]
        hits = self._client.search(
            collection_name=_PEOPLE_COLLECTION,
            query_vector=vec,
            limit=top_k,
        )
        return [{"score": h.score, **h.payload} for h in hits]

    def search_articles(self, query: str, top_k: int = 5) -> list[dict]:
        vec = self._embed([query])[0]
        hits = self._client.search(
            collection_name=_ARTICLES_COLLECTION,
            query_vector=vec,
            limit=top_k,
        )
        return [{"score": h.score, **h.payload} for h in hits]

    def storage_stats(self) -> dict:
        people_info   = self._client.get_collection(_PEOPLE_COLLECTION)
        articles_info = self._client.get_collection(_ARTICLES_COLLECTION)
        return {
            "people_vectors":   people_info.points_count,
            "article_chunks":   articles_info.points_count,
            "embedding_model":  _EMBED_MODEL,
            "vector_dimension": _EMBED_DIM,
        }
