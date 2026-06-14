import re
import time

from src.storage.neo4j_store import Neo4jStore


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def query_network(person_name: str, hops: int = 2) -> dict:
    person_id = _slug(person_name)
    with Neo4jStore() as store:
        start = time.perf_counter()
        network = store.get_network(person_id, hops=hops)
        latency_ms = (time.perf_counter() - start) * 1000

    return {
        "backend": "neo4j",
        "person_id": person_id,
        "hops": hops,
        "connections": network,
        "count": len(network),
        "latency_ms": round(latency_ms, 2),
    }
