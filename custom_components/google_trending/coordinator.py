"""Data update coordinator."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import Trend, TrendsError, fetch_trends
from .const import (
    CONF_GEO,
    CONF_SCAN_INTERVAL,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    SEEN_RETENTION_HOURS,
    STORAGE_VERSION,
)

_LOGGER = logging.getLogger(__name__)

type GoogleTrendsConfigEntry = ConfigEntry[GoogleTrendsCoordinator]


@dataclass(frozen=True)
class TrendsData:
    """Result of one update."""

    trends: list[Trend]
    new_trends: list[Trend]
    fetched: datetime


def seen_store(hass: HomeAssistant, entry_id: str) -> Store[dict]:
    """Return the store holding the recently seen terms of an entry."""
    return Store(hass, STORAGE_VERSION, f"{DOMAIN}.{entry_id}")


class GoogleTrendsCoordinator(DataUpdateCoordinator[TrendsData]):
    """Fetches the feed of one region and detects new terms."""

    config_entry: GoogleTrendsConfigEntry

    def __init__(self, hass: HomeAssistant, entry: GoogleTrendsConfigEntry) -> None:
        """Initialise the coordinator."""
        self.geo: str = entry.data[CONF_GEO]
        minutes = entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} {self.geo}",
            update_interval=timedelta(minutes=minutes),
        )
        self._store = seen_store(hass, entry.entry_id)
        self._seen: dict[str, datetime] = {}
        # Without a recent reference list every term would look new.
        self._has_baseline = False

    async def _async_setup(self) -> None:
        """Load the terms seen before the restart."""
        stored = await self._store.async_load() or {}
        for key, value in stored.get("seen", {}).items():
            if parsed := dt_util.parse_datetime(value):
                self._seen[key] = parsed
        self._has_baseline = bool(self._seen)

    async def _async_update_data(self) -> TrendsData:
        """Fetch the feed."""
        try:
            trends = await fetch_trends(async_get_clientsession(self.hass), self.geo)
        except TrendsError as err:
            raise UpdateFailed(f"Google Trends ({self.geo}): {err}") from err

        now = dt_util.utcnow()
        limit = now - timedelta(hours=SEEN_RETENTION_HOURS)
        self._seen = {key: when for key, when in self._seen.items() if when > limit}
        # After a long outage the stored list is gone: start over quietly.
        if not self._seen:
            self._has_baseline = False

        new_trends: list[Trend] = []
        for trend in trends:
            key = trend.title.casefold()
            if self._has_baseline and key not in self._seen:
                new_trends.append(trend)
            self._seen[key] = now
        if trends:
            self._has_baseline = True
            await self._store.async_save(
                {"seen": {key: when.isoformat() for key, when in self._seen.items()}}
            )
        return TrendsData(trends=trends, new_trends=new_trends, fetched=now)
