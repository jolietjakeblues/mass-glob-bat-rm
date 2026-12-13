#!/usr/bin/env python3
"""Maakt model/rijksmonumenten_voc.csv: rijksmonumenten van de VOC, per kamer.

De selectie is met de hand gemaakt uit een zoekvraag op de zoekindex van de CHO-data
(dataset rce/erfgoed, service Erfgoed-ceo; zie github.com/jolietjakeblues/elastic-ceo):
rijksmonumenten waarvan de formele omschrijving de Oost-Indische Compagnie noemt.
Dit script haalt bij die nummers adres, ligging, tekst en beeld op. De kolom
`beoordeling` in het CSV gaat voor: `nee` laat een monument weg.
"""
import csv
import json
import os
import re
import urllib.request

ES = "https://api.linkeddata.cultureelerfgoed.nl/datasets/rce/erfgoed/services/Erfgoed-ceo/_search"
P = "https://linkeddata cultureelerfgoed nl/def/ceo-elastic#"
HIER = os.path.dirname(os.path.abspath(__file__))
UIT = os.path.join(HIER, "model", "rijksmonumenten_voc.csv")

# kamer, rijksmonumentnummer, korte naam, waarop de toewijzing aan de kamer berust
KEUZE = [
    ("Amsterdam", "2012", "Oost-Indisch Huis", "omschrijving noemt het Oost Indisch Huis"),
    ("Amsterdam", "3959", "Voorgebouw van de lijnbaan van de VOC", "omschrijving noemt de lijnbaan van de Oost Indische Compagnie"),
    ("Hoorn", "22488", "Kamer van de VOC in Hoorn", "omschrijving: voormalige Kamer van de Oost Indische Compagnie"),
    ("Hoorn", "22533", "Oost-Indische pakhuizen", "omschrijving: deel van de O.I.Pakhuizen, schoorsteenmantel met initialen van de O.I.C."),
    ("Enkhuizen", "15235", "Peperhuis, pakhuizen van de VOC", "omschrijving: pakhuizen van de Oost-Indische Compagnie"),
    ("Delft", "11981", "Oost-Indisch Huis", "omschrijving: voormalig Oost-Indisch Huis"),
    ("Delft", "32873", "Depot van de VOC in Delfshaven", "Stadsarchief Rotterdam: het zeemagazijn in Delfshaven is gebouwd in opdracht van de kamer Delft"),
    ("Zeeland", "29283", "Woning van de opper-equipagemeester", "omschrijving noemt de Oost-Indische Compagnie; Middelburg"),
    ("Zeeland", "28675", "Kloveniersdoelen", "omschrijving: in 1787-1788 afgestaan aan de V.O.C.; Middelburg"),
]


def zoek(nummers):
    body = json.dumps({"size": len(nummers), "query": {"terms": {P + "rijksmonumentnummer": nummers}}}).encode()
    req = urllib.request.Request(ES, data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)["hits"]["hits"]


def midden(wkt):
    paren = re.findall(r"(-?\d+\.\d+) (-?\d+\.\d+)", wkt or "")
    if not paren:
        return "", ""
    lon = sum(float(a) for a, _ in paren) / len(paren)
    lat = sum(float(b) for _, b in paren) / len(paren)
    return round(lon, 5), round(lat, 5)


def main():
    hits = zoek([k[1] for k in KEUZE])
    if len(hits) < len(KEUZE):          # het nummerveld kan ook als getal zijn opgeslagen
        hits = hits or zoek([int(k[1]) for k in KEUZE])
    per = {}
    for h in hits:
        s = {k.rsplit("#", 1)[-1]: v for k, v in h["_source"].items()}
        per[str(s["rijksmonumentnummer"][0])] = s
    oud = {}
    if os.path.exists(UIT):
        with open(UIT, encoding="utf-8-sig", newline="") as f:
            oud = {r["rijksmonumentnummer"]: r.get("beoordeling", "") for r in csv.DictReader(f, delimiter=";")}
    os.makedirs(os.path.dirname(UIT), exist_ok=True)
    velden = ["kamer", "rijksmonumentnummer", "naam", "adres", "plaats", "lon", "lat", "tekst",
              "afbeelding", "toewijzing", "beoordeling"]
    with open(UIT, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=velden, delimiter=";")
        w.writeheader()
        for kamer, nr, naam, waarom in KEUZE:
            s = per.get(nr)
            if not s:
                print("niet gevonden:", nr)
                continue
            lon, lat = midden((s.get("asWKT") or [""])[0])
            adressen = sorted(s.get("volledigAdres") or [])
            tekst = re.sub(r"\s+", " ", " ".join(s.get("omschrijving") or []))[:320]
            w.writerow({"kamer": kamer, "rijksmonumentnummer": nr, "naam": naam,
                        "adres": adressen[0] if adressen else "",
                        "plaats": (s.get("woonplaatsnaam") or s.get("gemeente") or [""])[0],
                        "lon": lon, "lat": lat, "tekst": tekst,
                        "afbeelding": (s.get("afbeelding") or [""])[0],
                        "toewijzing": waarom, "beoordeling": oud.get(nr, "")})
    print("geschreven:", UIT, len(per), "van", len(KEUZE))


if __name__ == "__main__":
    main()
