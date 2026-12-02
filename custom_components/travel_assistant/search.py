"""Pure search validation, query construction and offer parsing."""
from datetime import date, timedelta
import hashlib
import json
import re
from urllib.parse import urlsplit

URL = "https://www.restplass.no/services/charter/api_search"
FEATURES = ("ac", "adultsonly", "apartment", "bar", "childspool", "gym", "heatedpool", "kidsclub", "pool", "seaview", "restaurant", "spa")
BOARDS = ("any", "breakfast", "half_board", "full_board", "all_inclusive")
FIELDS = ("offer_id", "hotel_name", "destination_name", "country_code", "country_name", "origin_airport_code", "destination_airport_code", "departure_date", "return_date", "number_of_nights", "room_type", "supplier_name", "total_price", "price_per_pers", "currency", "rating", "guest_rating", "hotel_image", "url", "features", "distance_beach", "temp_air_day", "temp_water")
DEFAULTS = dict(name="Reisesøk", airports="OSL", countries="", destination="", hotel="", adults=2, children=0, infants=0, nights=7, stars=0, guest_rating=0, board="any", features=[], direct=False, beach=-1, temperature=0, budget=25000, budget_mode="total", interval=60, notify_service="", enabled=True)

def codes(value, size):
    items = list(dict.fromkeys(x.strip().upper() for x in value.split(",") if x.strip()))
    if any(not re.fullmatch(r"[A-Z]{%d}" % size, x) for x in items):
        raise ValueError("invalid_codes")
    return items or [""]

def validate(config, today):
    a, c = codes(config["airports"], 3), codes(config["countries"], 2)
    if len(a) * len(c) > 4:
        raise ValueError("too_many_routes")
    start, end = date.fromisoformat(config["start"]), date.fromisoformat(config["end"])
    if end < max(start, today) + timedelta(days=config["nights"]):
        raise ValueError("invalid_dates")
    if not config["name"].strip():
        raise ValueError("invalid_name")
    if config["notify_service"] and not re.fullmatch(r"mobile_app_[a-z0-9_]+", config["notify_service"]):
        raise ValueError("invalid_notify")

def total_budget(c):
    return c["budget"] * (c["adults"] + c["children"] + c["infants"]) if c["budget_mode"] == "per_person" else c["budget"]

def queries(c, today):
    start = max(date.fromisoformat(c["start"]), today)
    end = date.fromisoformat(c["end"])
    if end < start + timedelta(days=c["nights"]):
        return []
    base = {"adults": c["adults"], "children": c["children"], "infants": c["infants"], "number_of_nights": c["nights"], "depart_date_min": str(start)+"T00:00:00Z", "return_date_max": str(end)+"T23:59:59Z", "sort": "price_asc", "limit": 10}
    for key, val in (("destination_name", c["destination"].strip()), ("hotel_name", c["hotel"].strip()), ("rating", c["stars"]), ("guest_rating", c["guest_rating"]), ("temp_air_day_min", c["temperature"])):
        if val:
            base[key] = val
    if c["board"] != "any":
        base["board_type"] = c["board"]
    if c["direct"]:
        base["direct_flight"] = "true"
    if c["beach"] >= 0:
        base["distance_beach"] = c["beach"]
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
        if not https_url(offer.get("hotel_image")):
            offer.pop("hotel_image", None)
        offers.append(offer)
    if payload["results"] and not offers:
        raise ValueError("No valid NOK offers in nonempty response")
    return sorted(offers, key=lambda x: x["total_price"])

def identity(offer):
    fields = ("hotel_name", "country_code", "destination_name", "origin_airport_code", "destination_airport_code", "departure_date", "return_date", "room_type", "supplier_name")
    return hashlib.sha256(json.dumps([offer.get(k) for k in fields], ensure_ascii=False).encode()).hexdigest()

def within_dates(offer, config, today):
    start = max(date.fromisoformat(config["start"]), today)
    end = date.fromisoformat(config["end"])
    dep = date.fromisoformat(offer["departure_date"][:10])
    ret = date.fromisoformat(offer["return_date"][:10])
    return start <= dep <= ret <= end and offer.get("number_of_nights") == config["nights"]

def matching(offer, c):
    return offer["total_price"] <= total_budget(c)
