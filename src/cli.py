"""
GraphRAG Business Network Demo
Usage:
  python -m src.cli ingest "Elon Musk"
  python -m src.cli query  "Elon Musk"
  python -m src.cli bench  "Elon Musk"
"""
import os

import typer
from dotenv import load_dotenv
from rich.console import Console

load_dotenv()

app = typer.Typer(
    name="graphrag-demo",
    help="GraphRAG business network demo: Neo4j vs MySQL vs Qdrant",
    add_completion=False,
)
console = Console()


@app.command()
def ingest(
    person: str = typer.Argument(..., help="Full name of the business person to research"),
    max_results: int = typer.Option(10, "--max-results", "-n", help="Max web search results"),
):
    """Fetch web articles, extract entities, and store in all three backends."""
    from src.ingestion import pipeline
    from src.storage.mysql_store import MySQLStore
    from src.storage.neo4j_store import Neo4jStore
    from src.storage.qdrant_store import QdrantStore

    result = pipeline.run(person, max_search_results=max_results)

    console.print("[bold cyan]Storing in Neo4j...[/]")
    with Neo4jStore() as neo:
        neo.setup_constraints()
        neo.store(result)
    console.print("[green]  ✓ Neo4j[/]")

    console.print("[bold cyan]Storing in MySQL...[/]")
    with MySQLStore() as my:
        my.store(result)
    console.print("[green]  ✓ MySQL[/]")

    console.print("[bold cyan]Storing in Qdrant (embedding)...[/]")
    qdrant = QdrantStore()
    qdrant.store(result)
    console.print("[green]  ✓ Qdrant[/]")

    console.print("\n[bold green]Ingestion complete.[/]")


@app.command()
def query(
    person: str = typer.Argument(..., help="Person name to look up"),
    hops: int = typer.Option(2, "--hops", "-h", help="Graph traversal depth"),
    backend: str = typer.Option("all", "--backend", "-b", help="neo4j | mysql | qdrant | all"),
):
    """Query business connections for a person from one or all backends."""
    from src.query import graph_query, sql_query, vector_query

    backends = ["neo4j", "mysql", "qdrant"] if backend == "all" else [backend]

    for b in backends:
        console.rule(f"[bold]{b.upper()}[/]")
        if b == "neo4j":
            r = graph_query.query_network(person, hops=hops)
        elif b == "mysql":
            r = sql_query.query_network(person, hops=hops)
        else:
            r = vector_query.query_network(person)

        console.print(f"  Found {r['count']} connections in {r['latency_ms']:.1f}ms")
        for conn in r.get("connections", [])[:10]:
            name  = conn.get("name", conn.get("id", "?"))
            title = conn.get("title") or ""
            hop   = conn.get("hops", "")
            score = conn.get("score", "")
            detail = f"hop {hop}" if hop else f"score {score:.3f}" if score else ""
            console.print(f"    • {name} {f'({title})' if title else ''} {detail}".strip())


@app.command()
def bench(
    person: str = typer.Argument(..., help="Person name to benchmark"),
    hops: int = typer.Option(2, "--hops", "-h"),
    runs: int = typer.Option(3, "--runs", "-r", help="Query repetitions for latency averaging"),
    skip_rag: bool = typer.Option(False, "--skip-rag", help="Skip RAG answer comparison"),
):
    """Run a full benchmark comparison across all three backends."""
    from src.benchmark.compare import run_comparison
    run_comparison(person, hops=hops, runs=runs, skip_rag=skip_rag)


if __name__ == "__main__":
    app()
