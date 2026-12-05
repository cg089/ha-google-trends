"""Tests for parsing and matching."""

import aiohttp
import pytest

from custom_components.google_trending.api import (
    FEED_URL,
    TrendsConnectionError,
    TrendsInvalidRegionError,
    TrendsParseError,
    TrendsRateLimitError,
    fetch_trends,
    parse_feed,
    parse_traffic,
)
from custom_components.google_trending.keywords import clean_keywords, find_matches
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .conftest import FEED


def test_parse_feed() -> None:
    first, second = parse_feed(FEED)
    assert (first.rank, first.title, first.traffic_min) == (1, "beispielbegriff eins", 2000)
    assert first.published.isoformat() == "2026-12-05T01:30:00-08:00"
    assert first.news[0].source == "Beispielblatt"
    assert second.published is None
    assert second.news[0].url is None  # only web links are passed on


@pytest.mark.parametrize(
    ("value", "expected"),
    [("2000+", 2000), ("2,000+", 2000), ("20.000+", 20000), ("5K+", 5000),
     ("1,5M+", 1500000), ("", None), (None, None), ("viel", None)],
)
def test_parse_traffic(value, expected) -> None:
    assert parse_traffic(value) == expected


@pytest.mark.parametrize(
    "data",
    [b"<html></html>", b"not xml", b'<!DOCTYPE rss [<!ENTITY a "b">]><rss/>'],
)
def test_parse_rejects(data) -> None:
    with pytest.raises(TrendsParseError):
        parse_feed(data)


def test_keywords() -> None:
    trends = parse_feed(FEED)
    assert clean_keywords([" Ulm ", "ulm", ""]) == ["Ulm"]
    assert find_matches(trends, ["ulm"]) == []
    (match,) = find_matches(trends, ["KÖLN"])
    assert match["rank"] == 1
    assert match["url"] == "https://example.com/a"
    (match,) = find_matches(trends, ["zwei"])
    assert match["headline"] == "Zweite Meldung aus Neulmann"


@pytest.mark.parametrize(
    ("status", "error"),
    [(400, TrendsInvalidRegionError), (429, TrendsRateLimitError), (500, TrendsConnectionError)],
)
async def test_fetch_errors(hass, aioclient_mock, status, error) -> None:
    aioclient_mock.get(FEED_URL, status=status)
    with pytest.raises(error):
        await fetch_trends(async_get_clientsession(hass), "DE")


@pytest.mark.parametrize("exc", [aiohttp.ClientError, TimeoutError])
async def test_fetch_network_errors(hass, aioclient_mock, exc) -> None:
    aioclient_mock.get(FEED_URL, exc=exc())
    with pytest.raises(TrendsConnectionError):
        await fetch_trends(async_get_clientsession(hass), "DE")
