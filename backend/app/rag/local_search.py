
import json
import re
from pathlib import Path


DATA_DIR = Path(__file__).resolve().parents[2] / "data"
INDEX_FILE = DATA_DIR / "local_index.json"


def _tokenize(text: str) -> set[str]:
    """Convert text into lowercase word tokens."""

    return set(re.findall(r"\b[a-zA-Z0-9]+\b", text.lower()))


def save_records(records: list[dict]) -> int:
    """
    Save document chunks locally.

    This temporarily replaces Azure AI Search indexing.
    """

    if not records:
        raise ValueError("No records provided.")

    DATA_DIR.mkdir(parents=True, exist_ok=True)

    existing_records = []

    if INDEX_FILE.exists():
        with INDEX_FILE.open("r", encoding="utf-8") as file:
            existing_records = json.load(file)

    existing_ids = {
        record["id"] for record in existing_records
    }

    for record in records:
        if record["id"] not in existing_ids:
            existing_records.append(record)
            existing_ids.add(record["id"])

    with INDEX_FILE.open("w", encoding="utf-8") as file:
        json.dump(existing_records, file, indent=2)

    return len(records)


def search_documents(
    query: str,
    top_k: int = 3
) -> list[dict]:
    """
    Retrieve matching chunks using keyword overlap.

    This is NOT semantic or vector search.
    """

    if not query or not query.strip():
        raise ValueError("Search query cannot be empty.")

    if top_k <= 0:
        raise ValueError("top_k must be greater than zero.")

    if not INDEX_FILE.exists():
        return []

    with INDEX_FILE.open("r", encoding="utf-8") as file:
        records = json.load(file)

    query_tokens = _tokenize(query)

    results = []

    for record in records:
        content_tokens = _tokenize(record["content"])

        matching_tokens = query_tokens.intersection(content_tokens)

        if not matching_tokens:
            continue

        score = len(matching_tokens) / len(query_tokens)

        results.append({
            **record,
            "score": round(score, 4)
        })

    results.sort(
        key=lambda item: item["score"],
        reverse=True
    )

    return results[:top_k]
