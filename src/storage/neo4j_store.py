import os

from neo4j import GraphDatabase

from src.models import ExtractionResult


class Neo4jStore:
    def __init__(self):
        self._driver = GraphDatabase.driver(
            os.environ.get("NEO4J_URI", "bolt://localhost:7687"),
            auth=(
                os.environ.get("NEO4J_USER", "neo4j"),
                os.environ.get("NEO4J_PASSWORD", "graphragdemo"),
            ),
        )

    def close(self):
        self._driver.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def setup_constraints(self):
        with self._driver.session() as s:
            s.run("CREATE CONSTRAINT IF NOT EXISTS FOR (p:Person)  REQUIRE p.id IS UNIQUE")
            s.run("CREATE CONSTRAINT IF NOT EXISTS FOR (c:Company) REQUIRE c.id IS UNIQUE")

    def store(self, result: ExtractionResult) -> None:
        with self._driver.session() as s:
            for p in result.persons:
                s.run(
                    """
                    MERGE (n:Person {id: $id})
                    SET n.name  = $name,
                        n.title = $title,
                        n.company = $company,
                        n.bio   = $bio
                    """,
                    id=p.id, name=p.name, title=p.title,
                    company=p.company, bio=p.bio,
                )

            for c in result.companies:
                s.run(
                    """
                    MERGE (n:Company {id: $id})
                    SET n.name        = $name,
                        n.industry    = $industry,
                        n.description = $description
                    """,
                    id=c.id, name=c.name, industry=c.industry,
                    description=c.description,
                )

            for pc in result.person_companies:
                s.run(
                    """
                    MATCH (p:Person  {id: $pid})
                    MATCH (c:Company {id: $cid})
                    MERGE (p)-[r:WORKS_AT {role: $role}]->(c)
                    SET r.since_year = $since_year
                    """,
                    pid=pc.person_id, cid=pc.company_id,
                    role=pc.role or "employee", since_year=pc.since_year,
                )

            for rel in result.relationships:
                s.run(
                    """
                    MERGE (p1:Person {id: $p1id})
                    MERGE (p2:Person {id: $p2id})
                    MERGE (p1)-[r:INTERACTS_WITH {type: $rtype}]->(p2)
                    SET r.context    = $context,
                        r.source_url = $source_url,
                        r.confidence = $confidence
                    """,
                    p1id=rel.person1_id, p2id=rel.person2_id,
                    rtype=rel.relationship_type,
                    context=rel.context, source_url=rel.source_url,
                    confidence=rel.confidence,
                )

    def get_network(self, person_id: str, hops: int = 2) -> list[dict]:
        """Return all persons within `hops` degrees of the target."""
        # Neo4j forbids a parameter in the variable-length bound (`*1..$hops`),
        # so the upper bound must be inlined. Coercing to int keeps it
        # injection-safe.
        hops = int(hops)
        with self._driver.session() as s:
            result = s.run(
                f"""
                MATCH path = (src:Person {{id: $pid}})-[:INTERACTS_WITH*1..{hops}]-(other:Person)
                RETURN DISTINCT other.id   AS id,
                               other.name  AS name,
                               other.title AS title,
                               length(path) AS hops
                ORDER BY hops, other.name
                """,
                pid=person_id,
            )
            return [r.data() for r in result]

    def storage_stats(self) -> dict:
        with self._driver.session() as s:
            persons   = s.run("MATCH (p:Person)           RETURN count(p) AS n").single()["n"]
            companies = s.run("MATCH (c:Company)          RETURN count(c) AS n").single()["n"]
            rels      = s.run("MATCH ()-[r:INTERACTS_WITH]->() RETURN count(r) AS n").single()["n"]
            works_at  = s.run("MATCH ()-[r:WORKS_AT]->()  RETURN count(r) AS n").single()["n"]
            return {
                "persons": persons,
                "companies": companies,
                "relationships": rels,
                "works_at_edges": works_at,
                "total_nodes": persons + companies,
                "total_edges": rels + works_at,
            }
