"""Google Trends integration: current trending searches as entities."""

from __future__ import annotations

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .coordinator import GoogleTrendsConfigEntry, GoogleTrendsCoordinator, seen_store

PLATFORMS = [Platform.BINARY_SENSOR, Platform.EVENT, Platform.SENSOR]


async def async_setup_entry(hass: HomeAssistant, entry: GoogleTrendsConfigEntry) -> bool:
    """Set up a region."""
    coordinator = GoogleTrendsCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: GoogleTrendsConfigEntry) -> bool:
    """Unload a region."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: GoogleTrendsConfigEntry) -> None:
    """Delete the stored terms together with the region."""
    await seen_store(hass, entry.entry_id).async_remove()
