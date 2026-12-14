#!/usr/bin/env python3
"""Haalt vier verrijkingen op, elk alleen waar de koppeling zeker is.

  beeldbank    foto's van de rijksmonumenten van de kamers en van verdwenen Oost-Indische Huizen (RCE Beeldbank)
  rijksmuseum  vondsten uit wrakken, volgens de vaste lijst model/rijksmuseum_wrakken.csv
  literatuur   boeken en artikelen uit de RCE-bibliotheek -> model/literatuur.csv (met zekerheid en beoordeling)
  leupe        kaarten uit de verzameling Leupe (Nationaal Archief) die een schip uit de lijst bij naam noemen

Gebruik: python fetch_verrijking.py [beeldbank] [rijksmuseum] [literatuur] [leupe]   (zonder argument: alles)
De antwoorden worden bewaard in data/verrijking/, zodat een tweede keer draaien niets opnieuw ophaalt.
"""
import csv
import hashlib
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

from koppel_mass_das import norm

HIER = os.path.dirname(os.path.abspath(__file__))
MAP = os.path.join(HIER, "data", "verrijking")
AGENT = {"User-Agent": "erfgoed-koppeltest/0.1"}
RCE = "https://api.linkeddata.cultureelerfgoed.nl/datasets/rce/{}/sparql"
G_FOTO = "https://linkeddata.cultureelerfgoed.nl/rce/afbeeldingen/graphs/photos"
G_BIB = "https://linkeddata.cultureelerfgoed.nl/rce/bibliotheek/graphs/"


def haal(url, data=None, accept="application/json", pauze=0.5):
    """GET of POST met bewaring op schijf."""
    os.makedirs(MAP, exist_ok=True)
    sleutel = hashlib.sha1((url + "|" + (data or "")).encode()).hexdigest()[:20]
    pad = os.path.join(MAP, sleutel + ".txt")
    if os.path.exists(pad):
        with open(pad, encoding="utf-8") as f:
            return f.read()
    req = urllib.request.Request(url, data=data.encode() if data else None, headers={**AGENT, "Accept": accept})
    with urllib.request.urlopen(req, timeout=120) as r:
        tekst = r.read().decode("utf-8")
    with open(pad, "w", encoding="utf-8") as f:
        f.write(tekst)
    time.sleep(pauze)
    return tekst


def sparql(dataset, query):
    tekst = haal(RCE.format(dataset), "query=" + urllib.parse.quote(query), "application/sparql-results+json")
    return [{k: v["value"] for k, v in rij.items()} for rij in json.loads(tekst)["results"]["bindings"]]


def lees(pad):
    with open(pad, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=";"))


def bewaar(naam, inhoud):
    with open(os.path.join(MAP, naam), "w", encoding="utf-8") as f:
        json.dump(inhoud, f, ensure_ascii=False, indent=1)
    print("geschreven:", naam)


def data_js():
    with open(os.path.join(HIER, "site", "data.js"), encoding="utf-8") as f:
        return json.loads(f.read().strip()[len("window.DATA = "):-1])


# ---------------------------------------------------------------- Beeldbank

FOTO_VELDEN = """?foto sdo:image ?img . ?img sdo:thumbnailUrl ?thumb . ?foto sdo:license ?licentie ; sdo:url ?pagina .
  OPTIONAL { ?foto sdo:name ?titel } OPTIONAL { ?foto sdo:dateCreated ?datum } OPTIONAL { ?foto sdo:creator/sdo:name ?maker }"""
# Oost-Indische Huizen die er niet meer staan: alleen foto's waarvan de titel het huis noemt en de plaats klopt.
VERDWENEN = {"Rotterdam": ("Rotterdam", r"oost-?indisch(e)? huis.*boompjes"),
             "Zeeland": ("Middelburg", r"oost-?indisch(e)? huis")}


def foto(r):
    return {"thumb": r["thumb"], "pagina": r["pagina"], "titel": r.get("titel", ""), "datum": r.get("datum", ""),
            "maker": r.get("maker", ""), "licentie": "CC BY-SA 4.0" if "/4.0" in r["licentie"] else "CC BY-SA 3.0"}


def beeldbank():
    nrs = [r["rijksmonumentnummer"] for r in lees(os.path.join(HIER, "model", "rijksmonumenten_voc.csv"))]
    rijen = sparql("afbeeldingen", f"""PREFIX sdo: <https://schema.org/>
SELECT ?rm ?foto ?thumb ?pagina ?licentie ?titel ?datum ?maker WHERE {{ GRAPH <{G_FOTO}> {{
  VALUES ?rm {{ {" ".join(f'"{n}"' for n in nrs)} }}
  ?id sdo:propertyID "rijksmonumentnummer" ; sdo:value ?rm . ?m sdo:identifier ?id . ?foto a sdo:Photograph ; sdo:about ?m .
  {FOTO_VELDEN} }} }} LIMIT 2000""")
    per = {}
    for r in sorted(rijen, key=lambda r: (r.get("datum") or "9999", r["foto"])):
        lijst = per.setdefault(r["rm"], {"aantal": 0, "fotos": [], "gezien": set()})
        if r["foto"] in lijst["gezien"]:
            continue
        lijst["gezien"].add(r["foto"])
        lijst["aantal"] += 1
        lijst["fotos"].append(foto(r))
    # Zes per monument, gespreid van oud naar nieuw.
    monumenten = {}
    for nr, l in per.items():
        f = l["fotos"]
        stap = max(1, len(f) // 6)
        monumenten[nr] = {"aantal": l["aantal"], "fotos": f[::stap][:6]}
    verdwenen = {}
    for kamer, (plaats, patroon) in VERDWENEN.items():
        rijen = sparql("afbeeldingen", f"""PREFIX sdo: <https://schema.org/>
SELECT ?foto ?thumb ?pagina ?licentie ?titel ?datum ?maker ?plaats WHERE {{ GRAPH <{G_FOTO}> {{
  ?foto a sdo:Photograph ; sdo:name ?titel . FILTER(REGEX(?titel, "{patroon}", "i"))
  ?foto sdo:contentLocation/sdo:name ?plaats . FILTER(CONTAINS(?plaats, "{plaats}"))
  {FOTO_VELDEN} }} }} LIMIT 200""")
        uniek = {}
        for r in sorted(rijen, key=lambda r: (r.get("datum") or "9999", r["foto"])):
            uniek.setdefault(r["thumb"], foto(r))
        verdwenen[kamer] = {"aantal": len(uniek), "fotos": list(uniek.values())[:6]}
    bewaar("beeldbank.json", {"monumenten": monumenten, "verdwenen": verdwenen})
    print({k: v["aantal"] for k, v in monumenten.items()}, {k: v["aantal"] for k, v in verdwenen.items()})


# ---------------------------------------------------------------- Rijksmuseum

def lopen(o):
    if isinstance(o, dict):
        yield o
        for v in o.values():
            yield from lopen(v)
    elif isinstance(o, list):
        for v in o:
            yield from lopen(v)


def rm_object(oid):
    r = json.loads(haal("https://id.rijksmuseum.nl/" + oid))
    d = {"id": oid, "titel": "", "nr": "", "beeld": "", "web": "", "vrij": False, "eind": None}
    for i in r.get("identified_by", []):
        if i["type"] == "Identifier" and not d["nr"]:
            d["nr"] = i.get("content", "")
        elif i["type"] == "Name" and not d["titel"]:
            d["titel"] = i.get("content", "")
    eind = ((r.get("produced_by") or {}).get("timespan") or {}).get("end_of_the_end", "")
    d["eind"] = int(eind[:4]) if re.match(r"\d{4}", eind) else None
    for s in r.get("subject_of", []):
        for dc in s.get("digitally_carried_by", []):
            for ap in dc.get("access_point", []):
                if "iiif" in ap["id"]:
                    d["beeld"] = ap["id"]
                elif "rijksmuseum.nl" in ap["id"]:
                    d["web"] = ap["id"]
    # Alleen overnemen als het record zelf zegt dat het beeld publiek domein is.
    d["vrij"] = any("publicdomain" in str(x.get("id", "")) for x in lopen(r.get("subject_of", [])))
    return d


def rijksmuseum():
    uit = {}
    for rij in lees(os.path.join(HIER, "model", "rijksmuseum_wrakken.csv")):
        zoek = "https://data.rijksmuseum.nl/search/collection?" + urllib.parse.urlencode({"title": rij["zoek_titel"]})
        alles = json.loads(haal(zoek))
        met = json.loads(haal(zoek + "&imageAvailable=true"))
        eis = re.compile(rij["eis_titel"], re.I)
        objecten, bekeken, afgewezen = [], 0, 0
        for item in met.get("orderedItems", [])[:40]:
            if len(objecten) >= 8:
                break
            o = rm_object(item["id"].rsplit("/", 1)[1])
            bekeken += 1
            goed = (eis.search(o["titel"]) and o["beeld"] and o["vrij"] and o["web"]
                    and (o["eind"] is None or o["eind"] <= int(rij["uiterste_jaar"])))
            if not goed:
                afgewezen += 1
                continue
            objecten.append({"titel": o["titel"], "nr": o["nr"], "web": o["web"],
                             "thumb": o["beeld"].replace("/full/max/", "/full/!300,300/")})
        if objecten:
            uit[rij["mass_id"]] = {"schip": rij["schip"], "aantal": alles["partOf"]["totalItems"],
                                   "met_beeld": met["partOf"]["totalItems"], "toelichting": rij["toelichting"],
                                   "zoek": rij["zoek_titel"], "objecten": objecten}
        print(rij["schip"], rij["jaar"], "| totaal", alles["partOf"]["totalItems"], "| bekeken", bekeken, "afgewezen", afgewezen,
              "| getoond", len(objecten))
    bewaar("rijksmuseum.json", uit)


# ---------------------------------------------------------------- Literatuur

SOORT = r"(?:VOC-?schip|retourschip|oost-?indi[eë]vaarder|east[- ]indiaman|scheepswrak|shipwreck|wrak|schip|ship|jacht|fluit|vessel|site)"
WOORD = r"(?:scheeps|wrak|schip|ship|kogge|vaartuig|opgraving|excavat|vondst|lading|cargo|artefact)"


def titels():
    """Alle titels uit de catalogus die over schepen, wrakken of de VOC kunnen gaan."""
    patroon = "wrak|schip|ship|scheeps|VOC|V\\\\.O\\\\.C|Oost-?Indi|Compagnie|vessel|kogge|BZN|Burgzand|Scheurrak|Molengat|vaartuig"
    uit = []
    for graaf, klasse, soort in (("books", "Book", "boek"), ("article", "Article", "artikel")):
        rijen = sparql("bibliotheek", f"""PREFIX sdo: <https://schema.org/>
SELECT ?werk ?titel ?jaar ?url (SAMPLE(?a) AS ?auteur) WHERE {{ GRAPH <{G_BIB}{graaf}> {{
  ?werk a sdo:{klasse} ; sdo:name ?titel . FILTER(REGEX(?titel, "{patroon}", "i"))
  OPTIONAL {{ ?werk sdo:datePublished ?jaar }} OPTIONAL {{ ?werk sdo:url ?url }} OPTIONAL {{ ?werk sdo:author/sdo:name ?a }} }} }}
GROUP BY ?werk ?titel ?jaar ?url LIMIT 10000""")
        for r in rijen:
            r["soort"] = soort
        uit += rijen
    return uit


def bij_monumenten(nrs):
    uit = []
    for graaf, soort in (("books", "boek"), ("article", "artikel")):
        rijen = sparql("bibliotheek", f"""PREFIX sdo: <https://schema.org/>
SELECT ?rm ?werk ?titel ?jaar ?url (SAMPLE(?a) AS ?auteur) WHERE {{ GRAPH <{G_BIB}{graaf}> {{
  VALUES ?rm {{ {" ".join(f'"{n}"' for n in nrs)} }}
  ?id sdo:propertyID "rijksmonumentnummer" ; sdo:value ?rm . ?m sdo:identifier ?id . ?werk sdo:about ?m ; sdo:name ?titel .
  OPTIONAL {{ ?werk sdo:datePublished ?jaar }} OPTIONAL {{ ?werk sdo:url ?url }} OPTIONAL {{ ?werk sdo:author/sdo:name ?a }} }} }}
GROUP BY ?rm ?werk ?titel ?jaar ?url LIMIT 2000""")
        for r in rijen:
            r["soort"] = soort
        uit += rijen
    return uit


def literatuur():
    d = data_js()
    rijen = []

    def rij(doel, doel_id, naam, w, methode, zekerheid, toelichting=""):
        rijen.append({"doel": doel, "doel_id": doel_id, "doel_naam": naam, "soort": w["soort"], "titel": w["titel"],
                      "auteur": w.get("auteur", ""), "jaar": w.get("jaar", ""), "url": w.get("url", ""),
                      "methode": methode, "zekerheid": zekerheid, "toelichting": toelichting, "beoordeling": ""})

    # 1. Rijksmonumenten: de catalogus legt zelf de verbinding met het monumentnummer.
    kamers = {r["rijksmonumentnummer"]: r["naam"] for r in lees(os.path.join(HIER, "model", "rijksmonumenten_voc.csv"))}
    wrakmon = {w["rijksmonument"]["nr"]: w for w in d["wrakken"] if w.get("rijksmonument")}
    for w in bij_monumenten(sorted(set(kamers) | set(wrakmon))):
        if w["rm"] in kamers:
            rij("monument", w["rm"], kamers[w["rm"]], w, "rijksmonumentnummer in de catalogus", "hoog")

    werken = titels()
    print("titels over schepen, wrakken of VOC:", len(werken))

    # 2. Wrakken zonder naam: de titel noemt de naam of de kavelcode van het wrak.
    for wr in d["wrakken"]:
        naam = wr["naam"]
        kort = re.sub(r"\s*\(.*?\)+", "", naam).strip()
        codes = set(re.findall(r"\b([A-Z]{1,3}) ?(\d{1,4})\b", naam))
        patronen = []
        if len(kort) >= 8 and " " in kort:
            patronen.append((re.escape(kort).replace(r"\ ", r"[ -]?"), "naam van het wrak in de titel"))
        for letters, cijfers in codes:
            if letters in ("BZN", "OVM"):
                patronen.append((rf"\b{letters}[ -]?0*{cijfers}\b(?!\d)", "code van het wrak in de titel"))
                if letters == "BZN":
                    patronen.append((rf"Burgzand[ -]?No(?:ord|rth)[ -]?0*{cijfers}\b", "naam van het wrak in de titel"))
            elif len(letters) == 2 and letters != "SO":
                patronen.append((rf"\b{letters}[ -]?0*{cijfers}\b(?![\d-])", "kavelcode in de titel"))
        for w in werken:
            for p, hoe in patronen:
                if re.search(p, w["titel"], re.I if "naam" in hoe else 0):
                    zeker = "hoog" if "naam" in hoe or "code van" in hoe or re.search(WOORD, w["titel"], re.I) else "middel"
                    rij("wrak", wr["id"], naam, w, hoe, zeker)
                    break

    # 3. Schepen met een reis: de titel noemt het schip als schip, en bij naamgenoten ook het jaar.
    alle = [(s["naam"], s["jaar"]) for s in d["schepen"]] + [(o[1], o[2]) for o in d["overig"]]
    for s in d["schepen"]:
        naam = re.escape(s["naam"]).replace(r"\ ", r"[ -]").replace("ij", "(?:ij|y)")
        if len(s["naam"]) < 5:
            continue
        als_schip = re.compile(rf"{SOORT}\W+(?:(?:de|het|'t|the|of the)\W+)?['\"‘“´`]*{naam}\b|\b{naam}['\"’”´`]*\W+{SOORT}\b|\b{naam}\W+\(?{s['jaar']}\b", re.I)
        genoten = sum(1 for n, j in alle if norm(n) == norm(s["naam"]))
        for w in werken:
            if not als_schip.search(w["titel"]):
                continue
            jaren = [int(j) for j in re.findall(r"\b(1[5-8]\d\d)\b", w["titel"])]
            if any(abs(j - s["jaar"]) <= 1 for j in jaren):
                rij("schip", s["id"], f"{s['naam']} ({s['jaar']})", w, "naam en jaar van vergaan in de titel", "hoog")
            elif genoten == 1 and not jaren and re.search(r"VOC|V\.O\.C|Oost-?Indi|East[- ]?India|Compagnie", w["titel"], re.I):
                rij("schip", s["id"], f"{s['naam']} ({s['jaar']})", w, "titel noemt het VOC-schip; geen naamgenoot in MaSS", "hoog")
            else:
                rij("schip", s["id"], f"{s['naam']} ({s['jaar']})", w, "titel noemt een schip met deze naam", "middel",
                    f"{genoten} schepen met deze naam" if genoten > 1 else
                    "ander jaartal in de titel" if jaren else "de titel zegt niet dat het om het VOC-schip gaat")

    # Dubbele catalogusrecords van dezelfde titel eruit; een eerdere beoordeling blijft staan.
    pad = os.path.join(HIER, "model", "literatuur.csv")
    oud = {(r["doel"], r["doel_id"], r["url"]): r["beoordeling"] for r in lees(pad)} if os.path.exists(pad) else {}
    uniek = {}
    for r in rijen:
        r["beoordeling"] = oud.get((r["doel"], r["doel_id"], r["url"]), "")
        uniek.setdefault((r["doel"], r["doel_id"], norm(r["titel"]), r["jaar"]), r)
    rijen = sorted(uniek.values(), key=lambda r: (r["zekerheid"], r["doel"], r["doel_naam"], r["jaar"]))
    with open(pad, "w", encoding="utf-8-sig", newline="") as f:
        s = csv.DictWriter(f, fieldnames=list(rijen[0]), delimiter=";")
        s.writeheader()
        s.writerows(rijen)
    tel = {}
    for r in rijen:
        tel[(r["doel"], r["zekerheid"])] = tel.get((r["doel"], r["zekerheid"]), 0) + 1
    print("geschreven: model/literatuur.csv", tel)


# ---------------------------------------------------------------- Leupe

OAI = "https://service.archief.nl/gaf/oai/!open_oai.OAIHandler?verb=ListRecords&metadataPrefix=oai_ead&set=4.VEL"


def leupe():
    d = data_js()
    tekst = haal(OAI, accept="application/xml")
    wortel = ET.fromstring(tekst)
    kaal = lambda e: e.tag.rsplit("}", 1)[-1]
    namen = {}
    for s in d["schepen"]:
        namen.setdefault(norm(s["naam"]), []).append(s)
    uit = {}

    def loop(c):
        did = next((x for x in c if kaal(x) == "did"), None)
        titel, nr = "", ""
        for x in (did if did is not None else []):
            if kaal(x) == "unittitle":
                titel = " ".join("".join(x.itertext()).split())
            elif kaal(x) == "unitid" and not x.get("type"):
                nr = x.text or ""
        mets = [x.get("href") for x in c.iter() if kaal(x) == "dao" and x.get("href")]
        handles = [x.text for x in c.iter() if kaal(x) == "unitid" and x.get("type") == "handle"]
        # Zeker is alleen: de titel noemt 'het schip X' en het jaar waarin X verging.
        m = re.search(r"\b(?:schip|jacht|fluit|fregat|hoeker)\s+(?:de\s+|het\s+|'t\s+)?([A-Z][\w' -]+)", titel)
        jaren = [int(j) for j in re.findall(r"\b(1[5-8]\d\d)\b", titel)]
        if m and mets:
            woorden = norm(m.group(1)).split()
            for n in range(len(woorden), 0, -1):
                for s in namen.get(" ".join(woorden[:n]), []):
                    if any(abs(j - s["jaar"]) <= 1 for j in jaren):
                        uit.setdefault(s["id"], []).append({"titel": titel, "nr": nr, "mets": mets[0],
                                                           "pagina": handles[0] if handles else ""})
        for k in c:
            if kaal(k) == "c":
                loop(k)

    for e in wortel.iter():
        if kaal(e) == "dsc":
            for c in e:
                if kaal(c) == "c":
                    loop(c)
    # Per kaart het beeld uit het METS-bestand; alleen als daar 'publiek domein' bij staat.
    for sid, kaarten in uit.items():
        for k in kaarten:
            mets = haal(k.pop("mets"), accept="application/xml")
            iiif = re.search(r'https://[^"<\s]+/info\.json', mets)
            k["vrij"] = bool(re.search(r"publiek domein|rechtenvrij", mets, re.I))
            k["thumb"] = iiif.group(0).replace("info.json", "full/!600,600/0/default.jpg") if iiif else ""
        uit[sid] = [k for k in kaarten if k["vrij"] and k["thumb"]]
        print(sid, [(k["nr"], k["titel"][:60]) for k in uit[sid]])
    bewaar("leupe.json", {k: v for k, v in uit.items() if v})


if __name__ == "__main__":
    delen = {"beeldbank": beeldbank, "rijksmuseum": rijksmuseum, "literatuur": literatuur, "leupe": leupe}
    for naam in (sys.argv[1:] or list(delen)):
        print("==", naam)
        delen[naam]()
