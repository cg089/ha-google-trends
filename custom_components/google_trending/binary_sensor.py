"""Binary sensor: does any trend mention one of the user's keywords?"""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import CONF_KEYWORDS, DOMAIN
from .coordinator import GoogleTrendsConfigEntry, GoogleTrendsCoordinator
from .entity import GoogleTrendsEntity
from .keywords import clean_keywords, find_matches


async def async_setup_entry(
    hass: HomeAssistant,
    entry: GoogleTrendsConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the keyword sensor if keywords are configured."""
    coordinator = entry.runtime_data
    keywords = clean_keywords(entry.options.get(CONF_KEYWORDS, []))
    if keywords:
        async_add_entities([KeywordMatchSensor(coordinator, keywords)])
        return
    registry = er.async_get(hass)
    if entity_id := registry.async_get_entity_id(
        Platform.BINARY_SENSOR, DOMAIN, f"{coordinator.geo}_keyword_match"
    ):
        registry.async_remove(entity_id)


class KeywordMatchSensor(GoogleTrendsEntity, BinarySensorEntity):
    """On while a term or one of its headlines contains a keyword."""

    _attr_translation_key = "keyword_match"
    _attr_icon = "mdi:text-search"
    _unrecorded_attributes = frozenset({"matches"})

    def __init__(
        self, coordinator: GoogleTrendsCoordinator, keywords: list[str]
    ) -> None:
        """Initialise the sensor."""
        super().__init__(coordinator, "keyword_match")
        self._keywords = keywords

    @property
    def is_on(self) -> bool:
        """Return whether anything matches."""
        return bool(find_matches(self.coordinator.data.trends, self._keywords))

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the matching terms."""
        matches = find_matches(self.coordinator.data.trends, self._keywords)
        return {
            "keywords": self._keywords,
            "matching_titles": [match["title"] for match in matches],
            "matches": matches,
        }
