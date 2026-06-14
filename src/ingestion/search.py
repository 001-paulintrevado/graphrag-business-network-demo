import os
from tavily import TavilyClient


def search_person(name: str, max_results: int = 10) -> list[dict]:
    """Search for news and articles about a business person."""
    client = TavilyClient(api_key=os.environ["TAVILY_API_KEY"])

    queries = [
        f"{name} business partnerships meetings",
        f"{name} board member investor colleague",
        f"{name} deals investments company",
    ]

    seen_urls: set[str] = set()
    results: list[dict] = []

    for query in queries:
        response = client.search(
            query=query,
            search_depth="advanced",
            max_results=max_results // len(queries) + 1,
            include_raw_content=True,
        )
        for r in response.get("results", []):
            url = r.get("url", "")
            if url not in seen_urls:
                seen_urls.add(url)
                results.append({
                    "url": url,
                    "title": r.get("title", ""),
                    "content": r.get("raw_content") or r.get("content", ""),
                    "score": r.get("score", 0.0),
                })

    return results
