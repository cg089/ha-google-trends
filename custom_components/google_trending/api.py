"""Client for the public Google Trends "Trending now" RSS feed.

This module has no Home Assistant imports so that it can be tested on its own.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import datetime
from email.utils import parsedate_to_datetime
import re
from typing import Any
from xml.etree import ElementTree

import aiohttp

FEED_URL = "https://trends.google.com/trending/rss"
USER_AGENT = "HomeAssistant-GoogleTrends (+https://github.com/cg089/ha-google-trends)"
TIMEOUT = 20
MAX_BYTES = 2 * 1024 * 1024
NS = {"ht": "https://trends.google.com/trending/rss"}


class TrendsError(Exception):
    """Base error."""


class TrendsConnectionError(TrendsError):
    """The feed could not be fetched."""


class TrendsRateLimitError(TrendsConnectionError):
    """Google rejected the request because there were too many."""


class TrendsInvalidRegionError(TrendsError):
    """Google does not offer a feed for this region code."""


class TrendsParseError(TrendsError):
    """The response was not the expected feed."""


@dataclass(frozen=True)
class NewsItem:
    """A news article Google lists for a search term."""

    title: str
    url: str | None
    source: str | None

    def as_dict(self) -> dict[str, Any]:
        """Return a JSON serialisable representation."""
        return {"title": self.title, "url": self.url, "source": self.source}


@dataclass(frozen=True)
class Trend:
    """A trending search term."""

    rank: int
    title: str
    traffic: str | None
    traffic_min: int | None
    published: datetime | None
    picture: str | None
    news: tuple[NewsItem, ...]

    def as_dict(self) -> dict[str, Any]:
        """Return a JSON serialisable representation."""
        return {
            "rank": self.rank,
            "title": self.title,
            "traffic": self.traffic,
            "traffic_min": self.traffic_min,
            "published": self.published.isoformat() if self.published else None,
            "picture": self.picture,
            "news": [item.as_dict() for item in self.news],
        }


def parse_traffic(value: str | None) -> int | None:
    """Turn Google's approximate volume ("2000+", "1M+") into a lower bound."""
    if not value:
        return None
    match = re.fullmatch(r"\s*([\d.,\s]+?)\s*([KkMm]?)\s*\+?\s*", value)
    if not match:
        return None
    number, suffix = match.groups()
    try:
        if suffix:
            factor = 1_000 if suffix.lower() == "k" else 1_000_000
            return round(float(number.replace(",", ".")) * factor)
        return int(re.sub(r"\D", "", number))
    except ValueError:
        return None


def _text(element: ElementTree.Element, path: str) -> str | None:
    value = element.findtext(path, namespaces=NS)
    if value is None:
        return None
    return value.strip() or None


def _url(element: ElementTree.Element, path: str) -> str | None:
    """Return a link only if it is a plain web address."""
    value = _text(element, path)
    if value and value.startswith(("https://", "http://")):
        return value
    return None


def _date(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return parsedate_to_datetime(value)
    except (TypeError, ValueError):
        return None


def parse_feed(data: bytes) -> list[Trend]:
    """Parse the RSS document into a ranked list of trends."""
    # The feed never declares a DTD; refusing one rules out entity expansion.
    if b"<!DOCTYPE" in data or b"<!ENTITY" in data:
        raise TrendsParseError("Unexpected document type declaration")
    try:
        root = ElementTree.fromstring(data)
    except ElementTree.ParseError as err:
        raise TrendsParseError(f"Invalid XML: {err}") from err
    channel = root.find("channel")
    if root.tag != "rss" or channel is None:
        raise TrendsParseError("Response is not an RSS feed")

    trends: list[Trend] = []
    for item in channel.findall("item"):
        title = _text(item, "title")
        if not title:
            continue
        news = tuple(
            NewsItem(
                title=headline,
                url=_url(entry, "ht:news_item_url"),
                source=_text(entry, "ht:news_item_source"),
            )
            for entry in item.findall("ht:news_item", NS)
            if (headline := _text(entry, "ht:news_item_title"))
        )
        traffic = _text(item, "ht:approx_traffic")
        trends.append(
            Trend(
                rank=len(trends) + 1,
                title=title,
                traffic=traffic,
                traffic_min=parse_traffic(traffic),
                published=_date(_text(item, "pubDate")),
                picture=_url(item, "ht:picture"),
                news=news,
            )
        )
    return trends


async def fetch_trends(session: aiohttp.ClientSession, geo: str) -> list[Trend]:
    """Fetch the current trends for a region code such as "DE" or "DE-BY"."""
    try:
        async with session.get(
            FEED_URL,
            params={"geo": geo},
            headers={"User-Agent": USER_AGENT},
            timeout=aiohttp.ClientTimeout(total=TIMEOUT),
        ) as response:
            if response.status == 400:
                raise TrendsInvalidRegionError(f"Unknown region: {geo}")
            if response.status == 429:
                raise TrendsRateLimitError("Too many requests")
            if response.status != 200:
                raise TrendsConnectionError(f"HTTP status {response.status}")
            data = bytearray()
            async for chunk in response.content.iter_chunked(65536):
                data.extend(chunk)
                if len(data) > MAX_BYTES:
                    raise TrendsParseError("Response is too large")
    except (aiohttp.ClientError, asyncio.TimeoutError) as err:
        raise TrendsConnectionError(str(err) or type(err).__name__) from err
    return parse_feed(bytes(data))
