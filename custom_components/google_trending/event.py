"""Event entity firing when a term enters the list."""

from __future__ import annotations

from homeassistant.components.event import EventEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import EVENT_NEW_TREND
from .coordinator import GoogleTrendsConfigEntry, GoogleTrendsCoordinator, TrendsData
from .entity import GoogleTrendsEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: GoogleTrendsConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the event entity of a region."""
    async_add_entities([NewTrendEvent(entry.runtime_data)])


class NewTrendEvent(GoogleTrendsEntity, EventEntity):
    """Fires once for every new trending term."""

    _attr_translation_key = "new_trend"
    _attr_event_types = [EVENT_NEW_TREND]
    _attr_icon = "mdi:new-box"
    _unrecorded_attributes = frozenset({"news", "picture"})

    def __init__(self, coordinator: GoogleTrendsCoordinator) -> None:
        """Initialise the entity."""
        super().__init__(coordinator, "new_trend")
        self._handled: TrendsData | None = None

    @property
    def available(self) -> bool:
        """Stay available: a failed fetch does not undo past events."""
        return True

    async def async_added_to_hass(self) -> None:
        """Report terms that appeared while Home Assistant was not running."""
        await super().async_added_to_hass()
        self._fire_new_trends()

    @callback
    def _handle_coordinator_update(self) -> None:
        self._fire_new_trends()

    @callback
    def _fire_new_trends(self) -> None:
        data = self.coordinator.data
        # Listeners also run after a failed fetch, with the previous data.
        if data is self._handled:
            return
        self._handled = data
        for trend in data.new_trends:
            self._trigger_event(EVENT_NEW_TREND, trend.as_dict())
            self.async_write_ha_state()
