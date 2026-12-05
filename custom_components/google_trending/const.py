"""Constants for the Google Trends integration."""

from typing import Final

DOMAIN: Final = "google_trending"

CONF_GEO: Final = "geo"
CONF_KEYWORDS: Final = "keywords"
CONF_SCAN_INTERVAL: Final = "scan_interval"

DEFAULT_SCAN_INTERVAL: Final = 30  # minutes
MIN_SCAN_INTERVAL: Final = 15
MAX_SCAN_INTERVAL: Final = 1440

RANKS: Final = 10

# A term counts as new again only after it was missing for this long.
SEEN_RETENTION_HOURS: Final = 24
STORAGE_VERSION: Final = 1

EVENT_NEW_TREND: Final = "new_trend"
ATTRIBUTION: Final = "Data from Google Trends"
