"""Conservative airport-to-region hints, not a complete aviation database.

Only known IATA codes are mapped; other airports are UNKNOWN and require manual
category override. Never silently assign an unknown airport to Europe.
"""
from __future__ import annotations
from .standards import published_standard

NORDIC_PLUS={"NO","SE","DK","FI","EE","LV","LT","PL","DE"}
EUROPE={"NO","SE","DK","FI","EE","LV","LT","PL","DE","GB","FR","ES","PT","IT","NL","BE","AT","CH","CZ","GR","IE","IS","HR","HU","RO","BG","CY","MT","LU","SK","SI","RS","ME","AL","BA","MK"}
AIRPORT_COUNTRIES={
"OSL":"NO","TRD":"NO","BGO":"NO","SVG":"NO","TOS":"NO","BOO":"NO","EVE":"NO",
"AES":"NO","KRS":"NO","MOL":"NO","ALF":"NO","LYR":"NO","HAU":"NO",
"ARN":"SE","GOT":"SE","MMX":"SE","UME":"SE",
"CPH":"DK","BLL":"DK","AAL":"DK",
"HEL":"FI","OUL":"FI","TMP":"FI","RVN":"FI",
"TLL":"EE","RIX":"LV","VNO":"LT","WAW":"PL","KRK":"PL","GDN":"PL",
"BER":"DE","FRA":"DE","MUC":"DE","HAM":"DE","DUS":"DE",
"LHR":"GB","LGW":"GB","MAN":"GB","EDI":"GB",
"CDG":"FR","ORY":"FR","NCE":"FR","LYS":"FR",
"BCN":"ES","MAD":"ES","AGP":"ES","ALC":"ES","PMI":"ES",
"LIS":"PT","OPO":"PT","FCO":"IT","MXP":"IT","VCE":"IT",
"AMS":"NL","BRU":"BE","VIE":"AT","ZRH":"CH","PRG":"CZ",
"ATH":"GR","DUB":"IE","KEF":"IS","ZAG":"HR","BUD":"HU",
"OTP":"RO","SOF":"BG",
"JFK":"US","EWR":"US","LAX":"US","SFO":"US","ORD":"US","BOS":"US","MIA":"US",
"ATL":"US","IAD":"US","SEA":"US","DEN":"US","DFW":"US",
"YYZ":"CA","YVR":"CA","YUL":"CA","MEX":"MX",
"GRU":"BR","EZE":"AR","SCL":"CL","LIM":"PE",
"HND":"JP","NRT":"JP","KIX":"JP","ICN":"KR","PVG":"CN","PEK":"CN","HKG":"HK",
"BKK":"TH","SIN":"SG","KUL":"MY","SGN":"VN","HAN":"VN","MNL":"PH","CGK":"ID",
"DEL":"IN","BOM":"IN","DXB":"AE","DOH":"QA",
"CAI":"EG","CMN":"MA","JNB":"ZA","CPT":"ZA","NBO":"KE",
"SYD":"AU","MEL":"AU","AKL":"NZ",
}
N_AMERICA={"US","CA"}
ASIA={"JP","KR","CN","HK","TH","SG","MY","VN","PH","ID","IN","AE","QA"}
PARTNER_COUNTRY_ZONES={
**{c:"europe" for c in EUROPE},
**{c:"north_america" for c in N_AMERICA},
"MX":"central_america","BR":"south_america","AR":"south_america",
"CL":"south_america","PE":"south_america",
"EG":"north_africa_middle_east","MA":"north_africa_middle_east",
"AE":"north_africa_middle_east","QA":"north_africa_middle_east",
"ZA":"southern_africa","KE":"southern_africa",
"JP":"central_east_south_asia","KR":"central_east_south_asia",
"CN":"central_east_south_asia","HK":"central_east_south_asia",
"IN":"central_east_south_asia",
"TH":"southeast_asia","SG":"southeast_asia","MY":"southeast_asia",
"VN":"southeast_asia","PH":"southeast_asia","ID":"southeast_asia",
"AU":"pacific","NZ":"pacific",
}
SAS_BOOKING="https://www.sas.no/eurobonus/bonusreiser"
PARTNER_BOOKING="https://www.sas.no/eurobonus/poeng/bruke/partnerbonusreiser/"


def fare_reference(preferences: dict, origin: str, destination: str, cabin: str) -> dict:
    """Compute a chart reference only for known, unambiguous route categorization."""
    program=preferences.get("fare_program","sas")
    if preferences.get("standard_mode")=="custom":
        return published_standard(preferences,cabin)
    if not preferences.get("auto_zone",True):
        return published_standard(preferences,cabin)
    from_country=AIRPORT_COUNTRIES.get(origin.upper())
    to_country=AIRPORT_COUNTRIES.get(destination.upper())
    if not from_country or not to_country:
        return {"points":None,"return_points":None,"reference_type":"unmapped",
                "source_url":None,"label":"Ukjent flyplass – velg manuelt prisområde",
                "basis":"Unknown route zone","fare_program":program}
    p=dict(preferences)
    if program=="sas":
        if from_country==to_country and from_country in {"NO","SE","DK"}:
            category="domestic"
        elif from_country in NORDIC_PLUS and to_country in NORDIC_PLUS:
            category="nordic_plus"
        elif from_country in EUROPE and to_country in EUROPE:
            category="nordic_plus_europe" if (
                from_country in NORDIC_PLUS or to_country in NORDIC_PLUS) else "europe_europe"
        elif ((from_country in NORDIC_PLUS and to_country in N_AMERICA|ASIA)
              or (to_country in NORDIC_PLUS and from_country in N_AMERICA|ASIA)):
            category="asia_north_america"
        else:
            category=None
        if category is None:
            return {"points":None,"return_points":None,
                    "reference_type":"unmapped","source_url":None,
                    "label":"Ingen offisiell automatisk SAS-sone","basis":"Unknown route zone",
                    "fare_program":program}
        p["sas_category"]=category
    else:
        origin_zone=PARTNER_COUNTRY_ZONES.get(from_country)
        dest_zone=PARTNER_COUNTRY_ZONES.get(to_country)
        if not origin_zone or not dest_zone:
            return {"points":None,"return_points":None,"reference_type":"unmapped",
                    "source_url":None,"label":"Ukjent partnerregion",
                    "basis":"Unknown partner zone","fare_program":program}
        # The partner chart has special domestic return fares.
        domestic = {"NO":"domestic_norway","SE":"domestic_sweden",
                    "DK":"domestic_denmark","ES":"domestic_spain",
                    "FR":"domestic_france"}
        if from_country==to_country and from_country in domestic:
            origin_zone=dest_zone=domestic[from_country]
        p["partner_origin_zone"]=origin_zone
        p["partner_destination_zone"]=dest_zone
    result=published_standard(p,cabin)
    return {**result,"automatically_inferred":True}


def booking_url(preferences: dict)->str:
    """Verified entry page, not a fabricated date-prefilled deep link."""
    return PARTNER_BOOKING if preferences.get("fare_program")=="partner" else SAS_BOOKING
