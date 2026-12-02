"""Curated IATA directory. Norway: scheduled passenger airport list plus Værøy.
Other countries: selected major and leisure airports, not exhaustive.
Sources: https://airportmiles.com/airports/norway ; https://www.avinor.no/
"""
COUNTRIES={}
AIRPORTS={}
for line in """NO|Norge / Norway|OSL:Oslo Gardermoen;TRD:Trondheim Værnes;BGO:Bergen Flesland;SVG:Stavanger Sola;TRF:Sandefjord Torp;TOS:Tromsø;BOO:Bodø;AES:Ålesund;EVE:Harstad/Narvik Evenes;KRS:Kristiansand;HAU:Haugesund;ALF:Alta;MOL:Molde;KKN:Kirkenes;KSU:Kristiansund;LYR:Longyearbyen Svalbard;BDU:Bardufoss;LKN:Leknes;HOV:Ørsta/Volda;HFT:Hammerfest;SKN:Stokmarknes;MQN:Mo i Rana;BNN:Brønnøysund;FRO:Florø;SVJ:Svolvær;SSJ:Sandnessjøen;VDS:Vadsø;MJF:Mosjøen;ANX:Andøya;FDE:Førde;SOG:Sogndal;LKL:Lakselv;RVK:Rørvik;SDN:Sandane;OSY:Namsos;SRP:Stord;HAA:Hasvik;VAW:Vardø;MEH:Mehamn;BJF:Båtsfjord;HVG:Honningsvåg;OLA:Ørland;SOJ:Sørkjosen;RRS:Røros;BVG:Berlevåg;RET:Røst;VRY:Værøy
SE|Sverige / Sweden|ARN:Stockholm Arlanda;GOT:Göteborg;MMX:Malmö;NYO:Stockholm Skavsta;BMA:Stockholm Bromma;LLA:Luleå;UME:Umeå;KRN:Kiruna;VBY:Visby;OSD:Östersund;SFT:Skellefteå
DK|Danmark / Denmark|CPH:København;BLL:Billund;AAL:Aalborg;AAR:Aarhus;RNN:Bornholm;EBJ:Esbjerg;SGD:Sønderborg
FI|Finland|HEL:Helsinki;RVN:Rovaniemi;OUL:Oulu;TKU:Turku;KTT:Kittilä;IVL:Ivalo;KUO:Kuopio;VAA:Vaasa
IS|Island / Iceland|KEF:Keflavík;RKV:Reykjavík;AEY:Akureyri
FO|Færøyene / Faroe Islands|FAE:Vágar
GB|Storbritannia / United Kingdom|LHR:London Heathrow;LGW:London Gatwick;STN:London Stansted;LTN:London Luton;LCY:London City;MAN:Manchester;EDI:Edinburgh;BHX:Birmingham;GLA:Glasgow;BRS:Bristol;NCL:Newcastle
IE|Irland / Ireland|DUB:Dublin;ORK:Cork;SNN:Shannon
NL|Nederland / Netherlands|AMS:Amsterdam Schiphol;EIN:Eindhoven;RTM:Rotterdam
BE|Belgia / Belgium|BRU:Brussel;CRL:Charleroi
DE|Tyskland / Germany|FRA:Frankfurt;MUC:München;BER:Berlin;DUS:Düsseldorf;HAM:Hamburg;CGN:Köln/Bonn;STR:Stuttgart;HAJ:Hannover;NUE:Nürnberg
FR|Frankrike / France|CDG:Paris Charles de Gaulle;ORY:Paris Orly;NCE:Nice;LYS:Lyon;MRS:Marseille;BOD:Bordeaux;TLS:Toulouse
ES|Spania / Spain|MAD:Madrid;BCN:Barcelona;AGP:Málaga;ALC:Alicante;PMI:Mallorca;IBZ:Ibiza;LPA:Gran Canaria;TFS:Tenerife Sør;TFN:Tenerife Nord;ACE:Lanzarote;FUE:Fuerteventura;VLC:Valencia;SVQ:Sevilla;BIO:Bilbao
PT|Portugal|LIS:Lisboa;OPO:Porto;FAO:Faro;FNC:Madeira;PDL:Azorene
IT|Italia / Italy|FCO:Roma Fiumicino;CIA:Roma Ciampino;MXP:Milano Malpensa;LIN:Milano Linate;BGY:Bergamo;VCE:Venezia;NAP:Napoli;CTA:Catania;PMO:Palermo;OLB:Olbia;BLQ:Bologna;PSA:Pisa
GR|Hellas / Greece|ATH:Athen;HER:Kreta Heraklion;CHQ:Kreta Chania;RHO:Rhodos;CFU:Korfu;KGS:Kos;JTR:Santorini;JMK:Mykonos;ZTH:Zakynthos;SKG:Thessaloniki
CY|Kypros / Cyprus|LCA:Larnaka;PFO:Pafos
MT|Malta|MLA:Malta
AT|Østerrike / Austria|VIE:Wien;SZG:Salzburg;INN:Innsbruck
CH|Sveits / Switzerland|ZRH:Zürich;GVA:Genève;BSL:Basel
PL|Polen / Poland|WAW:Warszawa;KRK:Kraków;GDN:Gdańsk;WRO:Wrocław;KTW:Katowice
CZ|Tsjekkia / Czechia|PRG:Praha
HU|Ungarn / Hungary|BUD:Budapest
HR|Kroatia / Croatia|SPU:Split;DBV:Dubrovnik;ZAG:Zagreb;ZAD:Zadar
ME|Montenegro|TIV:Tivat;TGD:Podgorica
AL|Albania|TIA:Tirana
RO|Romania|OTP:București
BG|Bulgaria|SOF:Sofia;VAR:Varna;BOJ:Burgas
RS|Serbia|BEG:Beograd
BA|Bosnia-Hercegovina|SJJ:Sarajevo
SI|Slovenia|LJU:Ljubljana
SK|Slovakia|BTS:Bratislava
EE|Estland / Estonia|TLL:Tallinn
LV|Latvia|RIX:Riga
LT|Litauen / Lithuania|VNO:Vilnius
TR|Tyrkia / Türkiye|IST:Istanbul;SAW:Istanbul Sabiha Gökçen;AYT:Antalya;DLM:Dalaman;BJV:Bodrum;ADB:Izmir
EG|Egypt|HRG:Hurghada;SSH:Sharm el-Sheikh;CAI:Kairo;RMF:Marsa Alam;LXR:Luxor;ASW:Aswan
MV|Maldivene / Maldives|MLE:Malé;GAN:Gan
SC|Seychellene / Seychelles|SEZ:Mahé;PRI:Praslin
BS|Bahamas|NAS:Nassau;FPO:Freeport;GGT:Exuma;ELH:North Eleuthera;MHH:Marsh Harbour
MU|Mauritius|MRU:Mauritius
TZ|Tanzania / Zanzibar|ZNZ:Zanzibar;JRO:Kilimanjaro;DAR:Dar es Salaam
KE|Kenya|NBO:Nairobi;MBA:Mombasa
ZA|Sør-Afrika / South Africa|CPT:Cape Town;JNB:Johannesburg;DUR:Durban
MA|Marokko / Morocco|RAK:Marrakech;AGA:Agadir;CMN:Casablanca;TNG:Tanger
TN|Tunisia|TUN:Tunis;DJE:Djerba;NBE:Enfidha
CV|Kapp Verde / Cape Verde|SID:Sal;BVC:Boa Vista;RAI:Praia
AE|Emiratene / UAE|DXB:Dubai;DWC:Dubai Al Maktoum;AUH:Abu Dhabi;SHJ:Sharjah
QA|Qatar|DOH:Doha
OM|Oman|MCT:Muscat;SLL:Salalah
SA|Saudi-Arabia|JED:Jeddah;RUH:Riyadh
JO|Jordan|AMM:Amman;AQJ:Aqaba
IL|Israel|TLV:Tel Aviv
TH|Thailand|BKK:Bangkok Suvarnabhumi;DMK:Bangkok Don Mueang;HKT:Phuket;KBV:Krabi;USM:Koh Samui;CNX:Chiang Mai
VN|Vietnam|HAN:Hanoi;SGN:Ho Chi Minh-byen;DAD:Da Nang;PQC:Phu Quoc
ID|Indonesia / Bali|DPS:Bali Denpasar;CGK:Jakarta;LOP:Lombok
MY|Malaysia|KUL:Kuala Lumpur;LGK:Langkawi;PEN:Penang;BKI:Kota Kinabalu
SG|Singapore|SIN:Singapore Changi
PH|Filippinene / Philippines|MNL:Manila;CEB:Cebu;MPH:Boracay;PPS:Puerto Princesa
LK|Sri Lanka|CMB:Colombo
IN|India|DEL:Delhi;BOM:Mumbai;GOI:Goa Dabolim;GOX:Goa Mopa;COK:Kochi
NP|Nepal|KTM:Kathmandu
CN|Kina / China|PEK:Beijing Capital;PKX:Beijing Daxing;PVG:Shanghai Pudong;CAN:Guangzhou;SZX:Shenzhen
HK|Hongkong / Hong Kong|HKG:Hongkong
TW|Taiwan|TPE:Taipei
JP|Japan|HND:Tokyo Haneda;NRT:Tokyo Narita;KIX:Osaka Kansai;CTS:Sapporo;OKA:Okinawa
KR|Sør-Korea / South Korea|ICN:Seoul Incheon;PUS:Busan;CJU:Jeju
AU|Australia|SYD:Sydney;MEL:Melbourne;BNE:Brisbane;PER:Perth;CNS:Cairns;ADL:Adelaide
NZ|New Zealand|AKL:Auckland;CHC:Christchurch;ZQN:Queenstown
FJ|Fiji|NAN:Nadi
PF|Fransk Polynesia|PPT:Tahiti;BOB:Bora Bora
US|USA|JFK:New York JFK;EWR:Newark;LGA:New York LaGuardia;LAX:Los Angeles;SFO:San Francisco;MIA:Miami;MCO:Orlando;FLL:Fort Lauderdale;LAS:Las Vegas;ORD:Chicago;BOS:Boston;IAD:Washington Dulles;ATL:Atlanta;DFW:Dallas;SEA:Seattle;DEN:Denver;HNL:Honolulu;OGG:Maui;KOA:Kona
CA|Canada|YYZ:Toronto;YVR:Vancouver;YUL:Montréal;YYC:Calgary
MX|Mexico|CUN:Cancún;TQO:Tulum;MEX:Mexico City;SJD:Los Cabos;PVR:Puerto Vallarta
DO|Den dominikanske republikk|PUJ:Punta Cana;SDQ:Santo Domingo;POP:Puerto Plata
JM|Jamaica|MBJ:Montego Bay;KIN:Kingston
CU|Cuba|HAV:Havana;VRA:Varadero
BB|Barbados|BGI:Barbados
AW|Aruba|AUA:Aruba
CW|Curaçao|CUR:Curaçao
TC|Turks- og Caicosøyene|PLS:Providenciales
LC|Saint Lucia|UVF:Saint Lucia
AG|Antigua og Barbuda|ANU:Antigua
CR|Costa Rica|SJO:San José;LIR:Liberia
PA|Panama|PTY:Panama City
CO|Colombia|BOG:Bogotá;CTG:Cartagena
BR|Brasil / Brazil|GRU:São Paulo;GIG:Rio de Janeiro;REC:Recife;SSA:Salvador
PE|Peru|LIM:Lima
CL|Chile|SCL:Santiago
AR|Argentina|EZE:Buenos Aires
EC|Ecuador|UIO:Quito;GPS:Galápagos Baltra
RE|Réunion|RUN:Réunion
MG|Madagaskar|NOS:Nosy Be
BH|Bahrain|BAH:Bahrain
KW|Kuwait|KWI:Kuwait
KH|Kambodsja / Cambodia|SAI:Siem Reap;KTI:Phnom Penh Techo
LA|Laos|VTE:Vientiane
BN|Brunei|BWN:Bandar Seri Begawan
BT|Bhutan|PBH:Paro
GE|Georgia|TBS:Tbilisi
AM|Armenia|EVN:Jerevan
AZ|Aserbajdsjan|GYD:Baku
KZ|Kasakhstan|ALA:Almaty
UZ|Usbekistan|TAS:Tasjkent
LU|Luxembourg|LUX:Luxembourg
MD|Moldova|RMO:Chișinău""".splitlines():
    country,label,rows=line.split("|")
    COUNTRIES[country]=label
    for row in rows.split(";"):
        code,name=row.split(":",1)
        AIRPORTS[code]=(country,name)

def selected_codes(value):
    values=value if isinstance(value,list) else [value or ""]
    if any(not isinstance(v,str) for v in values):
        raise ValueError("invalid_codes")
    return list(dict.fromkeys(token.strip().upper() for v in values for token in v.split(",") if token.strip()))

def canonical_codes(value):
    return ",".join(selected_codes(value))

def country_airports(countries):
    values=selected_codes(countries)
    result=[code for code,(country,_) in AIRPORTS.items() if country in values]
    if any(not any(country==v for country,_ in AIRPORTS.values()) for v in values):
        raise ValueError("country_airports_missing")
    return result

def origin_airports(c):
    return list(dict.fromkeys(selected_codes(c.get("airports",""))+country_airports(c.get("origin_countries","")))) or [""]

def flight_destinations(c):
    countries=selected_codes(c.get("countries",""))
    explicit=selected_codes(c.get("destination_airports",""))
    if explicit and countries:
        if any(code not in AIRPORTS or AIRPORTS[code][0] not in countries for code in explicit):
            raise ValueError("airport_country_conflict")
        return explicit
    return explicit or country_airports(countries) or [""]

def airport_options():
    return [{"value":code,"label":f"{COUNTRIES[country]} · {name} ({code})"} for code,(country,name) in AIRPORTS.items()]

def country_options(groups=False):
    return [{"value":code,"label":f"{name} ({code})"+(f" · {sum(c==code for c,_ in AIRPORTS.values())} airports" if groups else "")} for code,name in COUNTRIES.items()]
