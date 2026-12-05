"""Sensors: the trend list and one sensor per rank."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity
from homeassistant.const import MAX_LENGTH_STATE_STATE
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .api import Trend
from .const import RANKS
from .coordinator import GoogleTrendsConfigEntry, GoogleTrendsCoordinator
from .entity import GoogleTrendsEntity
from .regions import region_name


async def async_setup_entry(
    hass: HomeAssistant,
    entry: GoogleTrendsConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the sensors of a region."""
    coordinator = entry.runtime_data
    async_add_entities(
        [
            TrendListSensor(coordinator),
            *(TrendRankSensor(coordinator, rank) for rank in range(1, RANKS + 1)),
        ]
    )


class TrendListSensor(GoogleTrendsEntity, SensorEntity):
    """Top term as state, the whole list as attributes."""

    _attr_translation_key = "top_search"
    _attr_icon = "mdi:trending-up"
    # Far beyond the recorder's attribute size limit.
    _unrecorded_attributes = frozenset({"trends"})

    def __init__(self, coordinator: GoogleTrendsCoordinator) -> None:
        """Initialise the sensor."""
        super().__init__(coordinator, "top_search")

    @property
    def native_value(self) -> str | None:
        """Return the top term."""
        trends = self.coordinator.data.trends
        return trends[0].title[:MAX_LENGTH_STATE_STATE] if trends else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the list."""
        data = self.coordinator.data
        return {
            "geo": self.coordinator.geo,
            "region": region_name(self.coordinator.geo),
            "count": len(data.trends),
            "titles": [trend.title for trend in data.trends],
            "last_fetch": data.fetched.isoformat(),
            "trends": [trend.as_dict() for trend in data.trends],
        }


class TrendRankSensor(GoogleTrendsEntity, SensorEntity):
    """The term at one position of the list."""

    _attr_translation_key = "rank"
    _unrecorded_attributes = frozenset({"news", "picture"})

    def __init__(self, coordinator: GoogleTrendsCoordinator, rank: int) -> None:
        """Initialise the sensor."""
        super().__init__(coordinator, f"rank_{rank}")
        self._rank = rank
        self._attr_translation_placeholders = {"rank": str(rank)}
        self._attr_icon = "mdi:numeric-10-box" if rank == 10 else f"mdi:numeric-{rank}-box"

    @property
    def _trend(self) -> Trend | None:
        trends = self.coordinator.data.trends
        return trends[self._rank - 1] if len(trends) >= self._rank else None

    @property
    def native_value(self) -> str | None:
        """Return the term, or unknown if the list is shorter."""
        trend = self._trend
        return trend.title[:MAX_LENGTH_STATE_STATE] if trend else None

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return details of the term."""
        if (trend := self._trend) is None:
            return None
        attributes = trend.as_dict()
        del attributes["title"]
        return attributes
