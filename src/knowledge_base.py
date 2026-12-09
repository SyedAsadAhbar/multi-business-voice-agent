"""A minimal knowledge base: each business has a knowledge/<slug>/faq.json file.

Search is simple keyword overlap, so it runs offline with no extra services.
In production you would swap this file for a vector database (the reference repo
uses Qdrant with embeddings); the search_knowledge_base tool would not change.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from business_config import PROJECT_ROOT

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "can", "do", "does", "for", "from",
    "how", "i", "if", "in", "is", "it", "me", "my", "of", "on", "or", "the", "to",
    "we", "what", "when", "where", "which", "who", "will", "with", "you", "your",
}  # fmt: skip


@dataclass
class FaqEntry:
    question: str
    answer: str
    keywords: list[str]


def _words(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    # Trim a plural "s" so "hours" matches "hour" and "pets" matches "pet".
    return {w[:-1] if len(w) > 3 and w.endswith("s") else w for w in words} - STOPWORDS


@lru_cache
def load_faq(path: str) -> tuple[FaqEntry, ...]:
    """Read knowledge/<slug>/faq.json once and cache it."""
    file = PROJECT_ROOT / path / "faq.json"
    data = json.loads(Path(file).read_text(encoding="utf-8"))
    return tuple(FaqEntry(**item) for item in data)


def search(path: str, query: str, min_score: float, top_k: int = 2) -> list[FaqEntry]:
    """Return the best-matching FAQ entries, or [] if nothing matches well enough.

    Score = share of the query's words found in the entry's question and keywords.
    """
    query_words = _words(query)
    if not query_words:
        return []

    scored = []
    for entry in load_faq(path):
        entry_words = _words(entry.question + " " + " ".join(entry.keywords))
        score = len(query_words & entry_words) / len(query_words)
        if score >= min_score:
            scored.append((score, entry))

    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [entry for _, entry in scored[:top_k]]
