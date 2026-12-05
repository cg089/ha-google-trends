"""Base entity."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import ATTRIBUTION, DOMAIN
from .coordinator import GoogleTrendsCoordinator
from .regions import region_name


class GoogleTrendsEntity(CoordinatorEntity[GoogleTrendsCoordinator]):
    """An entity belonging to one region."""

    _attr_has_entity_name = True
    _attr_attribution = ATTRIBUTION

    def __init__(self, coordinator: GoogleTrendsCoordinator, key: str) -> None:
        """Initialise the entity."""
        super().__init__(coordinator)
        geo = coordinator.geo
        self._attr_unique_id = f"{geo}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, geo)},
            name=f"Google Trends {region_name(geo)}",
            manufacturer="Google",
            model=f"Trending searches ({geo})",
            entry_type=DeviceEntryType.SERVICE,
            configuration_url=f"https://trends.google.com/trending?geo={geo}",
        )
