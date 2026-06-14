from rich.console import Console

from src.ingestion.extractor import extract_from_articles
from src.ingestion.search import search_person
from src.models import ExtractionResult

console = Console()


def run(person_name: str, max_search_results: int = 10) -> ExtractionResult:
    console.print(f"[bold cyan]Searching for:[/] {person_name}")
    articles = search_person(person_name, max_results=max_search_results)
    console.print(f"  Found [bold]{len(articles)}[/] articles")

    console.print("[bold cyan]Extracting entities & relationships via Claude...[/]")
    result = extract_from_articles(person_name, articles)

    console.print(
        f"  [green]✓[/] {len(result.persons)} persons, "
        f"{len(result.companies)} companies, "
        f"{len(result.relationships)} relationships, "
        f"{len(result.articles)} articles"
    )
    return result
