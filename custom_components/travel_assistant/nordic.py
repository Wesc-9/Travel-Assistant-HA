"""Documented Nordic endpoints; currency conversions are reference values, not checkout quotes."""
import asyncio
import hashlib
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_CEILING
from time import monotonic
from xml.etree import ElementTree
from .locations import AIRPORTS

SOURCES={
    "NO":("www.restplass.no","NOK"),
    "SE":("www.sistaminuten.se","SEK"),
    "DK":("www.afbudsrejser.dk","DKK"),
    "FI":("www.akkilahdot.fi","EUR"),
}
FX_URL="https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml"

def query_market(query,flight=False):
    origin=dict(query).get("orig" if flight else "origin_airport_code")
    return AIRPORTS.get(origin,("NO",None))[0]

def endpoint(market,flight=False):
    if market not in SOURCES:
        raise ValueError("unsupported_origin_market")
    host,currency=SOURCES[market]
    return "https://"+host+"/services/"+("flights" if flight else "charter")+"/api_search",currency

def parse_rates(xml,today):
    try:
        root=ElementTree.fromstring(xml)
        day=next(x for x in root.iter() if "time" in x.attrib)
        stamp=date.fromisoformat(day.attrib["time"])
        if not 0<=(today-stamp).days<=7:raise ValueError("FX rate outdated")
        rates={"EUR":Decimal(1)}
        for row in day:
            code=row.get("currency")
            if code in ("NOK","SEK","DKK"):
                value=Decimal(row.attrib["rate"])
                if not value.is_finite() or value<=0:raise ValueError("Invalid FX rate")
                rates[code]=value
        if not {"NOK","SEK","DKK"}.issubset(rates):raise ValueError("FX rate missing")
        return stamp,{k:rates["NOK"]/v for k,v in rates.items()}
    except (ElementTree.ParseError,StopIteration,KeyError,InvalidOperation,TypeError,ArithmeticError) as exc:
        raise ValueError("Invalid ECB response") from exc

def convert_offers(offers,market,stamp,rate):
    if market=="NO":return offers
    currency=SOURCES[market][1]
    def nok(value):
        return int((Decimal(value)*rate).to_integral_value(rounding=ROUND_CEILING))
    for o in offers:
        if o["currency"]!=currency:raise ValueError("Unexpected currency")
        o.update(sales_market=market.lower(),original_currency=currency,original_price=o["total_price"],fx_date=stamp.isoformat(),fx_rate=str(rate))
        o["total_price"]=nok(o["total_price"])
        o["currency"]="NOK"
        if type(o.get("price_per_pers")) is int:o["price_per_pers"]=nok(o["price_per_pers"])
        bag=o.get("baggage")
        if isinstance(bag,dict) and type(bag.get("fee_amount")) is int:
            o["baggage"]={**bag,"fee_amount":nok(bag["fee_amount"])}
        if o.get("hotel_key"):
            o["hotel_key"]=hashlib.sha256((market+":"+o["hotel_key"]).encode()).hexdigest()
    return offers

class NordicRates:
    def __init__(self,session,timeout):
        self.session=session
        self.timeout=timeout
        self.lock=asyncio.Lock()
        self.cached=None
        self.retry_at=0
    async def get(self,currency,today):
        async with self.lock:
            now=monotonic()
            if self.cached and now<self.cached[0]+21600 and 0<=(today-self.cached[1]).days<=7:
                return self.cached[1],self.cached[2][currency]
            if now<self.retry_at:raise ValueError("FX lookup temporarily unavailable")
            self.retry_at=now+900
            try:
                async with self.session.get(FX_URL,timeout=self.timeout,allow_redirects=False) as response:
                    if response.status!=200:raise ValueError("ECB HTTP error")
                    data=await response.content.read(65537)
                    if len(data)>65536:raise ValueError("ECB response too large")
                    stamp,rates=parse_rates(data,today)
                self.cached=(now,stamp,rates)
                return stamp,rates[currency]
            except Exception:
                raise ValueError("ECB reference rate unavailable") from None
