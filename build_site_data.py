#!/usr/bin/env python3
"""Voegt de bronnen samen tot site/data.js voor het ontwerp van de site.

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
from collections import defaultdict

HIER = os.path.dirname(os.path.abspath(__file__))
MASS_MAP = r"C:\AI\projects\mass-linked-data\data\records\nl"
GLOB = os.path.join(HIER, "data", "globalise")
BASIS = "https://id.globalise.nl/hdl:20.500.14722/"

# Rijksmonumenten waarvan de formele omschrijving de VOC noemt (CHO-endpoint, 12-12-2026).
# De toewijzing aan een kamer is met de hand gedaan en moet worden nagekeken.
RIJKSMONUMENTEN = {
    "Enkhuizen": [{"nr": "15235", "naam": "Peperhuis, pakhuizen van de Oost-Indische Compagnie",
                   "adres": "Wierdijk 12, Enkhuizen", "lon": 5.29715, "lat": 52.70359}],
    "Delft": [{"nr": "32873", "naam": "Voormalig depot van de Verenigde Oost-Indische Compagnie",
               "adres": "Achterhaven 146, Rotterdam (Delfshaven)", "lon": 4.45042, "lat": 51.90606}],
    "Zeeland": [{"nr": "29283", "naam": "Woning van de opper-equipagemeester (Commerciehuis)",
                 "adres": "Maisbaai 8, Middelburg", "lon": 3.62342, "lat": 51.49992}],
}

# Schematische zeewegen (lat, lon); geen gevaren koersen.
EUR_KAAP = [(49.5, -5.5), (43, -11), (33, -16), (16, -24), (4, -24), (-15, -30), (-30, -20), (-35, 5), (-34.4, 18.2)]
KAAP_OOST = [(-36.5, 22), (-40, 45), (-40, 75), (-36, 95), (-20, 104), (-7.5, 104.5), (-6.0, 106.6)]
KAAP_ZUIDAZIE = [(-36, 25), (-32, 45), (-20, 58), (-5, 65), (5, 77)]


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
                        "url": r["url"]} for r in rz],
            "trajecten": trajecten, "lijnen": lijnen,
        })

    # Overige MaSS-wrakken uit dezelfde tijd, als achtergrond op de kaart.
    gekoppeld = {s["id"] for s in schepen}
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
            overig.append([m["id"], re.sub(r"\s*\(\+?\d{4}\)\s*$", "", m.get("name") or ""), j, round(lat, 3), round(lon, 3)])

    schepen.sort(key=lambda s: (s["jaar"] or 0, s["naam"]))
    uit = {"schepen": schepen, "overig": overig, "rijksmonumenten": RIJKSMONUMENTEN,
           "stand": {"gekoppeld": len(schepen), "met_route": met_route, "overig": len(overig)}}
    os.makedirs(os.path.join(HIER, "site"), exist_ok=True)
    with open(os.path.join(HIER, "site", "data.js"), "w", encoding="utf-8") as f:
        f.write("window.DATA = " + json.dumps(uit, ensure_ascii=False, separators=(",", ":")) + ";\n")
    print(uit["stand"], "kamers:", sorted({s["kamer"] for s in schepen}))


if __name__ == "__main__":
    main()
