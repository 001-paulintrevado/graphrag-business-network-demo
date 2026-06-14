def build_graph_context(person_name: str, network: list[dict]) -> str:
    if not network:
        return f"No connections found for {person_name} in the graph database."

    lines = [f"Business network of {person_name} (from Neo4j graph traversal):\n"]
    for conn in network:
        hops = conn.get("hops", "?")
        name = conn.get("name", conn.get("id", "Unknown"))
        title = conn.get("title") or "Unknown role"
        lines.append(f"  • {name} ({title}) — {hops} degree(s) of separation")
    return "\n".join(lines)


def build_sql_context(person_name: str, network: list[dict]) -> str:
    if not network:
        return f"No connections found for {person_name} in the relational database."

    lines = [f"Business network of {person_name} (from MySQL relational JOIN):\n"]
    for conn in network:
        name = conn.get("name", conn.get("id", "Unknown"))
        title = conn.get("title") or "Unknown role"
        rel_type = conn.get("relationship_type", "")
        confidence = conn.get("confidence", "")
        hops = conn.get("hops", "1")
        detail = f"{rel_type}, confidence={confidence}" if rel_type else ""
        lines.append(f"  • {name} ({title}) — hop {hops} {detail}".strip())
    return "\n".join(lines)


def build_vector_context(person_name: str, result: dict) -> str:
    lines = [f"Semantically similar profiles & article excerpts for {person_name}:\n"]

    connections = result.get("connections", [])
    if connections:
        lines.append("Related people (vector similarity search):")
        for conn in connections:
            name = conn.get("name", "Unknown")
            title = conn.get("title") or ""
            score = conn.get("score", 0)
            lines.append(f"  • {name} {f'({title})' if title else ''} — similarity {score:.3f}")

    articles = result.get("article_context", [])
    if articles:
        lines.append("\nRelevant article excerpts:")
        for art in articles[:3]:
            title = art.get("title", "Untitled")
            text = art.get("text", "")[:200]
            lines.append(f"  [{title}] {text}...")

    return "\n".join(lines)
