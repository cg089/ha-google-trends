"""Shared fixtures."""

from pathlib import Path

import pytest

FEED = (Path(__file__).parent / "fixtures" / "feed.xml").read_bytes()


def make_feed(*titles: str) -> bytes:
    """Build a minimal feed with the given terms."""
    items = "".join(
        f"<item><title>{title}</title>"
        "<ht:approx_traffic>500+</ht:approx_traffic></item>"
        for title in titles
    )
    return (
        '<rss xmlns:ht="https://trends.google.com/trending/rss" version="2.0">'
        f"<channel>{items}</channel></rss>"
    ).encode()


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Allow loading the integration under test."""
