#!/usr/bin/env python3
"""Voegt de bronnen samen tot site/data.js voor het ontwerp van de site.

Schrijft ook site/opvarenden.js (de namen per reis) en site/stand.js (de aantallen).

Leest: koppeling_mass_das.csv, de MaSS-records, data/das/*.csv en wat er in
data/globalise/ is opgehaald. Schepen waarvan de reizen nog niet zijn opgehaald,
krijgen geen route; draai dit script opnieuw als fetch_globalise.py klaar is.
"""
import csv
import glob
import html
import json
import math
import os
import re
from collections import Counter, defaultdict
from datetime import date
from statistics import median

HIER = os.path.dirname(os.path.abspath(__file__))
MASS_MAP = r"C:\AI\projects\mass-linked-data\data\records\nl"
GLOB = os.path.join(HIER, "data", "globalise")
BASIS = "https://id.globalise.nl/hdl:20.500.14722/"

# Schematische zeewegen (lat, lon); geen gevaren koersen.
EUR_KAAP = [(49.5, -5.5), (43, -11), (33, -16), (16, -24), (4, -24), (-15, -30), (-30, -20), (-35, 5), (-34.4, 18.2)]
KAAP_OOST = [(-36.5, 22), (-40, 45), (-40, 75), (-36, 95), (-20, 104), (-7.5, 104.5), (-6.0, 106.6)]
KAAP_ZUIDAZIE = [(-36, 25), (-32, 45), (-20, 58), (-5, 65), (5, 77)]


def lees_als_bestaat(pad, **kw):
    return lees(pad, **kw) if os.path.exists(pad) else []


def telt_mee(r, ook=()):
    """Regel uit een koppeltabel: de beoordeling gaat voor, anders alleen zekerheid hoog."""
    b = (r.get("beoordeling") or "").strip().lower()
    if b in ("ja", "akkoord"):
        return True
    if b == "nee":
        return False
    return r.get("zekerheid", "hoog") in ("hoog", *ook)


def rijksmonumenten(lit=None):
    uit = defaultdict(list)
    fotos = verrijking("beeldbank.json").get("monumenten", {})
    for r in lees_als_bestaat(os.path.join(HIER, "model", "rijksmonumenten_voc.csv"), delimiter=";"):
        if (r.get("beoordeling") or "").strip().lower() == "nee":
            continue
        uit[r["kamer"]].append({"nr": r["rijksmonumentnummer"], "naam": r["naam"],
                                "adres": ", ".join(x for x in (r["adres"], r["plaats"]) if x),
                                "lon": float(r["lon"]) if r["lon"] else None, "lat": float(r["lat"]) if r["lat"] else None,
                                "beeld": r["afbeelding"],
                                "fotos": fotos.get(r["rijksmonumentnummer"], {}).get("fotos", []),
                                "aantal_fotos": fotos.get(r["rijksmonumentnummer"], {}).get("aantal", 0),
                                "literatuur": (lit or {}).get(("monument", r["rijksmonumentnummer"]), [])})
    return dict(uit)


def verrijking(naam):
    """Een bestand van fetch_verrijking.py, of leeg als het er niet is."""
    pad = os.path.join(HIER, "data", "verrijking", naam)
    if not os.path.exists(pad):
        return {}
    with open(pad, encoding="utf-8") as f:
        return json.load(f)


def literatuur():
    """Boeken en artikelen per monument, wrak of schip (model/literatuur.csv), alleen wat meetelt."""
    uit = defaultdict(list)
    for r in lees_als_bestaat(os.path.join(HIER, "model", "literatuur.csv"), delimiter=";"):
        if telt_mee(r) and r["url"]:
            uit[(r["doel"], r["doel_id"])].append({"titel": r["titel"], "auteur": r["auteur"], "jaar": r["jaar"],
                                                   "url": r["url"], "soort": r["soort"]})
    for lijst in uit.values():
        lijst.sort(key=lambda x: (x["jaar"] or "9999", x["titel"]))
    return uit


# Oorzaak van het vergaan: alleen wat de zin uit Dutch-Asiatic Shipping letterlijk zegt. Volgorde telt.
OORZAKEN = [
    ("in gevecht of door de vijand verloren", r"captured|taken by|seized|conquered|(?:sunk|burnt|burned|destroyed|set on fire|blown up) by (?!fire|the crew|lightning|accident)|privateer|pirate|battle|fighting"),
    ("ontploft of verbrand", r"blown up|blew up|explo|burnt|burned|caught fire|on fire|by fire|lightning"),
    ("storm", r"storm|gale|hurricane|cyclone|typhoon|tempest"),
    ("aan de grond gelopen", r"ran aground|run aground|ran ashore|stranded|reef|shallows|sand-?bank|on the rocks|on a rock|aground"),
    ("vermist", r"missing|never (?:been )?heard|not heard of|disappeared|without a trace"),
]


def oorzaken(schepen):
    """Schrijft model/oorzaak_vergaan.csv en zet de oorzaak bij het schip. Een beoordeling 'nee' haalt hem weg."""
    pad = os.path.join(HIER, "model", "oorzaak_vergaan.csv")
    oud = {r["mass_id"]: r for r in lees_als_bestaat(pad, delimiter=";")}
    rijen = []
    for s in schepen:
        soort, woord = "", ""
        for naam, patroon in OORZAKEN:
            m = re.search(patroon, s["verlies"] or "", re.I)
            if m:
                soort, woord = naam, m.group(0)
                break
        vorige = oud.get(s["id"], {})
        beoordeling = vorige.get("beoordeling", "") if vorige.get("verlieszin", "") == (s["verlies"] or "") else ""
        s["oorzaak"] = soort if soort and beoordeling.strip().lower() != "nee" else ""
        if s["verlies"]:
            rijen.append({"mass_id": s["id"], "schip": s["naam"], "jaar": s["jaar"], "verlieszin": s["verlies"],
                          "oorzaak": soort, "trefwoord": woord, "beoordeling": beoordeling})
    with open(pad, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rijen[0]), delimiter=";")
        w.writeheader()
        w.writerows(rijen)


def samen_vergaan(schepen):
    """Schepen die binnen een week en binnen ongeveer 150 km van elkaar vergingen: dezelfde ramp."""
    def dag(s):
        try:
            return date.fromisoformat(s["datum"]).toordinal()
        except (TypeError, ValueError):
            return None
    met = [s for s in schepen if dag(s) and s["lat"] is not None]
    for a in met:
        buren = [b for b in met if b is not a and abs(dag(b) - dag(a)) <= 7 and afstand((a["lat"], a["lon"]), (b["lat"], b["lon"])) < 1.5]
        a["samen"] = [{"id": b["id"], "naam": b["naam"]} for b in sorted(buren, key=lambda b: b["naam"])] if len(buren) >= 2 else []
    for s in schepen:
        s.setdefault("samen", [])


THUIS = ("Texel", "Goeree", "Rammekens", "Wielingen", "Vlieland", "Maas", "Zeeland", "Vlissingen", "Veere", "Hellevoetsluis")


def dagen(a, b):
    try:
        n = (date.fromisoformat(b) - date.fromisoformat(a)).days
    except (TypeError, ValueError):
        return None
    return n if 0 <= n < 900 else None


def reisduren(alle):
    """Mediane duur van alle reizen in Dutch-Asiatic Shipping, uit en thuis."""
    uit = {}
    for richting, veld in (("heen", "heenreis"), ("terug", "terugreis")):
        rz = [r for r in alle if r[veld] == "1"]
        totaal = [n for n in (dagen(r["voyDepartureEDTF"], r["voyArrivalDateEDTF"]) for r in rz) if n and n > 60]
        kaap = [n for n in (dagen(r["voyDepartureEDTF"], r["voyCapeArrivalEDTF"]) for r in rz) if n and n > 30]
        lig = [n for n in (dagen(r["voyCapeArrivalEDTF"], r["voyCapeDepartureEDTF"]) for r in rz) if n is not None]
        uit[richting] = {"totaal": round(median(totaal)), "kaap": round(median(kaap)), "lig": round(median(lig)), "reizen": len(totaal)}
    return uit


def kamers_toelichting():
    """Per kamer een zin voor als er geen monument is (model/kamers_toelichting.csv)."""
    return {r["kamer"]: {"tekst": r["tekst"], "bron": r["bron_naam"], "url": r["bron_url"]}
            for r in lees_als_bestaat(os.path.join(HIER, "model", "kamers_toelichting.csv"), delimiter=";")}


def brieven(sid):
    """Documenten in het VOC-archief die de scheepsnaam noemen (fetch_brieven.py)."""
    pad = os.path.join(HIER, "data", "brieven", sid + ".json")
    if not os.path.exists(pad):
        return None
    with open(pad, encoding="utf-8") as f:
        d = json.load(f)
    schoon = lambda t: re.sub(r"\s+", " ", re.sub(r"\[([^\]]*)\]\{[^}]*\}", r"\1", t or "")).strip(" «»")
    return {"n": d["documenten"], "gekoppeld": d["via_koppeling"], "van": d["van"], "tot": d["tot"], "url": d["zoek_url"],
            "top": [{"id": t["id"], "titel": schoon(t["titel"])[:170], "datum": (t["datum"] or "").split(" / ")[0],
                     "plaats": t["plaats"] or "", "fragment": schoon(t["fragment"])[:230] if i == 0 else ""}
                    for i, t in enumerate(d["top"])]}


def gulden(t):
    """'5.107,14,8' (gulden, stuivers, penningen) -> 5107."""
    m = re.match(r"[\d.]+", t or "")
    return int(m.group().replace(".", "")) if m and m.group().strip(".") else 0


def lading_bgb():
    """Per DAS-schip: reizen met lading uit de Boekhouder-Generaal Batavia (fetch_bgb.py)."""
    pad = os.path.join(HIER, "data", "bgb", "lading.json")
    if not os.path.exists(pad):
        return {}, {}
    with open(pad, encoding="utf-8") as f:
        lading = json.load(f)
    zeker, mogelijk = defaultdict(list), defaultdict(int)
    for r in lees_als_bestaat(os.path.join(HIER, "model", "reizen_bgb.csv"), delimiter=";"):
        if not telt_mee(r):
            if r["zekerheid"] == "middel" and (r.get("beoordeling") or "").strip().lower() != "nee":
                mogelijk[r["das_schip"]] += 1
            continue
        nr = r["bgb_reis"].rsplit("/", 1)[1]
        l = lading.get(nr)
        if not l:
            continue
        wd = lambda g: gulden(g["waarde"]) or gulden(g.get("waarde_indisch"))
        goederen = sorted(l["goederen"], key=lambda g: -wd(g))
        zeker[r["das_schip"]].append({
            "nr": nr, "boekjaar": r["boekjaar"], "van": r["van"], "naar": r["naar"], "aankomst": l["aankomst"],
            "das": r["das_reis_volgens_bgb"], "waarde": gulden(l["waarde"]) or gulden(l["waarde_indisch"]), "regels": len(goederen),
            "goederen": [{"aantal": g["aantal"], "eenheid": g["eenheid"], "product": g["product"],
                          "soort": g["soort"], "waarde": wd(g)} for g in goederen[:6]]})
    for lijst in zeker.values():
        lijst.sort(key=lambda x: (x["boekjaar"], int(x["nr"])))
    return zeker, mogelijk


NAMEN = {}  # reisnummer -> opvarenden met naam, voor site/opvarenden.js


def opvarenden(reizen, zinkjaar):
    """Wie er op de laatste uitreis aan boord ging (fetch_opvarenden.py), samengevat.

    Alleen als het schip binnen drie jaar na die uitreis verging: daarna is de bemanning gewisseld.
    """
    heen = [r for r in reizen if r["heen"] and (r.get("vertrek") or "0")[:4] >= "1699"]
    if not heen or not zinkjaar or zinkjaar - int(heen[-1]["vertrek"][:4]) > 3:
        return None
    pad = os.path.join(HIER, "data", "opvarenden", heen[-1]["nr"] + ".json")
    if not os.path.exists(pad):
        return None
    with open(pad, encoding="utf-8") as f:
        mensen = json.load(f)
    if not mensen:
        return None
    top = lambda veld, n: [[k, v] for k, v in Counter(m[veld] for m in mensen if m[veld]).most_common(n)]
    schipper = next((m for m in mensen if m["rang"] == "Schipper"), None)
    nr = lambda m: int(m["uri"].rsplit("-", 1)[-1])
    NAMEN[heen[-1]["nr"]] = [[nr(m), m["naam"], m["rang"], m["herkomst"], m["einde"], m["einde_plaats"], m["einde_datum"][:4]]
                             for m in sorted(mensen, key=nr)]
    return {"reis": heen[-1]["nr"], "vertrek": heen[-1].get("vertrek") or "", "n": len(mensen),
            "schipper": {"naam": schipper["naam"], "herkomst": schipper["herkomst"], "einde": schipper["einde"]} if schipper else None,
            "rangen": top("rang", 5), "herkomst": top("herkomst", 5), "einde": top("einde", 5),
            "vergaan": sum(1 for m in mensen if m["einde"] == "Schip vergaan")}


def nagasaki():
    """Begravenen in Nagasaki per MaSS-wrak (koppel_nagasaki.py). Alleen zeker of goedgekeurd."""
    uit = defaultdict(list)
    for r in lees_als_bestaat(os.path.join(HIER, "model", "nagasaki_begravenen.csv"), delimiter=";"):
        if not telt_mee(r):
            continue
        naam = r["naam"] if r["naam"].strip().lower() not in ("onbekend", "geen naam") else ""
        uit[r["mass_uri"].rsplit("/", 1)[1]].append(
            {"naam": naam, "functie": r["functie"], "herkomst": r["herkomst"], "oorzaak": r["overleden_aan"],
             "jaar": int(r["jaar"]), "maand": int(r["maand"]) if r["maand"].isdigit() else 0,
             "op_zee": r["tabblad"] == "Begraven op zee", "bron": r["bron"],
             "dss": int(r["dss_opvarende"].rsplit("-", 1)[-1]) if r["dss_opvarende"] else 0, "dss_naam": r["dss_naam"]})
    return dict(uit)


def laad_koloniaal():
    pad = os.path.join(HIER, "data", "koloniaal.json")
    if not os.path.exists(pad):
        return {}
    with open(pad, encoding="utf-8") as f:
        return json.load(f)


def streken_bij(punten, koloniaal):
    """Streken met koloniale objecten waar een van de punten (lat, lon) in valt."""
    uit = []
    for naam, k in koloniaal.items():
        z, w, n, o = k["kader"]
        if k["objecten"] and any(z <= lat <= n and w <= lon <= o for lat, lon in punten):
            uit.append(naam)
    return uit


# Links uit de bronnen die niet meer bestaan (gevonden met controleer.py).
DODE_LINKS = {"https://glavimans.files.wordpress.com/2014/07/glavimans6.pdf"}


def onderzoek_en_cho():
    """Per MaSS-id: onderzoek aan dierlijke en plantaardige resten, en de registratie in de CHO-data."""
    docs = {}
    for naam in ("boneinfo", "radar"):
        pad = os.path.join(HIER, "data", "onderzoek", naam + ".json")
        if os.path.exists(pad):
            with open(pad, encoding="utf-8") as f:
                for d in json.load(f):
                    docs[d["uri"]] = d
    eerste = lambda d, k: (d.get(k) or [""])[0]
    onderzoek, cho = defaultdict(list), defaultdict(list)
    for r in lees_als_bestaat(os.path.join(HIER, "model", "wrakken_onderzoek.csv"), delimiter=";"):
        d = docs.get(r["uri"])
        if not d or not r["mass_uri"] or not telt_mee(r):
            continue
        soorten = sorted(set(d.get("diersoort") or d.get("plantnaam") or []))
        onderzoek[r["mass_uri"].rsplit("/", 1)[1]].append({
            "bron": r["bron"], "uri": r["uri"], "titel": eerste(d, "titel"), "auteur": "; ".join(d.get("auteur") or []),
            "jaar": eerste(d, "publicatiejaar"), "tekst": tekst_uit_html(eerste(d, "omschrijving"), 300),
            "soorten": soorten[:14], "aantal": len(soorten),
            "gebruik": sorted(x.replace("_", " en ") for x in d.get("gebruiksplantCategorie") or []),
            "rapport": "" if eerste(d, "rapportUrl") in DODE_LINKS else eerste(d, "rapportUrl")})
    for r in lees_als_bestaat(os.path.join(HIER, "model", "wrakken_cho.csv"), delimiter=";"):
        if not telt_mee(r):
            continue
        cho[r["mass_uri"].rsplit("/", 1)[1]].append({
            "uri": r["cho_uri"], "klasse": r["klasse"], "type": r["type"], "jaren": r["jaren"].strip("-"),
            "archis": r["archis"], "plaats": r["plaats"]})
    return onderzoek, cho


def wrakmonumenten():
    """Per MaSS-id: het rijksmonument dat dit wrak beschermt (koppel_wrakmonumenten.py)."""
    uit = {}
    for r in lees_als_bestaat(os.path.join(HIER, "model", "wrakken_rijksmonument.csv"), delimiter=";"):
        if not r["mass_uri"] or not telt_mee(r):
            continue
        uit[r["mass_uri"].rsplit("/", 1)[1]] = {"nr": r["rijksmonumentnummer"], "naam": r["naam"], "tekst": r["omschrijving"],
                                                "terrein": r["soort"] != "wrak"}
    return uit


def batavialand():
    """Per MaSS-id: foto's en tekeningen van Museum Batavialand (koppeltabel van mass-linked-data)."""
    basis = os.path.dirname(os.path.dirname(os.path.dirname(MASS_MAP)))
    tabel = lees_als_bestaat(os.path.join(basis, "model", "batavia_wrakken.csv"), delimiter=";")
    bij = {r["aanduiding"]: r["mass_uri"].rsplit("/", 1)[1] for r in tabel if r["mass_uri"] and telt_mee(r)}
    uit = defaultdict(lambda: {"fotos": [], "tekeningen": 0, "aanduiding": ""})
    for soort in ("fotos", "tekeningen"):
        pad = os.path.join(basis, "data", "batavia", soort + ".jsonl")
        if not os.path.exists(pad):
            continue
        with open(pad, encoding="utf-8") as f:
            for regel in f:
                d = json.loads(regel)
                mid = bij.get((d.get("wrak") or [""])[0])
                if not mid:
                    continue
                uit[mid]["aanduiding"] = uit[mid]["aanduiding"] or d["wrak"][0]
                if soort == "tekeningen":
                    uit[mid]["tekeningen"] += 1          # rechten voorbehouden: alleen tellen
                elif d.get("beeld") and "creativecommons" in (d.get("rechten") or ""):
                    uit[mid]["fotos"].append({"beeld": d["beeld"].replace("width=1000&height=1000", "width=480&height=480"),
                                              "tekst": "; ".join(d.get("beschrijving") or [])[:140],
                                              "datum": (d.get("datering") or [""])[0],
                                              # het adres uit de bron (resource/document/...) geeft een 404
                                              "uri": "https://data.collectienederland.nl/detail/foldout/void_edmrecord/" + d["id"]})
    return uit


def jaar(w):
    m = re.match(r"\s*(\d{4})", str(w or ""))
    return int(m.group(1)) if m else None


def lees(pad, **kw):
    with open(pad, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, **kw))


def regio(lat, lon):
    if lat > 35 and -15 < lon < 30:
        return "eur"
    if lat < -25 and 10 < lon < 32:
        return "kaap"
    if lon >= 95:
        return "oost"
    if 60 <= lon < 95 and lat > -15:
        return "zuidazie"
    return "zee"


def afstand(a, b):
    return math.hypot(a[0] - b[0], (a[1] - b[1]) * math.cos(math.radians((a[0] + b[0]) / 2)))


def zeeweg(van, naar):
    """Tussenpunten tussen twee plaatsen met een bekende regio."""
    rv, rn = regio(*van), regio(*naar)
    paar = (rv, rn)
    tabel = {
        ("eur", "kaap"): EUR_KAAP[:-1], ("kaap", "eur"): EUR_KAAP[-2::-1],
        ("kaap", "oost"): KAAP_OOST[:-1], ("oost", "kaap"): KAAP_OOST[-2::-1],
        ("kaap", "zuidazie"): KAAP_ZUIDAZIE, ("zuidazie", "kaap"): KAAP_ZUIDAZIE[::-1],
        ("eur", "oost"): EUR_KAAP + KAAP_OOST[:-1], ("oost", "eur"): (EUR_KAAP + KAAP_OOST[:-1])[::-1],
        ("eur", "zuidazie"): EUR_KAAP + KAAP_ZUIDAZIE, ("zuidazie", "eur"): (EUR_KAAP + KAAP_ZUIDAZIE)[::-1],
    }
    return list(tabel.get(paar, []))


def weg_naar_wrak(van, wrak):
    """Laatste traject: de gebruikelijke zeeweg volgen tot het punt het dichtst bij het wrak."""
    rv = regio(*van)
    if rv == "eur":
        banen = [EUR_KAAP + KAAP_OOST, EUR_KAAP + KAAP_ZUIDAZIE]
    elif rv == "kaap":
        banen = [KAAP_OOST, KAAP_ZUIDAZIE, EUR_KAAP[::-1]]
    elif rv == "oost":
        banen = [(EUR_KAAP + KAAP_OOST)[::-1]]
    elif rv == "zuidazie":
        banen = [(EUR_KAAP + KAAP_ZUIDAZIE)[::-1]]
    else:
        return []
    beste = None
    for baan in banen:
        i = min(range(len(baan)), key=lambda k: afstand(baan[k], wrak))
        d = afstand(baan[i], wrak)
        if beste is None or d < beste[0]:
            beste = (d, baan[:i + 1])
    # Ligt het wrak dichter bij het vertrekpunt dan bij de baan, dan rechtstreeks.
    if afstand(van, wrak) < beste[0] or (len(beste[1]) == 1 and afstand(van, wrak) < afstand(van, beste[1][0])):
        return []
    baan = list(beste[1])
    # Een laatste tussenpunt dat een omweg naar het wrak maakt, laten vallen.
    while baan:
        voor = baan[-2] if len(baan) > 1 else van
        if afstand(voor, baan[-1]) + afstand(baan[-1], wrak) > 1.25 * afstand(voor, wrak):
            baan.pop()
        else:
            break
    return baan


def tekst_uit_html(h, lengte=420):
    h = re.sub(r"<figure.*?</figure>|<p class=\"figcaption\">.*?</p>|<h\d.*?</h\d>", " ", h or "", flags=re.S)
    t = html.unescape(re.sub(r"<[^>]+>", " ", h))
    t = re.sub(r"\s+", " ", t).strip()
    t = re.sub(r"(^|\s)'\s+", r"\1'", t)          # "' Batavia'" in de bron
    if len(t) <= lengte:
        return t
    kort = t[:lengte]
    return kort[:kort.rfind(" ")] + " …"


def glob_json(soort, ident):
    p = os.path.join(GLOB, soort, ident.replace(":", "_") + ".json")
    if not os.path.exists(p):
        return None
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def label(o):
    l = (o or {}).get("_label")
    if isinstance(l, list):
        l = l[-1] if l else None
    return l


_plaats = {}


def plaats(ref):
    """Naam en coordinaten van een plaatsverwijzing; lat/lon zijn None als ze ontbreken."""
    if not ref or not ref.get("id"):
        return None
    pid = ref["id"].rsplit("place:", 1)[-1]
    if pid not in _plaats:
        d = glob_json("place", pid)
        m = re.search(r"POINT ?\((-?[\d.]+) (-?[\d.]+)\)", json.dumps(d)) if d else None
        _plaats[pid] = (round(float(m.group(2)), 3), round(float(m.group(1)), 3)) if m else None
    c = _plaats[pid]
    return {"naam": label(ref), "lat": c[0] if c else None, "lon": c[1] if c else None}


def main():
    kop = [r for r in lees(os.path.join(HIER, "koppeling_mass_das.csv"), delimiter=";")
           if r["zekerheid"] == "hoog" and r["beoordeling"].lower() != "nee"]
    das = os.path.join(HIER, "data", "das")
    schip = {r["shipID"]: r for r in lees(os.path.join(das, "das_ship.csv"))}
    typen = {r[next(iter(r))]: r for r in lees(os.path.join(das, "das_shipType.csv"))}
    kamers = {r["chamID"]: r["chamber"] for r in lees(os.path.join(das, "das_chamber.csv"))}
    dplaats = {r["placeID"]: re.sub(r" [A-Z]{2}$", "", r["toponym_standardized"])
               for r in lees(os.path.join(das, "das_place.csv"))}
    dreizen = defaultdict(list)
    for r in lees(os.path.join(das, "das_voyage.csv")):
        dreizen[r["shipID"]].append(r)

    koloniaal = laad_koloniaal()
    lit = literatuur()
    museum = verrijking("rijksmuseum.json")
    kaarten = verrijking("leupe.json")
    onderzoek, cho = onderzoek_en_cho()
    begraven = nagasaki()
    lading, lading_mogelijk = lading_bgb()
    schepen, met_route = [], 0
    for k in kop:
        mid = k["mass_uri"].rsplit("/", 1)[1]
        with open(os.path.join(MASS_MAP, mid + ".json"), encoding="utf-8") as f:
            m = json.load(f)
        try:
            wrak = (float(m["lat"]), float(m["lon"]))
        except (TypeError, ValueError):
            wrak = None
        if wrak == (0.0, 0.0):
            wrak = None
        sid = k["das_schip"].rsplit(":", 1)[1]
        s = schip[sid]
        rz = sorted(dreizen[sid], key=lambda r: r["voyDepartureEDTF"] or "9999")
        kamer = next((kamers[r["voyChamberID"]] for r in rz if r["voyChamberID"] in kamers), "")
        t = typen.get(s.get("voyTypeOfShipID") or "", {})
        scheepstype = next((v for kk, v in t.items() if "ype" in kk and "ID" not in kk and v), "")
        beeld = re.search(r'<img[^>]+src="(/photos/[^"]+)"', (m.get("body") or "") + (m.get("stories") or ""))

        # Trajecten uit GLOBALISE (alleen als ze zijn opgehaald).
        trajecten = []
        g = glob_json("ship", sid)
        ondergang = None
        if g:
            for tr in g.get("transformed_by") or []:
                opm = next((x.get("content") for x in tr.get("referred_to_by") or [] if isinstance(x.get("content"), str)), "")
                ondergang = {"soort": label((tr.get("classified_as") or [{}])[0]) or "",
                             "datum": ((tr.get("timespan") or {}).get("begin_of_the_begin") or "")[:10],
                             "tekst": opm,
                             "plaats": label((tr.get("took_place_at") or [{}])[0]) or ""}
            for v in g.get("moved_by") or []:
                d = glob_json("voyage", v["id"].rsplit("voyage:", 1)[1])
                if not d or d.get("part"):          # hele reizen overslaan, de trajecten tonen
                    continue
                ts = d.get("timespan") or {}
                trajecten.append({"van": plaats(d.get("moved_from")), "naar": plaats(d.get("moved_to")),
                                  "vertrek": (ts.get("begin_of_the_begin") or "")[:10],
                                  "aankomst": (ts.get("end_of_the_end") or "")[:10] if d.get("moved_to") else ""})
            trajecten.sort(key=lambda x: x["vertrek"] or "9999")
        lijnen = []
        for i, tr in enumerate(trajecten):
            tr["slot"] = i == len(trajecten) - 1 and not tr["naar"]
            if not tr["van"] or tr["van"]["lat"] is None:
                continue
            a = (tr["van"]["lat"], tr["van"]["lon"])
            laatste = i == len(trajecten) - 1
            if tr["naar"] and tr["naar"]["lat"] is not None:
                b = (tr["naar"]["lat"], tr["naar"]["lon"])
                lijnen.append({"p": [a] + zeeweg(a, b) + [b], "slot": False})
            elif laatste and not tr["naar"] and wrak:
                lijnen.append({"p": [a] + weg_naar_wrak(a, wrak) + [wrak], "slot": True})
        if lijnen:
            met_route += 1

        schepen.append({
            "id": mid, "naam": re.sub(r"\s*\(\+?\d{4}\)\s*$", "", m.get("name") or ""),
            "jaar": jaar(m.get("lastyear")), "datum": m.get("lastdate") or "",
            "locatie": (m.get("location") or "").strip(" ,"),
            "lat": wrak[0] if wrak else None, "lon": wrak[1] if wrak else None,
            "tekst": tekst_uit_html(m.get("body")), "auteur": m.get("author") or "",
            "beeld": "https://mass.cultureelerfgoed.nl" + beeld.group(1) if beeld else "",
            "das": sid, "bouwjaar": jaar(s.get("voyBuiltY")), "last": s.get("voyTonnageMin") or "",
            "type": scheepstype, "kamer": kamer, "methode": k["toelichting"],
            "verlies": k["das_verlieszin"] or (ondergang or {}).get("tekst", ""),
            "ondergang": ondergang,
            "reizen": [{"nr": r["voyNumberDAS"], "heen": r["heenreis"] == "1",
                        "vertrek": r["voyDepartureEDTF"], "van": dplaats.get(r["voyDeparturePlaceID"], ""),
                        "aankomst": r["voyArrivalDateEDTF"], "naar": dplaats.get(r["voyArrivalPlaceID"], ""),
                        "thuis": r["heenreis"] == "1" and any(t in dplaats.get(r["voyDeparturePlaceID"], "") for t in THUIS),
                        "duur": dagen(r["voyDepartureEDTF"], r["voyArrivalDateEDTF"]),
                        "tot_kaap": dagen(r["voyDepartureEDTF"], r["voyCapeArrivalEDTF"]),
                        "aan_kaap": dagen(r["voyCapeArrivalEDTF"], r["voyCapeDepartureEDTF"]),
                        "url": r["url"]} for r in rz],
            "trajecten": trajecten, "lijnen": lijnen,
            "brieven": brieven(sid), "opvarenden": opvarenden([{"nr": r["voyNumberDAS"], "heen": r["heenreis"] == "1",
                                                              "vertrek": r["voyDepartureEDTF"]} for r in rz], jaar(m.get("lastyear"))),
            "nagasaki": begraven.get(mid, []),
            "lading": lading.get(sid, []), "lading_mogelijk": lading_mogelijk.get(sid, 0),
            "streken": streken_bij([(t["naar"]["lat"], t["naar"]["lon"]) for t in trajecten
                                    if t["naar"] and t["naar"]["lat"] is not None] + ([wrak] if wrak else []), koloniaal),
            "onderzoek": onderzoek.get(mid, []), "cho": cho.get(mid, []),
            "museum": museum.get(mid), "kaarten": kaarten.get(mid, []), "literatuur": lit.get(("schip", mid), []),
        })

    oorzaken(schepen)
    samen_vergaan(schepen)

    # Overige MaSS-wrakken uit dezelfde tijd, als achtergrond op de kaart.
    gekoppeld = {s["id"] for s in schepen}
    # Twijfelgevallen: er past een VOC-schip op naam en jaar, maar niet zeker genoeg voor een reis.
    mogelijk = {}
    for r in lees(os.path.join(HIER, "koppeling_mass_das.csv"), delimiter=";"):
        if r["zekerheid"] == "middel" and r["beoordeling"].lower() != "nee":
            mogelijk.setdefault(r["mass_uri"].rsplit("/", 1)[1], []).append(
                {"naam": r["das_namen"].split("|")[0].strip(), "bouwjaar": r["das_bouwjaar"], "reden": r["toelichting"],
                 "das": r["das_schip"].rsplit(":", 1)[1]})
    with open(os.path.join(os.path.dirname(os.path.dirname(MASS_MAP)), "list_nl.json"), encoding="utf-8") as f:
        soorten = {x["id"]: x.get("subtype") or "" for x in json.load(f)}
    overig = []
    for p in glob.glob(os.path.join(MASS_MAP, "*.json")):
        with open(p, encoding="utf-8") as f:
            m = json.load(f)
        j = jaar(m.get("lastyear"))
        if m["id"] in gekoppeld or not j or not 1595 <= j <= 1800:
            continue
        try:
            lat, lon = float(m["lat"]), float(m["lon"])
        except (TypeError, ValueError):
            continue
        if (lat, lon) != (0.0, 0.0):
            plaatje = re.search(r'<img[^>]+src="(/photos/[^"]+)"', (m.get("body") or "") + (m.get("stories") or ""))
            # [id, naam, jaar, lat, lon, plaats, verhaal, beeld, type, mogelijke VOC-schepen]
            overig.append([m["id"], re.sub(r"\s*\(\+?\d{4}\)\s*$", "", m.get("name") or ""), j, round(lat, 3), round(lon, 3),
                           (m.get("location") or "").strip(" ,"), tekst_uit_html(m.get("body"), 300),
                           "https://mass.cultureelerfgoed.nl" + plaatje.group(1) if plaatje else "",
                           soorten.get(m["id"], ""), mogelijk.get(m["id"], [])])

    schepen.sort(key=lambda s: (s["jaar"] or 0, s["naam"]))

    # Tweede ingang: wrakken in Nederland met opgravingsbeeld, onderzoek of registratie.
    beeld = batavialand()
    with open(os.path.join(os.path.dirname(os.path.dirname(MASS_MAP)), "list_nl.json"), encoding="utf-8") as f:
        lijst = {x["id"]: x for x in json.load(f)}
    wrakken = []
    monument = wrakmonumenten()
    for mid in sorted(set(beeld) | set(onderzoek) | set(cho) | set(monument), key=int):
        pad = os.path.join(MASS_MAP, mid + ".json")
        if not os.path.exists(pad):
            continue
        with open(pad, encoding="utf-8") as f:
            m = json.load(f)
        try:
            lat, lon = float(m["lat"]), float(m["lon"])
        except (TypeError, ValueError):
            continue
        if (lat, lon) == (0.0, 0.0):
            continue
        b = beeld.get(mid, {"fotos": [], "tekeningen": 0, "aanduiding": ""})
        fotos = b["fotos"]
        stap = max(1, len(fotos) // 8)
        eigen = re.search(r'<img[^>]+src="(/photos/[^"]+)"', (m.get("body") or "") + (m.get("stories") or ""))
        l = lijst.get(mid, {})
        wrakken.append({
            "id": mid, "naam": re.sub(r"\s*\(\+?\d{4}\)\s*$", "", m.get("name") or ""),
            "jaar": jaar(m.get("lastyear")) or jaar(m.get("firstyear")),
            "van": jaar(m.get("firstyear")), "tot": jaar(m.get("lastyearend")) or jaar(m.get("lastyear")),
            "type": l.get("subtype") or "", "ontdekt": l.get("discovery") or "",
            "locatie": (m.get("location") or "").strip(" ,"), "lat": round(lat, 4), "lon": round(lon, 4),
            "tekst": tekst_uit_html(m.get("body")), "auteur": m.get("author") or "",
            "beeld": "https://mass.cultureelerfgoed.nl" + eigen.group(1) if eigen else "",
            "aanduiding": b["aanduiding"], "fotos": fotos[::stap][:8], "aantal_fotos": len(fotos),
            "tekeningen": b["tekeningen"], "onderzoek": onderzoek.get(mid, []), "cho": cho.get(mid, []),
            "rijksmonument": monument.get(mid), "literatuur": lit.get(("wrak", mid), []),
            "voc": mid in {s["id"] for s in schepen},
        })
    wrakken.sort(key=lambda w: (w["jaar"] or 0, w["naam"]))

    uit = {"schepen": schepen, "overig": overig, "wrakken": wrakken, "rijksmonumenten": rijksmonumenten(lit),
           "verdwenen": verrijking("beeldbank.json").get("verdwenen", {}),
           "oorlogen": [{"naam": r["naam"], "van": int(r["van"]), "tot": int(r["tot"]), "tegen": r["tegen"]}
                        for r in lees_als_bestaat(os.path.join(HIER, "model", "oorlogen.csv"), delimiter=";")
                        if (r.get("beoordeling") or "").strip().lower() != "nee"],
           "reisduur": reisduren([r for l in dreizen.values() for r in l]),
           "route": {"uit": [(52.9, 4.2)] + EUR_KAAP + KAAP_OOST},
           "vloten": [{"naam": r["naam"], "maanden": [int(m) for m in r["maanden"].split(",")],
                       "bron": r["bron_naam"], "url": r["bron_url"]}
                      for r in lees_als_bestaat(os.path.join(HIER, "model", "uitvaartvloten.csv"), delimiter=";")
                      if (r.get("beoordeling") or "").strip().lower() != "nee"],
           "kamers": kamers_toelichting(),
           "koloniaal": {k: {"aantal": len(v["objecten"]),
                             "objecten": list({o["beeld"] or o["uri"]: o for o in sorted(v["objecten"], key=lambda o: not o["beeld"])}.values())[:4]}
                         for k, v in koloniaal.items()},
           "stand": {"gekoppeld": len(schepen), "met_route": met_route, "overig": len(overig),
                     "wrakken": len(wrakken), "met_brieven": sum(1 for s in schepen if s["brieven"] and s["brieven"]["n"]),
                     "brieven_opgehaald": sum(1 for s in schepen if s["brieven"]),
                     "met_lading": sum(1 for s in schepen if s["lading"]),
                     "met_opvarenden": sum(1 for s in schepen if s["opvarenden"]),
                     "opvarenden": sum(len(v) for v in NAMEN.values()),
                     "met_nagasaki": sum(1 for s in schepen if s["nagasaki"]),
                     "nagasaki": sum(len(s["nagasaki"]) for s in schepen)}}
    os.makedirs(os.path.join(HIER, "site"), exist_ok=True)
    with open(os.path.join(HIER, "site", "data.js"), "w", encoding="utf-8") as f:
        f.write("window.DATA = " + json.dumps(uit, ensure_ascii=False, separators=(",", ":")) + ";\n")
    # De pagina 'Over deze site' heeft alleen de aantallen nodig, niet het hele bestand.
    with open(os.path.join(HIER, "site", "opvarenden.js"), "w", encoding="utf-8") as f:
        f.write("window.OPVARENDEN = " + json.dumps(NAMEN, ensure_ascii=False, separators=(",", ":")) + ";\n")
    with open(os.path.join(HIER, "site", "stand.js"), "w", encoding="utf-8") as f:
        f.write("window.STAND = " + json.dumps(uit["stand"], separators=(",", ":")) + ";\n")
    print(uit["stand"])
    print("wrakken met foto's:", sum(1 for w in wrakken if w["fotos"]), "met onderzoek:", sum(1 for w in wrakken if w["onderzoek"]),
          "met CHO:", sum(1 for w in wrakken if w["cho"]), "| schepen met streek:", sum(1 for s in schepen if s["streken"]),
          "| kamers met rijksmonument:", sorted(uit["rijksmonumenten"]))


if __name__ == "__main__":
    main()
