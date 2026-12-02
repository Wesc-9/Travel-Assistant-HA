"""Pure search validation, query construction and offer parsing."""
from datetime import date, timedelta
import hashlib
import json
import re
from urllib.parse import urlsplit

URL = "https://www.restplass.no/services/charter/api_search"
FEATURES = ("ac", "adultsonly", "apartment", "bar", "childspool", "gym", "heatedpool", "kidsclub", "pool", "seaview", "restaurant", "spa")
BOARDS = ("any", "breakfast", "half_board", "full_board", "all_inclusive")
FIELDS = ("offer_id", "hotel_name", "destination_name", "country_code", "country_name", "origin_airport_code", "destination_airport_code", "departure_date", "return_date", "number_of_nights", "room_type", "supplier_name", "total_price", "price_per_pers", "currency", "rating", "guest_rating", "hotel_image", "url", "features", "distance_beach", "distance_centre", "distance_airport", "temp_air_day", "temp_water")
DEFAULTS = dict(name="Reisesøk", airports="OSL", countries="", destination="", hotel="", adults=2, children=0, infants=0, nights=7, nights_max=0, stars=0, guest_rating=0, board="any", features=[], direct=False, beach=-1, temperature=0, budget=25000, budget_mode="total", interval=60, notify_service="", enabled=True, date_mode="fixed", lead_days=0, horizon_days=90, category="any", water_temperature=0, centre=-1, airport_distance=-1)

def codes(value, size):
    items = list(dict.fromkeys(x.strip().upper() for x in value.split(",") if x.strip()))
    if any(not re.fullmatch(r"[A-Z]{%d}" % size, x) for x in items):
        raise ValueError("invalid_codes")
    return items or [""]

def date_window(c, today):
    if c.get("date_mode") == "rolling":
        return today + timedelta(days=c.get("lead_days", 0)), today + timedelta(days=c.get("horizon_days", 90))
    return max(date.fromisoformat(c["start"]), today), date.fromisoformat(c["end"])

def night_range(c):
    return c["nights"], c.get("nights_max", 0) or c["nights"]

def notify_services(c):
    return list(dict.fromkeys(x.strip() for x in c.get("notify_service", "").split(",") if x.strip()))

def validate(config, today):
    a, c = codes(config["airports"], 3), codes(config["countries"], 2)
    if len(a) * len(c) > 4:
        raise ValueError("too_many_routes")
    start, end = date_window(config, today)
    lo, hi = night_range(config)
    if hi < lo:
        raise ValueError("invalid_nights")
    if end < start + timedelta(days=lo):
        raise ValueError("invalid_dates")
    if not config["name"].strip():
        raise ValueError("invalid_name")
    if len(notify_services(config)) > 8 or any(not re.fullmatch(r"mobile_app_[a-z0-9_]+", service) for service in notify_services(config)):
        raise ValueError("invalid_notify")

def total_budget(c):
    return c["budget"] * (c["adults"] + c["children"] + c["infants"]) if c["budget_mode"] == "per_person" else c["budget"]

def queries(c, today):
    start, end = date_window(c, today)
    lo, hi = night_range(c)
    if end < start + timedelta(days=lo):
        return []
    base = {"adults": c["adults"], "children": c["children"], "infants": c["infants"], "depart_date_min": str(start)+"T00:00:00Z", "return_date_max": str(end)+"T23:59:59Z", "sort": "price_asc", "limit": 10}
    if lo == hi:
        base["number_of_nights"] = lo
    else:
        base.update(days_min=lo, days_max=hi)
    if c.get("category", "any") != "any":
        base["category"] = c["category"]
    for key, val in (("destination_name", c["destination"].strip()), ("hotel_name", c["hotel"].strip()), ("rating", c["stars"]), ("guest_rating", c["guest_rating"]), ("temp_air_day_min", c["temperature"]), ("temp_water", c.get("water_temperature", 0))):
        if val:
            base[key] = val
    if c["board"] != "any":
        base["board_type"] = c["board"]
    if c["direct"]:
        base["direct_flight"] = "true"
    if c["beach"] >= 0:
        base["distance_beach"] = c["beach"]
    for setting, parameter in (("centre", "distance_centre"), ("airport_distance", "distance_airport")):
        if c.get(setting, -1) >= 0:
            base[parameter] = c[setting]
    result = []
    for airport in codes(c["airports"], 3):
        for country in codes(c["countries"], 2):
            q = dict(base)
            if airport:
                q["origin_airport_code"] = airport
            if country:
                q["country_iso"] = country
            result.append(list(q.items()) + [("features", f) for f in c["features"]])
    return result

def https_url(value):
    if not isinstance(value, str):
        return False
    try:
        parsed = urlsplit(value)
        return parsed.scheme == "https" and bool(parsed.hostname) and not parsed.username and not parsed.password
    except ValueError:
        return False

def parse(payload):
    if not isinstance(payload, dict) or not isinstance(payload.get("results"), list):
        raise ValueError("Unexpected API response")
    offers = []
    for raw in payload["results"]:
        if not isinstance(raw, dict):
            continue
        price = raw.get("total_price")
        if type(price) is not int or price <= 0 or raw.get("currency") != "NOK":
            continue
        if not https_url(raw.get("url")) or not all(isinstance(raw.get(k), str) and raw[k] for k in ("hotel_name", "departure_date", "return_date", "origin_airport_code", "supplier_name")):
            continue
        try:
            date.fromisoformat(raw["departure_date"][:10])
            date.fromisoformat(raw["return_date"][:10])
        except ValueError:
            continue
        offer = {k: raw[k] for k in FIELDS if k in raw}
        offer["hotel_key"] = hotel_identity(offer)
        if not https_url(offer.get("hotel_image")):
            offer.pop("hotel_image", None)
        offers.append(offer)
    if payload["results"] and not offers:
        raise ValueError("No valid NOK offers in nonempty response")
    return sorted(offers, key=lambda x: x["total_price"])

def identity(offer):
    fields = ("hotel_name", "country_code", "destination_name", "origin_airport_code", "destination_airport_code", "departure_date", "return_date", "room_type", "supplier_name")
    return hashlib.sha256(json.dumps([offer.get(k) for k in fields], ensure_ascii=False).encode()).hexdigest()

def hotel_identity(offer):
    """Prefer provider hotel ID, otherwise normalized name and location."""
    parts = urlsplit(offer.get("url", "")).path.split("/")
    if len(parts) > 2 and parts[1] == "hotel" and parts[2].isdigit():
        key = ["restplass", parts[2]]
    else:
        key = [str(offer.get(k, "")).strip().casefold() for k in ("hotel_name", "country_code", "destination_name")]
    return hashlib.sha256(json.dumps(key, ensure_ascii=False).encode()).hexdigest()

def within_dates(offer, config, today):
    start, end = date_window(config, today)
    dep = date.fromisoformat(offer["departure_date"][:10])
    ret = date.fromisoformat(offer["return_date"][:10])
    lo, hi = night_range(config)
    nights = offer.get("number_of_nights")
    return start <= dep <= ret <= end and type(nights) is int and lo <= nights <= hi

def satisfies_filters(offer, c, today):
    if not within_dates(offer, c, today):
        return False
    airports, countries = codes(c["airports"], 3), codes(c["countries"], 2)
    if airports != [""] and offer.get("origin_airport_code") not in airports:
        return False
    if countries != [""] and offer.get("country_code") not in countries:
        return False
    for key, threshold in (("rating", c["stars"]), ("guest_rating", c["guest_rating"]), ("temp_air_day", c["temperature"]), ("temp_water", c.get("water_temperature", 0))):
        value = offer.get(key)
        if threshold and (type(value) not in (int, float) or value < threshold):
            return False
    for key, threshold in (("distance_beach", c["beach"]), ("distance_centre", c.get("centre", -1)), ("distance_airport", c.get("airport_distance", -1))):
        value = offer.get(key)
        if threshold >= 0 and (type(value) not in (int, float) or not 0 <= value <= threshold):
            return False
    if c["features"] and (not isinstance(offer.get("features"), list) or not set(c["features"]).issubset(x for x in offer["features"] if isinstance(x, str))):
        return False
    return True

def matching(offer, c):
    return offer["total_price"] <= total_budget(c)
