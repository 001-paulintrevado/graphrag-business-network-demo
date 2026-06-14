# Backlog

Future work, roughly prioritized. Not started.

## 1. RAG vs GraphRAG comparison across a multi-document corpus

**Goal:** Reuse largely the same surface (storage backends, ingestion, RAG answerer,
benchmark harness) to demonstrate the *value of GraphRAG over naive vector RAG* when
answering questions that span **several documents**.

**Why:** The current demo compares storage backends for network queries. This adds the
orthogonal, higher-value story: that linking entities into a graph beats flat chunk
retrieval when an answer requires stitching facts across documents.

**Shape (what to reuse vs. add):**
- *Reuse:* `qdrant_store` (vector RAG path), `neo4j_store` (graph path), `rag/answerer.py`,
  `benchmark/compare.py` table-output pattern, Claude extraction in `ingestion/extractor.py`.
- *Add:* a multi-document corpus loader (ingest N documents about overlapping entities,
  not just web-search-per-person).
- *Add:* two retrieval modes side by side —
  - **Naive RAG:** top-k vector chunks from Qdrant → Claude.
  - **GraphRAG:** entity/relationship extraction → Neo4j → subgraph retrieval
    (community/neighborhood) → Claude.
- *Add:* a question set requiring **multi-hop / cross-document synthesis**
  (e.g. "what connects person A and person C?" where the link only exists if you
  combine doc 1 and doc 3).

**Metrics to surface (extends existing benchmark):**
- Answer correctness / completeness on multi-hop questions (graph should win).
- Retrieval precision: did naive RAG pull the chunks needed to even answer?
- Token cost of context (graph subgraph vs. dumping many chunks).
- Latency.

**Demo punchline:** questions a flat vector store *cannot* answer because the
connecting fact is split across documents, but GraphRAG can.

## 2. Scale test to actually demonstrate the graph latency advantage

The first real run ("Jensen Huang", 13 relationships / 45 nodes) showed MySQL
~13x *faster* than Neo4j on the network query — the opposite of the thesis —
purely because the dataset is tiny and MySQL's indexed joins dominate at that
size. The graph advantage is asymptotic.

**Add:** a synthetic large-graph generator (10k+ persons, 100k+ edges) and a
deep-hop query set (3-4 hops) so the benchmark can show the crossover point
where graph traversal overtakes recursive CTE joins on latency. Without this,
the demo currently *undercuts* the latency claim.

## 3. Extraction precision (relationship false positives)

Claude currently treats "mentioned in the same article" as "interacts with",
so journalists, podcasters, and analysts (e.g. a "Breaking News Writer",
Lex Fridman) get extracted as business contacts. Tighten the extraction prompt
to require an actual stated business interaction, and/or add a person-type
filter (exclude media/press roles from the INTERACTS_WITH graph).

## 4. Extraction robustness — JSON truncation

The extractor caps Claude at `max_tokens=2048`; a content-rich article overran
it and the response was truncated mid-JSON ("Unterminated string"), so the
whole article was dropped. Fix: raise `max_tokens`, request tool/structured
output instead of free-form JSON, or add a JSON-repair/retry path.

## 5. `relationships` table needs a uniqueness constraint

`src/storage/mysql_store.py` inserts into `relationships` with a plain INSERT
and the table has no unique key, so re-running ingest duplicates rows. Add a
unique constraint (person1_id, person2_id, relationship_type) + INSERT ...
ON DUPLICATE KEY UPDATE, mirroring how Neo4j's MERGE already dedupes.
