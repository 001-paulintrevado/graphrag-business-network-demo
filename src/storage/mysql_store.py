import os

import mysql.connector

from src.models import ExtractionResult


class MySQLStore:
    def __init__(self):
        self._conn = mysql.connector.connect(
            host=os.environ.get("MYSQL_HOST", "localhost"),
            port=int(os.environ.get("MYSQL_PORT", "3306")),
            user=os.environ.get("MYSQL_USER", "graphrag"),
            password=os.environ.get("MYSQL_PASSWORD", "graphragdemo"),
            database=os.environ.get("MYSQL_DATABASE", "graphrag"),
            autocommit=False,
        )

    def close(self):
        self._conn.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def store(self, result: ExtractionResult) -> None:
        cur = self._conn.cursor()

        for p in result.persons:
            cur.execute(
                """
                INSERT INTO persons (id, name, title, bio)
                VALUES (%s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                    name  = VALUES(name),
                    title = VALUES(title),
                    bio   = VALUES(bio)
                """,
                (p.id, p.name, p.title, p.bio),
            )

        for c in result.companies:
            cur.execute(
                """
                INSERT INTO companies (id, name, industry, description)
                VALUES (%s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                    name        = VALUES(name),
                    industry    = VALUES(industry),
                    description = VALUES(description)
                """,
                (c.id, c.name, c.industry, c.description),
            )

        for pc in result.person_companies:
            cur.execute(
                """
                INSERT IGNORE INTO person_company (person_id, company_id, role, since_year)
                VALUES (%s, %s, %s, %s)
                """,
                (pc.person_id, pc.company_id, pc.role, pc.since_year),
            )

        for art in result.articles:
            cur.execute(
                """
                INSERT INTO articles (id, url, title, content)
                VALUES (%s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE title = VALUES(title)
                """,
                (art.id, art.url[:1000], art.title, art.content),
            )

        for rel in result.relationships:
            cur.execute(
                """
                INSERT INTO relationships
                    (person1_id, person2_id, relationship_type, context, source_url, confidence)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (
                    rel.person1_id, rel.person2_id, rel.relationship_type,
                    rel.context, rel.source_url, rel.confidence,
                ),
            )

        self._conn.commit()

    def get_network(self, person_id: str) -> list[dict]:
        """
        Return all persons directly related to target — one query with JOINs.
        Note: multi-hop requires recursive CTEs or multiple round-trips (MySQL 8+ supports CTEs).
        """
        cur = self._conn.cursor(dictionary=True)
        cur.execute(
            """
            SELECT DISTINCT
                p.id,
                p.name,
                p.title,
                r.relationship_type,
                r.confidence
            FROM relationships r
            JOIN persons p ON (
                (r.person1_id = %s AND p.id = r.person2_id) OR
                (r.person2_id = %s AND p.id = r.person1_id)
            )
            ORDER BY r.confidence DESC, p.name
            """,
            (person_id, person_id),
        )
        return cur.fetchall()

    def get_network_2hop(self, person_id: str) -> list[dict]:
        """2-hop network via recursive CTE (MySQL 8+)."""
        cur = self._conn.cursor(dictionary=True)
        cur.execute(
            """
            WITH RECURSIVE network AS (
                SELECT
                    CASE WHEN r.person1_id = %s THEN r.person2_id ELSE r.person1_id END AS pid,
                    1 AS hop
                FROM relationships r
                WHERE r.person1_id = %s OR r.person2_id = %s

                UNION ALL

                SELECT
                    CASE WHEN r.person1_id = n.pid THEN r.person2_id ELSE r.person1_id END AS pid,
                    n.hop + 1
                FROM relationships r
                JOIN network n ON (r.person1_id = n.pid OR r.person2_id = n.pid)
                WHERE n.hop < 2
            )
            SELECT DISTINCT p.id, p.name, p.title, MIN(n.hop) AS hops
            FROM network n
            JOIN persons p ON p.id = n.pid
            WHERE p.id != %s
            GROUP BY p.id, p.name, p.title
            ORDER BY hops, p.name
            """,
            (person_id, person_id, person_id, person_id),
        )
        return cur.fetchall()

    def storage_stats(self) -> dict:
        cur = self._conn.cursor(dictionary=True)
        cur.execute(
            """
            SELECT
                (SELECT COUNT(*) FROM persons)       AS persons,
                (SELECT COUNT(*) FROM companies)     AS companies,
                (SELECT COUNT(*) FROM relationships) AS relationships,
                (SELECT COUNT(*) FROM person_company) AS person_company,
                (SELECT COUNT(*) FROM articles)      AS articles
            """
        )
        return cur.fetchone()
