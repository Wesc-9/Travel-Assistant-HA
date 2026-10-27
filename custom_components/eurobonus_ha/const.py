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
CONF_AWARD_COVERAGE = "award_coverage"
CONF_SAS_CATEGORY = "sas_category"
CONF_PARTNER_ORIGIN_ZONE = "partner_origin_zone"
CONF_PARTNER_DESTINATION_ZONE = "partner_destination_zone"
CONF_STANDARD_MODE = "standard_mode"
CONF_ONLY_BELOW_STANDARD = "only_below_standard"
CONF_ONLY_DEALS = "only_deals"
CONF_NOTIFY_ONLY_DEALS = "notify_only_deals"
CONF_NOTIFY = "notify"
CONF_INTERVAL = "interval_hours"
CONF_DATA_SOURCE = "data_source"
CONF_FINDER_APP = "finder_app"
CONF_FINDER_SCHEDULE = "finder_schedule_enabled"
CONF_FINDER_START = "finder_start_time"
CONF_FINDER_STOP = "finder_stop_time"
CONF_FINDER_REFRESH = "finder_network_refresh_hours"
CONF_FINDER_WATCH = "finder_watch_refresh_minutes"
CONF_FINDER_BUDGET = "finder_daily_request_budget"
CONF_SCANNER_URL = "scanner_url"
CONF_AUTO_ZONE = "auto_zone"
CONF_TRIP_TYPE = "trip_type"
CONF_MAX_STOPS = "max_stops"
CONF_MAX_LAYOVER = "max_layover_minutes"
CONF_DEPARTURE_WINDOW = "departure_window"
CONF_MIN_NIGHTS = "min_nights"
CONF_MAX_NIGHTS = "max_nights"
CONF_VOUCHER = "amex_2for1"
CONF_TAXES_NOK = "taxes_nok_per_person"
CONF_EXTRA_CASH_NOK = "extra_cash_nok"
CONF_MAX_CASH_NOK = "max_cash_nok"
CONF_MIN_SAVING_PERCENT = "min_saving_percent"
CONF_NOTIFY_PRICE_DROPS = "notify_price_drops"
CONF_MOBILE_TARGET = "mobile_target"

DEFAULTS = {
    CONF_ORIGINS: "OSL",
    CONF_DESTINATIONS: "BCN",
    CONF_START_DATE: "",
    CONF_END_DATE: "",
    CONF_LOOKAHEAD: 30,
    CONF_CABIN: "economy",
    CONF_PASSENGERS: 1,
    CONF_MAX_POINTS: 0,
    CONF_MIN_POINTS: 0,
    CONF_DEAL_THRESHOLD: 0,
    CONF_REFERENCE_POINTS: 15000,
    CONF_FARE_PROGRAM: "sas",
    CONF_AWARD_COVERAGE: "both",
    CONF_SAS_CATEGORY: "nordic_plus_europe",
    CONF_PARTNER_ORIGIN_ZONE: "europe",
    CONF_PARTNER_DESTINATION_ZONE: "europe",
    CONF_STANDARD_MODE: "official",
    CONF_ONLY_BELOW_STANDARD: False,
    CONF_ONLY_DEALS: False,
    CONF_NOTIFY_ONLY_DEALS: False,
    CONF_NOTIFY: True,
    CONF_MOBILE_TARGET: "none",
    CONF_INTERVAL: 6,
    CONF_DATA_SOURCE: "sas_finder_sqlite",
    CONF_FINDER_APP: "",
    CONF_FINDER_SCHEDULE: False,
    CONF_FINDER_START: "02:00:00",
    CONF_FINDER_STOP: "04:00:00",
    CONF_FINDER_REFRESH: 2,
    CONF_FINDER_WATCH: 30,
    CONF_FINDER_BUDGET: 100,
    CONF_SCANNER_URL: "",
    CONF_AUTO_ZONE: True,
    CONF_TRIP_TYPE: "one_way",
    CONF_MAX_STOPS: 1,
    CONF_MAX_LAYOVER: 0,
    CONF_DEPARTURE_WINDOW: "any",
    CONF_MIN_NIGHTS: 1,
    CONF_MAX_NIGHTS: 59,
    CONF_VOUCHER: False,
    CONF_TAXES_NOK: 0,
    CONF_EXTRA_CASH_NOK: 0,
    CONF_MAX_CASH_NOK: 0,
    CONF_MIN_SAVING_PERCENT: 0,
    CONF_NOTIFY_PRICE_DROPS: True,
}
CABINS = ("any", "economy", "premium_economy", "business", "first")
PLATFORMS = ("sensor", "binary_sensor", "button")
MCP_ENDPOINT = "https://seats.aero/mcp"
MIN_POLL_INTERVAL = timedelta(hours=6)
MAX_SEARCH_DAYS = 365
EVENT_NEW_AWARDS = "eurobonus_ha_new_availability"
EVENT_DEALS = "eurobonus_ha_deal_found"
EVENT_BELOW_STANDARD = "eurobonus_ha_below_standard_results"
EVENT_PRICE_DROP = "eurobonus_ha_price_drop"
