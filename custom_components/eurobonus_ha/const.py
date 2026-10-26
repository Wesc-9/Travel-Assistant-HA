"""Constants for EuroBonus Award Search."""
from datetime import timedelta

DOMAIN = "eurobonus_ha"
CONF_ORIGINS = "origins"
CONF_DESTINATIONS = "destinations"
CONF_START_DATE = "start_date"
CONF_END_DATE = "end_date"
CONF_LOOKAHEAD = "lookahead_days"
CONF_CABIN = "cabin"
CONF_PASSENGERS = "passengers"
CONF_MAX_POINTS = "max_points"
CONF_NOTIFY = "notify"
CONF_INTERVAL = "interval_hours"

DEFAULTS = {
    CONF_ORIGINS: "OSL",
    CONF_DESTINATIONS: "JFK",
    CONF_START_DATE: "",
    CONF_END_DATE: "",
    CONF_LOOKAHEAD: 7,
    CONF_CABIN: "business",
    CONF_PASSENGERS: 1,
    CONF_MAX_POINTS: 0,
    CONF_NOTIFY: True,
    CONF_INTERVAL: 6,
}
CABINS = ("any", "economy", "premium_economy", "business", "first")
PLATFORMS = ("sensor", "binary_sensor")
MCP_ENDPOINT = "https://seats.aero/mcp"
MIN_POLL_INTERVAL = timedelta(hours=6)
MAX_SEARCH_DAYS = 60
EVENT_NEW_AWARDS = "eurobonus_ha_new_availability"
