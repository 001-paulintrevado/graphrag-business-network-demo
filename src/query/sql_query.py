import re
import time

from src.storage.mysql_store import MySQLStore


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def query_network(person_name: str, hops: int = 2) -> dict:
    person_id = _slug(person_name)
    with MySQLStore() as store:
        start = time.perf_counter()
        if hops == 1:
            network = store.get_network(person_id)
        else:
            network = store.get_network_2hop(person_id)
        latency_ms = (time.perf_counter() - start) * 1000

    return {
        "backend": "mysql",
        "person_id": person_id,
        "hops": hops,
        "connections": network,
        "count": len(network),
        "latency_ms": round(latency_ms, 2),
    }
