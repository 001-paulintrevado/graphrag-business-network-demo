"""
Compare Neo4j vs MySQL vs Qdrant across latency, richness, storage, and RAG quality.
"""
import time
from typing import Optional

import pandas as pd
from rich.console import Console
from rich.table import Table

from src.query import graph_query, sql_query, vector_query
from src.rag import answerer
from src.rag.context_builder import (
    build_graph_context,
    build_sql_context,
    build_vector_context,
)
from src.storage.mysql_store import MySQLStore
from src.storage.neo4j_store import Neo4jStore
from src.storage.qdrant_store import QdrantStore

console = Console()


def run_comparison(
    person_name: str,
    hops: int = 2,
    runs: int = 3,
    skip_rag: bool = False,
) -> dict:
    console.rule(f"[bold]Benchmark: {person_name}[/]")

    # ── Query latency (average over `runs`) ─────────────────────
    console.print("\n[bold cyan]1. Query Latency[/]")

    neo4j_latencies, mysql_latencies, qdrant_latencies = [], [], []
    neo4j_result = mysql_result = qdrant_result = None

    for i in range(runs):
        nr = graph_query.query_network(person_name, hops=hops)
        mr = sql_query.query_network(person_name, hops=hops)
        qr = vector_query.query_network(person_name)
        neo4j_latencies.append(nr["latency_ms"])
        mysql_latencies.append(mr["latency_ms"])
        qdrant_latencies.append(qr["latency_ms"])
        if i == 0:
            neo4j_result, mysql_result, qdrant_result = nr, mr, qr

    latency_table = Table(title="Query Latency (ms)", show_header=True)
    latency_table.add_column("Backend")
    latency_table.add_column("Min", justify="right")
    latency_table.add_column("Avg", justify="right")
    latency_table.add_column("Max", justify="right")
    for label, lats in [("Neo4j", neo4j_latencies), ("MySQL", mysql_latencies), ("Qdrant", qdrant_latencies)]:
        latency_table.add_row(
            label,
            f"{min(lats):.1f}",
            f"{sum(lats)/len(lats):.1f}",
            f"{max(lats):.1f}",
        )
    console.print(latency_table)

    # ── Result richness ──────────────────────────────────────────
    console.print("\n[bold cyan]2. Result Richness[/]")
    richness_table = Table(title="Network Connections Found", show_header=True)
    richness_table.add_column("Backend")
    richness_table.add_column("Connections", justify="right")
    richness_table.add_column("Notes")
    richness_table.add_row("Neo4j", str(neo4j_result["count"]), f"{hops}-hop graph traversal")
    richness_table.add_row("MySQL", str(mysql_result["count"]), f"{hops}-hop recursive CTE")
    richness_table.add_row("Qdrant", str(qdrant_result["count"]), "semantic similarity search")
    console.print(richness_table)

    # ── Storage stats ────────────────────────────────────────────
    console.print("\n[bold cyan]3. Storage Stats[/]")
    with Neo4jStore() as neo_store:
        neo_stats = neo_store.storage_stats()
    with MySQLStore() as my_store:
        my_stats = my_store.storage_stats()
    qdrant_stats = QdrantStore().storage_stats()

    storage_table = Table(title="Storage Footprint", show_header=True)
    storage_table.add_column("Backend")
    storage_table.add_column("Metric")
    storage_table.add_column("Value", justify="right")

    storage_table.add_row("Neo4j", "Total nodes", str(neo_stats["total_nodes"]))
    storage_table.add_row("Neo4j", "Total edges", str(neo_stats["total_edges"]))
    storage_table.add_row("Neo4j", "Relationship edges", str(neo_stats["relationships"]))
    storage_table.add_row("MySQL", "Persons rows", str(my_stats["persons"]))
    storage_table.add_row("MySQL", "Companies rows", str(my_stats["companies"]))
    storage_table.add_row("MySQL", "Relationships rows", str(my_stats["relationships"]))
    storage_table.add_row("MySQL", "Total rows (all tables)", str(
        sum(v for v in my_stats.values() if isinstance(v, int))
    ))
    storage_table.add_row("Qdrant", "People vectors", str(qdrant_stats["people_vectors"]))
    storage_table.add_row("Qdrant", "Article chunks", str(qdrant_stats["article_chunks"]))
    storage_table.add_row("Qdrant", "Embedding dim", str(qdrant_stats["vector_dimension"]))
    console.print(storage_table)

    # ── RAG answer quality ───────────────────────────────────────
    rag_results = {}
    if not skip_rag:
        console.print("\n[bold cyan]4. RAG Answer Quality[/]")

        graph_ctx   = build_graph_context(person_name, neo4j_result["connections"])
        sql_ctx     = build_sql_context(person_name, mysql_result["connections"])
        vector_ctx  = build_vector_context(person_name, qdrant_result)

        for label, ctx in [("neo4j", graph_ctx), ("mysql", sql_ctx), ("qdrant", vector_ctx)]:
            console.print(f"  Asking Claude with [bold]{label}[/] context...")
            rag = answerer.answer(person_name, ctx, label)
            rag_results[label] = rag
            console.print(f"    Tokens: {rag['total_tokens']}  |  Latency: {rag['latency_ms']:.0f}ms")

        rag_table = Table(title="RAG: Token Usage & Latency", show_header=True)
        rag_table.add_column("Backend")
        rag_table.add_column("Input tokens", justify="right")
        rag_table.add_column("Output tokens", justify="right")
        rag_table.add_column("Total tokens", justify="right")
        rag_table.add_column("LLM latency (ms)", justify="right")
        for label, rag in rag_results.items():
            rag_table.add_row(
                label,
                str(rag["input_tokens"]),
                str(rag["output_tokens"]),
                str(rag["total_tokens"]),
                f"{rag['latency_ms']:.0f}",
            )
        console.print(rag_table)

        # Print actual answers
        for label, rag in rag_results.items():
            console.print(f"\n[bold underline]Answer ({label}):[/]")
            console.print(rag["answer"])

    return {
        "latency": {
            "neo4j_avg_ms": sum(neo4j_latencies) / len(neo4j_latencies),
            "mysql_avg_ms": sum(mysql_latencies) / len(mysql_latencies),
            "qdrant_avg_ms": sum(qdrant_latencies) / len(qdrant_latencies),
        },
        "richness": {
            "neo4j_connections": neo4j_result["count"],
            "mysql_connections": mysql_result["count"],
            "qdrant_connections": qdrant_result["count"],
        },
        "storage": {
            "neo4j": neo_stats,
            "mysql": my_stats,
            "qdrant": qdrant_stats,
        },
        "rag": rag_results,
    }
