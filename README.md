# GraphRAG Business Network Demo

Research any public business person and map their professional network using open web search.
Compares three storage backends — **Neo4j** (graph), **MySQL** (relational), **Qdrant** (vector) —
across query latency, result richness, storage footprint, and RAG answer quality.

## Architecture

```
Web Search (Tavily)
        │
        ▼
Entity Extraction (Claude claude-sonnet-4-6)
        │
   ┌────┴────────────────┐
   ▼                     ▼                     ▼
Neo4j                 MySQL                 Qdrant
(graph traversal)    (recursive CTE JOINs)  (vector similarity)
   │                     │                     │
   └─────────────────────┴─────────────────────┘
                          │
                    RAG Context Builder
                          │
                    Claude claude-sonnet-4-6
                          │
                    Benchmark Report
```

## Quickstart

### 1. Prerequisites
- Docker Desktop running
- Python 3.12+
- Anthropic API key
- Tavily API key (free tier at tavily.com)

### 2. Setup

```bash
cd graphrag-demo

# Copy and fill in API keys
cp .env.example .env
# Edit .env: set ANTHROPIC_API_KEY and TAVILY_API_KEY

# Start all databases
docker compose up -d

# Create virtual environment and install deps
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 3. Ingest a person

```bash
python -m src.cli ingest "Jensen Huang"
```

This will:
1. Search the web for 10 articles about Jensen Huang
2. Use Claude to extract people, companies, and relationships
3. Store everything in Neo4j, MySQL, and Qdrant

### 4. Query their network

```bash
# All backends
python -m src.cli query "Jensen Huang"

# Single backend, 1-hop only
python -m src.cli query "Jensen Huang" --backend neo4j --hops 1
```

### 5. Run the full benchmark

```bash
python -m src.cli bench "Jensen Huang"
```

Outputs four comparison tables:
- **Query Latency**: min/avg/max ms across 3 runs
- **Result Richness**: number of connections found per backend
- **Storage Footprint**: nodes/edges/rows/vectors stored
- **RAG Answer Quality**: Claude's answer from each backend's context + token cost

## Why Graph Wins

| Dimension | Neo4j | MySQL | Qdrant |
|-----------|-------|-------|--------|
| Multi-hop traversal | Native Cypher, O(hops) | Recursive CTEs, expensive at scale | Not native (similarity only) |
| Relationship types | First-class edge properties | Extra JOIN table | Metadata filtering |
| 2nd-degree discovery | Trivial | Possible but slow | Approximate |
| Query expressiveness | Cypher path patterns | SQL with CTEs | Semantic proximity |
| Schema flexibility | Schema-optional | Rigid schema | No schema |

## Database UIs

After `docker compose up -d`:
- **Neo4j Browser**: http://localhost:7474 (user: neo4j / pw: graphragdemo)
- **Qdrant Dashboard**: http://localhost:6333/dashboard
- **MySQL**: connect via any MySQL client on localhost:3306

## Project Structure

```
graphrag-demo/
├── docker-compose.yml          # Qdrant + Neo4j + MySQL
├── requirements.txt
├── .env.example
├── scripts/
│   └── mysql_init.sql          # Schema DDL
└── src/
    ├── models.py               # Pydantic data models
    ├── cli.py                  # CLI entry point
    ├── ingestion/
    │   ├── search.py           # Tavily web search
    │   ├── extractor.py        # Claude entity extraction
    │   └── pipeline.py         # Orchestration
    ├── storage/
    │   ├── neo4j_store.py
    │   ├── mysql_store.py
    │   └── qdrant_store.py
    ├── query/
    │   ├── graph_query.py      # Cypher traversal
    │   ├── sql_query.py        # SQL JOIN / recursive CTE
    │   └── vector_query.py     # Qdrant semantic search
    ├── rag/
    │   ├── context_builder.py  # Format context per backend
    │   └── answerer.py         # Claude RAG answering
    └── benchmark/
        └── compare.py          # Full comparison runner
```
