"""Setup and options dialogs."""

from __future__ import annotations

import re
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
)

from .api import (
    TrendsConnectionError,
    TrendsInvalidRegionError,
    TrendsParseError,
    TrendsRateLimitError,
    fetch_trends,
)
from .const import (
    CONF_GEO,
    CONF_KEYWORDS,
    CONF_SCAN_INTERVAL,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    MAX_SCAN_INTERVAL,
    MIN_SCAN_INTERVAL,
)
from .keywords import clean_keywords
from .regions import REGIONS, region_name

GEO_PATTERN = re.compile(r"[A-Z]{2}(-[A-Z0-9]{1,3})?")


class GoogleTrendsConfigFlow(ConfigFlow, domain=DOMAIN):
    """Add one region."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose a region."""
        errors: dict[str, str] = {}
        default = self.hass.config.country
        if user_input is not None:
            geo = default = user_input[CONF_GEO].strip().upper()
            if not GEO_PATTERN.fullmatch(geo):
                errors[CONF_GEO] = "invalid_region"
            else:
                await self.async_set_unique_id(geo)
                self._abort_if_unique_id_configured()
                try:
                    await fetch_trends(async_get_clientsession(self.hass), geo)
                except TrendsInvalidRegionError:
                    errors[CONF_GEO] = "invalid_region"
                except TrendsRateLimitError:
                    errors["base"] = "rate_limited"
                except TrendsConnectionError:
                    errors["base"] = "cannot_connect"
                except TrendsParseError:
                    errors["base"] = "invalid_response"
                else:
                    return self.async_create_entry(
                        title=region_name(geo), data={CONF_GEO: geo}
                    )

        selector = SelectSelector(
            SelectSelectorConfig(
                options=[
                    SelectOptionDict(value=code, label=f"{name} ({code})")
                    for code, name in REGIONS.items()
                ],
                custom_value=True,
                mode=SelectSelectorMode.DROPDOWN,
            )
        )
        key = (
            vol.Required(CONF_GEO, default=default)
            if default
            else vol.Required(CONF_GEO)
        )
        return self.async_show_form(
            step_id="user", data_schema=vol.Schema({key: selector}), errors=errors
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> GoogleTrendsOptionsFlow:
        """Return the options dialog."""
        return GoogleTrendsOptionsFlow()


class GoogleTrendsOptionsFlow(OptionsFlowWithReload):
    """Change interval and keywords."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show the options."""
        if user_input is not None:
            return self.async_create_entry(
                data={
                    CONF_SCAN_INTERVAL: int(user_input[CONF_SCAN_INTERVAL]),
                    CONF_KEYWORDS: clean_keywords(user_input.get(CONF_KEYWORDS, [])),
                }
            )
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_SCAN_INTERVAL, default=DEFAULT_SCAN_INTERVAL
                ): NumberSelector(
                    NumberSelectorConfig(
                        min=MIN_SCAN_INTERVAL,
                        max=MAX_SCAN_INTERVAL,
                        step=1,
                        unit_of_measurement="min",
                        mode=NumberSelectorMode.BOX,
                    )
                ),
                vol.Optional(CONF_KEYWORDS): TextSelector(
                    TextSelectorConfig(multiple=True)
                ),
            }
        )
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(
                schema, self.config_entry.options
            ),
        )
