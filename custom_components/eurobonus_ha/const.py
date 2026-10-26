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
CONF_MIN_POINTS = "min_points"
CONF_DEAL_THRESHOLD = "deal_threshold_points"
CONF_REFERENCE_POINTS = "reference_points"
CONF_FARE_PROGRAM = "fare_program"
CONF_SAS_CATEGORY = "sas_category"
CONF_PARTNER_ORIGIN_ZONE = "partner_origin_zone"
CONF_PARTNER_DESTINATION_ZONE = "partner_destination_zone"
CONF_STANDARD_MODE = "standard_mode"
CONF_ONLY_BELOW_STANDARD = "only_below_standard"
CONF_ONLY_DEALS = "only_deals"
CONF_NOTIFY_ONLY_DEALS = "notify_only_deals"
CONF_NOTIFY = "notify"
CONF_INTERVAL = "interval_hours"

DEFAULTS = {
    CONF_ORIGINS: "OSL",
    CONF_DESTINATIONS: "BCN",
    CONF_START_DATE: "",
    CONF_END_DATE: "",
    CONF_LOOKAHEAD: 7,
    CONF_CABIN: "economy",
    CONF_PASSENGERS: 1,
    CONF_MAX_POINTS: 0,
    CONF_MIN_POINTS: 0,
    CONF_DEAL_THRESHOLD: 8000,
    CONF_REFERENCE_POINTS: 15000,
    CONF_FARE_PROGRAM: "sas",
    CONF_SAS_CATEGORY: "nordic_plus_europe",
    CONF_PARTNER_ORIGIN_ZONE: "europe",
    CONF_PARTNER_DESTINATION_ZONE: "europe",
    CONF_STANDARD_MODE: "official",
    CONF_ONLY_BELOW_STANDARD: False,
    CONF_ONLY_DEALS: False,
    CONF_NOTIFY_ONLY_DEALS: True,
    CONF_NOTIFY: True,
    CONF_INTERVAL: 6,
}
CABINS = ("any", "economy", "premium_economy", "business", "first")
PLATFORMS = ("sensor", "binary_sensor", "button")
MCP_ENDPOINT = "https://seats.aero/mcp"
MIN_POLL_INTERVAL = timedelta(hours=6)
MAX_SEARCH_DAYS = 60
EVENT_NEW_AWARDS = "eurobonus_ha_new_availability"
EVENT_DEALS = "eurobonus_ha_deal_found"
EVENT_BELOW_STANDARD = "eurobonus_ha_below_standard_results"
