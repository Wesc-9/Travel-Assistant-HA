"""Human-friendly, searchable airport names for Home Assistant dropdowns.

The picker's visible name is only a label; the stored value stays the IATA
code. Unknown three-letter IATA codes are also accepted as custom values.
No network lookup or API key is needed to configure the integration.
"""
from __future__ import annotations

from .airports import AIRPORT_COUNTRIES

AIRPORT_NAMES = {
    "OSL":"Oslo – Gardermoen","TRD":"Trondheim – Værnes",
    "BGO":"Bergen – Flesland","SVG":"Stavanger – Sola",
    "TOS":"Tromsø – Langnes","BOO":"Bodø",
    "EVE":"Harstad/Narvik – Evenes","AES":"Ålesund – Vigra",
    "KRS":"Kristiansand – Kjevik","MOL":"Molde – Årø",
    "ALF":"Alta","LYR":"Longyearbyen – Svalbard","HAU":"Haugesund – Karmøy",
    "ARN":"Stockholm – Arlanda","GOT":"Göteborg – Landvetter",
    "MMX":"Malmö – Sturup","UME":"Umeå",
    "CPH":"København – Kastrup","BLL":"Billund","AAL":"Aalborg",
    "HEL":"Helsinki – Vantaa","OUL":"Oulu","TMP":"Tampere","RVN":"Rovaniemi",
    "TLL":"Tallinn","RIX":"Riga","VNO":"Vilnius",
    "WAW":"Warszawa – Chopin","KRK":"Kraków","GDN":"Gdańsk",
    "BER":"Berlin – Brandenburg","FRA":"Frankfurt",
    "MUC":"München","HAM":"Hamburg","DUS":"Düsseldorf",
    "LHR":"London – Heathrow","LGW":"London – Gatwick",
    "MAN":"Manchester","EDI":"Edinburgh",
    "CDG":"Paris – Charles de Gaulle","ORY":"Paris – Orly",
    "NCE":"Nice","LYS":"Lyon",
    "BCN":"Barcelona – El Prat","MAD":"Madrid – Barajas",
    "AGP":"Málaga","ALC":"Alicante","PMI":"Palma de Mallorca",
    "LIS":"Lisboa","OPO":"Porto",
    "FCO":"Roma – Fiumicino","MXP":"Milano – Malpensa","VCE":"Venezia",
    "AMS":"Amsterdam – Schiphol","BRU":"Brussel",
    "VIE":"Wien","ZRH":"Zürich","PRG":"Praha",
    "ATH":"Athen","DUB":"Dublin","KEF":"Reykjavík – Keflavík",
    "ZAG":"Zagreb","BUD":"Budapest","OTP":"București","SOF":"Sofia",
    "JFK":"New York – JFK","EWR":"New York – Newark",
    "LAX":"Los Angeles","SFO":"San Francisco","ORD":"Chicago – O'Hare",
    "BOS":"Boston","MIA":"Miami","ATL":"Atlanta","IAD":"Washington – Dulles",
    "SEA":"Seattle","DEN":"Denver","DFW":"Dallas/Fort Worth",
    "YYZ":"Toronto","YVR":"Vancouver","YUL":"Montréal","MEX":"Mexico City",
    "GRU":"São Paulo","EZE":"Buenos Aires","SCL":"Santiago de Chile",
    "LIM":"Lima","HND":"Tokyo – Haneda","NRT":"Tokyo – Narita",
    "KIX":"Osaka – Kansai","ICN":"Seoul – Incheon",
    "PVG":"Shanghai – Pudong","PEK":"Beijing – Capital","HKG":"Hongkong",
    "BKK":"Bangkok","SIN":"Singapore","KUL":"Kuala Lumpur",
    "SGN":"Ho Chi Minh-byen","HAN":"Hanoi",
    "MNL":"Manila","CGK":"Jakarta",
    "DEL":"New Delhi","BOM":"Mumbai",
    "DXB":"Dubai","DOH":"Doha","CAI":"Kairo","CMN":"Casablanca",
    "JNB":"Johannesburg","CPT":"Cape Town","NBO":"Nairobi",
    "SYD":"Sydney","MEL":"Melbourne","AKL":"Auckland",
}

def airport_choices():
    """Return sorted (code, display name) pairs for every known airport."""
    return [(code, f"{AIRPORT_NAMES.get(code, code)} ({code})")
            for code in sorted(AIRPORT_COUNTRIES,
                               key=lambda k: AIRPORT_NAMES.get(k, k).casefold())]
