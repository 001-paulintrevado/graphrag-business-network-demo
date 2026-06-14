import hashlib
import json
import os
import re

import anthropic

from src.models import (
    Article,
    Company,
    ExtractionResult,
    Person,
    PersonCompany,
    Relationship,
)

_EXTRACTION_SYSTEM = """\
You are an expert business intelligence analyst. Given an article or text excerpt,
extract all mentioned business people, companies, and their relationships.

Return ONLY valid JSON matching this schema — no prose, no markdown fences:
{
  "persons": [
    {"id": "<slug>", "name": "<full name>", "title": "<job title>", "company": "<employer>", "bio": "<1-2 sentence summary>"}
  ],
  "companies": [
    {"id": "<slug>", "name": "<company name>", "industry": "<sector>", "description": "<brief>"}
  ],
  "relationships": [
    {
      "person1_id": "<slug>", "person1_name": "<name>",
      "person2_id": "<slug>", "person2_name": "<name>",
      "relationship_type": "<one of: colleague|investor|board_member|partner|advisor|competitor|founded|acquired>",
      "context": "<1 sentence explaining the relationship>",
      "confidence": 0.9
    }
  ],
  "person_companies": [
    {"person_id": "<slug>", "company_id": "<slug>", "role": "<title>", "since_year": null}
  ]
}

Rules:
- id slugs must be lowercase, hyphens for spaces, e.g. "elon-musk"
- Only include relationships that are explicitly stated in the text
- confidence: 1.0 = explicitly stated, 0.7 = clearly implied, 0.5 = weakly implied
- Focus on the target person and their network
"""


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def extract_from_articles(
    target_person: str,
    articles: list[dict],
) -> ExtractionResult:
    client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    model = os.environ.get("CLAUDE_MODEL", "claude-sonnet-4-6")

    persons: dict[str, Person] = {}
    companies: dict[str, Company] = {}
    relationships: dict[tuple, Relationship] = {}
    person_companies: list[PersonCompany] = []
    article_models: list[Article] = []

    seen_rel_keys: set[tuple] = set()

    for art in articles:
        url = art.get("url", "")
        content = art.get("content", "")
        title = art.get("title", "")

        if not content or len(content) < 100:
            continue

        truncated = content[:6000]

        article_id = hashlib.sha256(url.encode()).hexdigest()[:16]
        article_models.append(Article(
            id=article_id,
            url=url,
            title=title,
            content=content[:20000],
        ))

        prompt = (
            f"Target person: {target_person}\n\n"
            f"Article title: {title}\n"
            f"Article URL: {url}\n\n"
            f"Article content:\n{truncated}"
        )

        try:
            response = client.messages.create(
                model=model,
                max_tokens=2048,
                system=_EXTRACTION_SYSTEM,
                messages=[{"role": "user", "content": prompt}],
            )
            raw = response.content[0].text.strip()
            # Strip markdown code fences if present
            if raw.startswith("```"):
                raw = re.sub(r"^```[a-z]*\n?", "", raw)
                raw = re.sub(r"\n?```$", "", raw)

            data = json.loads(raw)
        except (json.JSONDecodeError, anthropic.APIError) as exc:
            print(f"[extractor] skipping {url}: {exc}")
            continue

        for p in data.get("persons", []):
            pid = p.get("id") or _slug(p.get("name", "unknown"))
            if pid not in persons:
                persons[pid] = Person(
                    id=pid,
                    name=p.get("name", ""),
                    title=p.get("title"),
                    company=p.get("company"),
                    bio=p.get("bio"),
                )

        for c in data.get("companies", []):
            cid = c.get("id") or _slug(c.get("name", "unknown"))
            if cid not in companies:
                companies[cid] = Company(
                    id=cid,
                    name=c.get("name", ""),
                    industry=c.get("industry"),
                    description=c.get("description"),
                )

        for r in data.get("relationships", []):
            p1 = r.get("person1_id") or _slug(r.get("person1_name", ""))
            p2 = r.get("person2_id") or _slug(r.get("person2_name", ""))
            rtype = r.get("relationship_type", "colleague")
            key = tuple(sorted([p1, p2]) + [rtype])
            if key not in seen_rel_keys:
                seen_rel_keys.add(key)
                relationships[key] = Relationship(
                    person1_id=p1,
                    person1_name=r.get("person1_name", p1),
                    person2_id=p2,
                    person2_name=r.get("person2_name", p2),
                    relationship_type=rtype,
                    context=r.get("context"),
                    source_url=url,
                    confidence=float(r.get("confidence", 1.0)),
                )

        for pc in data.get("person_companies", []):
            person_companies.append(PersonCompany(
                person_id=pc.get("person_id", ""),
                company_id=pc.get("company_id", ""),
                role=pc.get("role"),
                since_year=pc.get("since_year"),
            ))

    # Ensure target person is always present
    target_slug = _slug(target_person)
    if target_slug not in persons:
        persons[target_slug] = Person(id=target_slug, name=target_person)

    # ── Reconcile referential integrity ────────────────────────────────
    # Claude frequently names a person only inside a relationship (never as a
    # standalone `persons` entry). Neo4j's MERGE tolerates dangling endpoints,
    # but MySQL's foreign keys reject them. Backfill stub Person records for
    # every endpoint referenced by a relationship or an employment record so
    # all three stores stay consistent.
    for rel in relationships.values():
        for pid, pname in (
            (rel.person1_id, rel.person1_name),
            (rel.person2_id, rel.person2_name),
        ):
            if pid and pid not in persons:
                persons[pid] = Person(id=pid, name=pname or pid)

    for pc in person_companies:
        if pc.person_id and pc.person_id not in persons:
            persons[pc.person_id] = Person(id=pc.person_id, name=pc.person_id)

    # A company stub would have no usable name, so drop employment rows whose
    # company was never captured rather than fabricate one.
    person_companies = [
        pc for pc in person_companies if pc.company_id in companies
    ]

    return ExtractionResult(
        persons=list(persons.values()),
        companies=list(companies.values()),
        relationships=list(relationships.values()),
        person_companies=person_companies,
        articles=article_models,
    )
