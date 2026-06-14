import time

from src.storage.qdrant_store import QdrantStore


def query_network(person_name: str, top_k: int = 10) -> dict:
    with_store = QdrantStore()
    query = f"business connections and colleagues of {person_name}"

    start = time.perf_counter()
    people_hits = with_store.search_people(query, top_k=top_k)
    article_hits = with_store.search_articles(
        f"{person_name} business partner investor board member", top_k=5
    )
    latency_ms = (time.perf_counter() - start) * 1000

    connections = [
        {
            "id": h["person_id"],
            "name": h["name"],
            "title": h.get("title"),
            "score": round(h["score"], 4),
        }
        for h in people_hits
        if h.get("name", "").lower() != person_name.lower()
    ]

    return {
        "backend": "qdrant",
        "person_name": person_name,
        "connections": connections,
        "article_context": article_hits,
        "count": len(connections),
        "latency_ms": round(latency_ms, 2),
    }
