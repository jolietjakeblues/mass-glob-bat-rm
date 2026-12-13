#!/usr/bin/env python3
"""Haalt de objecten uit een koloniale context in de Rijkscollectie op (dataset
rce/colonialobjects, CC BY-SA 4.0) en deelt ze in per streek.

Uitvoer: data/koloniaal.json. De indeling in streken is met de hand gemaakt op de
plaatsnaam bij 'vervaardigd in'; alleen streken waar de VOC-schepen kwamen doen mee.
"""
import csv
import html
import io
import json
import os
import urllib.parse
import urllib.request

SPARQL = "https://api.linkeddata.cultureelerfgoed.nl/datasets/rce/colonialobjects/sparql"
HIER = os.path.dirname(os.path.abspath(__file__))

# streek -> (plaatsnamen in de dataset, kader zuid/west/noord/oost in graden)
STREKEN = {
    "Batavia en Java": (["Batavia", "Java"], (-9.0, 105.0, -5.5, 115.0)),
    "Sumatra": (["Sumatra"], (-6.0, 95.0, 6.0, 106.5)),
    "Bali": (["Bali"], (-9.0, 114.4, -8.0, 115.8)),
    "de Molukken": (["Molukken", "Zuidoost-Molukken"], (-9.0, 124.0, 3.0, 135.0)),
    "Sulawesi": (["Noord-Sulawesi"], (-6.0, 118.5, 2.0, 125.5)),
    "Ceylon": (["Ceylon"], (5.5, 79.3, 10.0, 82.2)),
}

VRAAG = """
PREFIX sdo: <https://schema.org/>
PREFIX dct: <http://purl.org/dc/terms/>
PREFIX foaf: <http://xmlns.com/foaf/0.1/>
SELECT ?o ?titel ?plaats (SAMPLE(?b) AS ?beeld) (SAMPLE(?nr) AS ?nummer) (SAMPLE(?t) AS ?tijd) WHERE {
  ?o a sdo:VisualArtwork ; dct:title ?titel ; sdo:locationCreated ?pl .
  ?pl sdo:name ?plaats .
  OPTIONAL { ?o foaf:depiction ?b }
  OPTIONAL { ?o sdo:identifier ?nr }
  OPTIONAL { ?o sdo:temporal ?t }
} GROUP BY ?o ?titel ?plaats ORDER BY ?o
"""


def main():
    req = urllib.request.Request(SPARQL, data=urllib.parse.urlencode({"query": VRAAG}).encode(),
                                 headers={"Accept": "text/csv"})
    with urllib.request.urlopen(req, timeout=90) as r:
        rijen = list(csv.DictReader(io.StringIO(r.read().decode("utf-8"))))
    per_plaats = {}
    for naam, (plaatsen, _) in STREKEN.items():
        for p in plaatsen:
            per_plaats[p] = naam
    uit = {naam: {"kader": kader, "plaatsen": plaatsen, "objecten": []} for naam, (plaatsen, kader) in STREKEN.items()}
    gezien = set()
    for r in rijen:
        streek = per_plaats.get(r["plaats"])
        if not streek or r["o"] in gezien:
            continue
        gezien.add(r["o"])
        uit[streek]["objecten"].append({"uri": r["o"], "titel": html.unescape(r["titel"]), "plaats": r["plaats"],
                                        "beeld": r["beeld"].replace("1600x1600", "400x400"),
                                        "nummer": r["nummer"], "tijd": r["tijd"]})
    with open(os.path.join(HIER, "data", "koloniaal.json"), "w", encoding="utf-8") as f:
        json.dump(uit, f, ensure_ascii=False, indent=1)
    print(len(rijen), "rijen;", {k: len(v["objecten"]) for k, v in uit.items()})


if __name__ == "__main__":
    main()
