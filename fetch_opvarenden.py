#!/usr/bin/env python3
"""Haalt per gekoppeld schip de opvarenden van de laatste uitreis op.

Bron: Dutch Ships and Sailors (VU Amsterdam), het SPARQL-endpoint met de VOC Opvarenden
(soldijboeken, vanaf ongeveer 1700; CC0, https://doi.org/10.17026/DANS-Z57-KFKQ). Elke opvarende verwijst met vocopv:has_dasuitreis
naar de DAS-reis waarop hij uit Nederland vertrok; dat reisnummer kent de site al.

Uitvoer: data/opvarenden/{reisnummer}.json met per opvarende naam, rang, herkomst en
het einde van het dienstverband. De server is traag: een aanvraag per reis, met pauze.
"""
import argparse
import json
import os
import time
import urllib.parse
import urllib.request
from collections import defaultdict

SPARQL = "https://semanticweb.cs.vu.nl/dss/sparql/"
NS = "http://purl.org/collections/nl/dss/"
HIER = os.path.dirname(os.path.abspath(__file__))
UIT = os.path.join(HIER, "data", "opvarenden")
VELDEN = ("voornaam", "patroniem", "tussenvoegsel", "achternaam", "rang", "herkomst",
          "eindeManier", "eindePlaats", "eindeDatumJaar", "eindeDatumMaand", "eindeDatumDag")


def vraag(nr):
    reis = f"<{NS}das/voyage-{nr.replace('.', '_')}>"
    q = f"SELECT ?x ?p ?o WHERE {{ ?x <{NS}vocopv/has_dasuitreis> {reis} . ?x ?p ?o }}"
    url = SPARQL + "?" + urllib.parse.urlencode({"query": q, "format": "json"})
    req = urllib.request.Request(url, headers={"User-Agent": "erfgoed-koppeltest/0.1",
                                               "Accept": "application/sparql-results+json"})
    with urllib.request.urlopen(req, timeout=180) as r:
        rijen = json.load(r)["results"]["bindings"]
    per = defaultdict(dict)
    for b in rijen:
        veld = b["p"]["value"].rsplit("/", 1)[-1]
        if veld in VELDEN:
            per[b["x"]["value"]][veld] = b["o"]["value"]
    uit = []
    for uri, v in sorted(per.items()):
        datum = "-".join(x.zfill(2) for x in (v.get("eindeDatumJaar", ""), v.get("eindeDatumMaand", ""), v.get("eindeDatumDag", "")) if x)
        uit.append({"uri": uri,
                    "naam": " ".join(x for x in (v.get("voornaam"), v.get("patroniem"), v.get("tussenvoegsel"), v.get("achternaam")) if x),
                    "rang": v.get("rang", ""), "herkomst": v.get("herkomst", ""),
                    "einde": v.get("eindeManier", ""), "einde_plaats": v.get("eindePlaats", ""), "einde_datum": datum})
    return uit


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pauze", type=float, default=1.5)
    ap.add_argument("--max", type=int, default=0)
    a = ap.parse_args()
    os.makedirs(UIT, exist_ok=True)
    with open(os.path.join(HIER, "site", "data.js"), encoding="utf-8") as f:
        schepen = json.loads(f.read()[len("window.DATA = "):].rstrip().rstrip(";"))["schepen"]
    nummers = []
    for s in schepen:
        heen = [r for r in s["reizen"] if r["heen"] and (r.get("vertrek") or "0")[:4] >= "1699"]
        if heen:
            nummers.append(heen[-1]["nr"])
    nummers = sorted(set(nummers))
    if a.max:
        nummers = nummers[:a.max]
    for i, nr in enumerate(nummers, 1):
        pad = os.path.join(UIT, nr + ".json")
        if os.path.exists(pad):
            continue
        for poging in range(3):
            try:
                mensen = vraag(nr)
                with open(pad, "w", encoding="utf-8") as f:
                    json.dump(mensen, f, ensure_ascii=False)
                break
            except Exception as e:
                print(f"  fout bij {nr} (poging {poging + 1}): {e}", flush=True)
                time.sleep(20)
        time.sleep(a.pauze)
        if i % 25 == 0:
            print(f"  {i}/{len(nummers)}", flush=True)
    print("Klaar.", flush=True)


if __name__ == "__main__":
    main()
