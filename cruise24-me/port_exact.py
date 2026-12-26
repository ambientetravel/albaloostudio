"""
port_exact.py — ports checked by hand, by their exact CruiseHost spelling.

Architecture credit: Albaloo Studio — albaloostudio.com

Why (26 Dec 2026): the word rules in port_countries.py had read "New York" as York in England
(26 stops with British entry rules and no US visa line), "Búzios" as Greece (its name ends in
"ios"), "Walvis Bay" as Croatia ("vis"), "Saint-Pierre et Miquelon" as the visa-free Seychelles
and "Parakas" in Peru as Türkiye. About 320 names had no country at all, Seattle among them.
The visa lines rest on this, so every name below was read against the route it sails on.

These win over every other rule. Two codes mean a leg that touches both countries.
"""

_TABLE = """
US: New York | Statue of Liberty, New York | Seattle | Dutch Harbor | Metlakatla
GU: Apra Harbour
MP: Saipan Mariana Islands | Pagan
CA: Battle Harbour | Beechey Island | Cap Wolstenholme, Nunavut | Churchill | Churchill, Canada | Corner Brook | Devon Island | Digges Island | Dundas Harbor, Devon Island | Erik Cove, Nunavut | Flexure Bay, Nunavut | Gannet Islands (Labrador) | Gjoa Haven | Grand Manan Island | Halford Island, Nunavut | High Bluff Island | Hopedale | Hudson Strait | Iqaluit, Baffin Island | King William Island | Kinngait (Cape Dorset), Nunavut | LAnse aux Meadows | Pangnirtung | Pond Inlet, Baffin Island | Prince Leopold Island | Qikiqtarjuaq | Rigolet | Saglek Fjord | Saqlek Fjord | St. Anthony | Strzelecki Harbour, Nunavut | Torngat Mountains National Park | Toronto | Tusket Islands
PM: St. Pierre et Miquelon
BM: Hamilton
BS: Cockburn Town, San Salvador
KY: Georgetown
GD: St. Georges
KN: Charlestown
VG: Norman Island
VC: Port Elizabeth
TT: Scarborough
JM: Port Antonio
DO: Santo Domingo
CO: Isla San Andres
GF: Ile Royale
BR: Abrolhos Archipelago | Angra Do Heroismo | Buzios | Cabo Frio | Fortaleza | Itajai | Natal | Porto Belo | Porto Seguro
PE: Parakas | Macchu Picchu
PE AR: Cuzco-Buenos Aires | Lima-Buenos Aires
EC: Bahia Bowditch, Santa Cruz | Cerro Brujo | Cerro Dragon | Darwin Bay, Genovesa | Elizabeth Bay | Fausto Llerena breeding Centre, Isla Santa Cruz | Floreana | Gardner Bay | Genovesa | Guayaquil | Isla Bartolomé, Las Bachas | Isla Fernandina, Puerto Espinoza | Isla Guy Fawkes | Isla Isabela | North Seymour | Post Office Bay, Floreana | Punta Espinoza | Punta Moreno | Punta Suarez | Punta Vicente Roca | Santa Cruz Ecuador | Sullivan Bay, Santiago | Tagus Cove
CL: Alexander Selkirk Island | Arica | Castro | Coquimbo | Garibaldi Clacier | Magdalena & Gabriel Canal | Pia Oeste Glacier | Pinguino de Humboldt / National Reserve | Pio-XI-Glacier | Seno Argostini | Seno Garibaldi | Seno Pia | Tempanos Glacier
FK: Carcass Island | Saunders Island
AQ: South Shetland Islands
SH: Ascension Island | Edinburgh of the Seven Seas/Tristan da Cunha | Gough Island / Tristan de Cunha | Nightingale Island | St. Helena
GB: Fishguard, Wales | Fort William | Isle of Canna | Isle of Mull | Isle of Skye | Kirkwall, Orkney Islands | Pembrokeshire National Park, Wales | Plymouth | Poole | Port Ellen | Portland Harbour | Portree | Portrush | St Mary's | Tresco
GB NL: London-Amsterdam
IE GB: Donegal – Loch Lomond
IM: Isle of Man | Douglas, Isle of Man
JE: St. Helier, Jersey
IE: Ballinskelligs | Bantry | Cliffs of Moher | Donegal | Dun Lagohaire | Kilronan / Aaran Islands
IS: Bolungarvik | Djupavik | Djupivogur | Drangey, Skagafjordur | Grimsey | Hofsos, Skagafjordur | Raudanes | Raufarhofn, Norðurþing | Stykkisholmur | Vestmannaeyjar
FO: Runavik
GL: Disko Bay | Expedition Ataa Sound | Fridtjof Nansen Halvo Glacier | Herjolfsnes | Kaiser Franz Josef Fjord | Kangerlussuaq | Kangerlussuaq Fjord | Sermiligaaq Fjord | Skjoldungenfjord | Stromfjord Nordre | Tasermiut Fjord | Tasiilaq | Uumannaq fjord | Uummannaq
NO: Alta | Arendal | Bodo | Eidfjord | Eigersund | Fosnavag | Harstad, Vesteralen Islands | Haugesund | Hellesylt | Kristiansand | Kristiansound, Rorvik | Leirvik | Lillesand | Narvik | Sandnes | Skjolden | Svartisen Glacier
SE: Helsingborg | Kalmar | Ystad | Örnsköldsvik
DK: Gudhjem | Nyborg
FI: Kalajoki | Mariehamn | Oulu | Rauma | Ulko Island (Ulgostamio) | Örö Iceland
EE: Saaremaa
DE: Bremerhaven | Mukran, Saßnitz, Rügen | Wismar
BE: Ostend
CH: St Moritz | St. Moritz
FR: Antibes | Banyuls-sur-Mer | Beaulieu-sur-Mer | Brest | Caen | Chalon-Sur-Saone | Cherbourg | Frejus | Gulf of Santa-Manza | L'Ile Rousse | La Rochelle | Lorient | Saint Raphael | Santa Amanza | Tournus
FR ES: Bordeaux-Madrid
IT FR: San Remo – Menton
ES: Algeciras | Castellon de la Plana | Ceuta | Gijon | Marbella | Puerto de la Estaca, El Hierro (Canary Islands, Spain) | San Sebastian | Villagarcia de Arousa
PT: Cascais | Entre os Rios | Entre-os-Rios | Figueira da Foz | Flores / The Azores | Horta, Azores | Lagos, Algarve | Oporto | Ponta Delgada, Azores | Praia da Vittoria, Azores | Rio Tejo | Setubal
IT: Barletta | Carloforto | Giglio | Imperia | Isola Capraia | Lerici | Palmarola | Pantelleria | Pesaro | Porto Empedocle | Porto Ercole | Porto Venere | San Remo | Savona | Taranto | Termini Imerese | Vibo Marina
MT: Mgarr
SI: Pirau
HR: Bol / Brac Island | Losinj | Ploce | Pomena, Mijet Island | Primosten | Rab | Veli Brijuni, Brijuni-Islands
ME: Portonovi
GR: Agia Anna | Astypalea | Cos | Cyclades | Kalambaka | Kastellorizo | Myrina | Nikouria | Ouranupoli
TR: Cappadocia | Dalyan River | Datca | Kekova | Kepez | Konya | Pamukkale
IL: Aschdod (Tel Aviv) | Haifa
DZ: Bejaia | Oran
MA: Safi
SN GM: Djiffer, Senegal – Banjul, The Gambia | Djiffer/Senegal – Banjul, The Gambia
SL: Aberdeen (Freeport) | Tokeh
CI: Abidjan
GH: Takoradi | Tema, Accra
TG: Lome
BJ: Cotonou
AO: Luanda
NA: Luderitz | Walvis Bay
ZA: Durban | Gqeberha (Port Elizabeth) | Langebaan | Richards Bay
RE: Pointe des Galets
MV: Male
IN: Jodhpur | Jodhpur – Narlai | Khajuraho | Nagaur – Jodhpur | Narlai | Narlai – Ranakpur – Udaipur | Udaipur | Varanasi | Varanasi – Khajuraho
IN LK: Kolkata – Colombo – Negombo
LK: Anuradhapura | Balapitiya – Galle | Galle | Hatton | Hatton – Balapitiya | Kandy | Kandy – Hatton | Negombo | Negombo – Pinnawala – Anuradhapura | Polonnaruwa – Minneriya – Sigiriya | Sigiriya – Dambulla – Kandy
VN: Ben Tre | Cho Gao Canal | My Tho
VN KH: Hoi An / Da Nang – Siem Reap
LA TH: Vientiane-Bangkok
MY: Bohey Dulang | Kinabatangan River | Kota Kinabalu
PH: Apo Riff | Bohol | Calangaman Island | Calayan, Babuyan Islands | Capul Island | Coron | Donsol | Puerto Princesa, Palawan | San Fernando | Sohoton Bay
ID: Alor Island | Asmat | Belitung Islands | Bitung, Sulawesi | Bunaken Marine Park | Jakarta | Kai Islands | Kalabahi | Karimunjawa Archipelago | Kenanga Village | Kupang | Lembar | Palopo, Sulawesi | Pare Pare, Sulawesi | Pink Beach | Pulau Lomblem | Pulau Papan | Pulau Sabalana | Pulau Satonde | Siladen Island | Tanimbar Islands | Triton Bay
JP: Akita | Hagi | Kerama Islands | Komatsushima | Matsuyama | Miya-Jima | Niigata | Ogi Harbour, Sado Island | Okayama – Naoshima Island | Oki Islands | Okushiri | Oshima Island | Sendal | Takamatsu | Toba | Tori-Shima | Uwajima
KR: Seogwipo
PG: Ali Island | Alotau | Alotau, New Guinea | Dobu Island | Doini Island | Fergusson Island | Garove Island | Jacquinot Bay | Kuiawa Island Kuyau | Madang | Rabaul
SB: Honiara, Guadalcanal | Kennedy Island | Koholite Island | Lata, Temotu Province | Salmon Islands | Santa Ana
VU: Ambrym Island | Champagne Bay | Espiritu Santo | Pentecost | Port Vila | Tanna
FJ: Fulanga Island | Kadavu | Leleuvia | Levuka | Somosomo | Tubou (Lakeba Island)
TO: Euaiki Island, Tonga | Neiafu, Vavau, Tonga | Uoleva Island
WS: Apia, Upolu
AS: Pago Pago
NU: Alofi, Niue
CK: Aitutaki | Palmerston, Cook Islands | Rarotonga
FM: Chuuk Island Truck | Kapingamarangi | Nukuoro Atoll (Pohnpei) | Pohnpei
PW: Koror
PF: Hatiheu | Rikitea, Gambier Islands
AU: Albany | Batemans Bay | Burnie, Tasmanien | Busselton | Cape Peron (Rockingham City) | Cape York | Careening Bay | Daintree Forest | Freshwater Cove | Horizontal Falls | Kakadu National Park | King George River Falls | Lacepede Islands | Lizard Island | Montebello Islands | Montgomery Reef | North Muiron Island | Shute Harbour | Silky Oaks Lodge | Swift Bay | Talbot Bay | The Ghan | Thursday Island | Vansittart Bay | Wyndham | robe
NZ: Bay of Islands | Timaru
"""

EXACT: dict[str, tuple[str, ...]] = {}
for _row in _TABLE.strip().splitlines():
    _codes, _names = _row.split(":", 1)
    for _n in _names.split("|"):
        if _n.strip() in EXACT:
            raise ValueError(f"port listed twice: {_n.strip()}")
        EXACT[_n.strip()] = tuple(_codes.split())

_JAPAN = {"Tokyo", "Kobe", "Osaka", "Yokohama", "Hiroshima", "Beppu", "Busan", "Naha (Okinawa)", "Kagoshima", "Nagasaki"}
# The same name in two countries: the rest of the route decides.
BY_ROUTE = {
    "Kochi": lambda r: ("JP",) if _JAPAN & set(r) else ("IN",),
    "St. John": lambda r: ("CA",) if any("Maine" in p or "Nova Scotia" in p or p.startswith("Bay of Fundy") for p in r) else ("VI",),
    "Newcastle": lambda r: ("AU",) if "Sydney" in r else ("GB",),
    "FALMOUTH": lambda r: ("JM",) if any(p in r for p in ("Miami", "Cozumel", "Ochos Rios", "Georgetown")) else ("GB",),
}

# Source spellings a reader would trip over.
SPELLING = {
    "Konstanza, Cernavoda": "Constanta, Cernavoda",
    "Cruise in the Antarctica": "Cruising in Antarctica",
    "Pirau": "Piran", "Sendal": "Sendai", "Parakas": "Paracas", "Dun Lagohaire": "Dún Laoghaire", "FALMOUTH": "Falmouth", "robe": "Robe",
    "Hongkong": "Hong Kong", "Capetown": "Cape Town", "Inchon, Seoul": "Incheon (Seoul)", "Cos": "Kos", "Salmon Islands": "Solomon Islands",
    "Örö Iceland": "Örö", "Garibaldi Clacier": "Garibaldi Glacier", "Saguennay": "Saguenay", "Machu Pichu": "Machu Picchu",
    "Macchu Picchu": "Machu Picchu", "Aschdod (Tel Aviv)": "Ashdod (Tel Aviv)", "Danzig": "Gdańsk", "LAnse aux Meadows": "L'Anse aux Meadows",
    "Lyttleton": "Lyttelton", "Mitilini, Lesbos": "Mytilene", "Saqlek Fjord": "Saglek Fjord", "Buzios": "Búzios", "Seno Argostini": "Seno Agostini",
    "Tarascone": "Tarascon", "Myako-Jima": "Miyako-jima", "Miyako-Jima (Sakishima Islands)": "Miyako-jima", "Apo Riff": "Apo Reef",
    "Chuuk Island Truck": "Chuuk (Truk)", "Burnie, Tasmanien": "Burnie", "Malakka": "Malacca", "Bay of Fundy-": "Bay of Fundy",
    "Isle of Noss, Shetland Inseln": "Isle of Noss", "Pomena, Mijet Island": "Pomena (Mljet)", "Praia da Vittoria, Azores": "Praia da Vitória",
    "Aberdeen (Freeport)": "Freetown (Aberdeen)", "Leixoes (Porto)": "Porto (Leixões)", "Oporto": "Porto",
    "San Sebastian": "San Sebastián", "St. Pierre et Miquelon": "Saint-Pierre et Miquelon", "St. Georges": "St George's (Grenada)",
}


def countries(port: str, route) -> tuple[str, ...] | None:
    if port in BY_ROUTE:
        return BY_ROUTE[port](route)
    return EXACT.get(port)
