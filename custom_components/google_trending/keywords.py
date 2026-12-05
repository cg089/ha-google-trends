"""Keyword matching against trends and their headlines."""

from __future__ import annotations

import re
from typing import Any

from .api import Trend


def clean_keywords(keywords: list[str]) -> list[str]:
    """Strip blanks and case-insensitive duplicates, keeping the order."""
    result: dict[str, str] = {}
    for keyword in keywords:
        if stripped := keyword.strip():
            result.setdefault(stripped.casefold(), stripped)
    return list(result.values())


def find_matches(trends: list[Trend], keywords: list[str]) -> list[dict[str, Any]]:
    """Return the trends in which a keyword starts a word.

    "köln" matches "Kölner", but "ulm" does not match "Neulmann".
    """
    patterns = [
        (keyword, re.compile(r"(?<!\w)" + re.escape(keyword.casefold())))
        for keyword in clean_keywords(keywords)
    ]
    matches: list[dict[str, Any]] = []
    for trend in trends:
        texts = [(trend.title, None)] + [(news.title, news) for news in trend.news]
        found: list[str] = []
        article = None
        for text, news in texts:
            folded = text.casefold()
            for keyword, pattern in patterns:
                if pattern.search(folded):
                    if keyword not in found:
                        found.append(keyword)
                    article = article or news
        if found:
            matches.append(
                {
                    "rank": trend.rank,
                    "title": trend.title,
                    "keywords": found,
                    "headline": article.title if article else None,
                    "url": article.url if article else None,
                }
            )
    return matches
