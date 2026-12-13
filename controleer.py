#!/usr/bin/env python3
"""Loopt site/data.js na: kloppen de koppelingen onderling en werken de links?

Drie soorten controles:
  1. inhoud   past de datering of plaats van de bron bij het wrak in MaSS?
  2. links    bestaan de pagina's waar de site naar verwijst? (steekproef, --alles voor alles)
  3. volledig ontbreken er velden waar de site op rekent?
Het script verandert niets; het meldt alleen.
"""
import argparse
import json
import os
import random
import re
import time
import urllib.parse
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

HIER = os.path.dirname(os.path.abspath(__file__))
AGENT = {"User-Agent": "erfgoed-koppeltest/0.1", "Accept": "text/html,*/*;q=0.8"}


def status(url):
    """HTTP-status van een pagina. Sommige servers weigeren HEAD, dus altijd GET; bij 429 even wachten."""
    for poging in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=60) as r:
                r.read(200)
                return r.status
        except urllib.error.HTTPError as e:
            if e.code != 429:
                return e.code
            time.sleep(15 * (poging + 1))
        except Exception as e:
            return type(e).__name__
    return 429


def links(naam, urls, n, alles):
    urls = sorted(set(u for u in urls if u))
    proef = urls if alles or len(urls) <= n else random.sample(urls, n)
    with ThreadPoolExecutor(1 if "linkeddata.cultureelerfgoed" in " ".join(proef[:1]) else 6) as pool:
        uitkomst = list(pool.map(status, proef))
    fout = [(u, s) for u, s in zip(proef, uitkomst) if s != 200]
    print(f"  {naam}: {len(proef)} van {len(urls)} getest, {len(fout)} niet goed")
    for u, s in fout[:8]:
        print(f"      {s}  {u}")
    return fout


def jaren(tekst):
    m = re.match(r"\s*(-?\d{1,4})\s*-\s*(-?\d{1,4})\s*$", tekst or "")
    return (int(m.group(1)), int(m.group(2))) if m else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--alles", action="store_true", help="test alle links in plaats van een steekproef")
    ap.add_argument("--geen-links", action="store_true")
    a = ap.parse_args()
    random.seed(1)
    with open(os.path.join(HIER, "site", "data.js"), encoding="utf-8") as f:
        D = json.loads(f.read()[len("window.DATA = "):].rstrip().rstrip(";"))
    S, W = D["schepen"], D["wrakken"]

    print("== SCHEPEN MET EEN REIS:", len(S))
    print("  zonder plek:", sum(1 for s in S if s["lat"] is None), "| zonder reis op de kaart:", sum(1 for s in S if not s["lijnen"]),
          "| zonder kamer:", sum(1 for s in S if not s["kamer"]), "| zonder jaar:", sum(1 for s in S if not s["jaar"]))
    dubbel = [k for k, v in Counter(s["das"] for s in S).items() if v > 1]
    print("  DAS-schip aan meer dan een wrak gekoppeld:", len(dubbel),
          [(s["naam"], s["jaar"], s["id"]) for s in S if s["das"] in dubbel])
    # reis na het vergaan
    laat = []
    for s in S:
        for r in s["reizen"]:
            j = (r.get("vertrek") or "")[:4]
            if j.isdigit() and int(j) > s["jaar"] + 1:
                laat.append((s["naam"], s["jaar"], r["nr"], j))
    print("  reis die later vertrekt dan het vergaan:", len(laat), laat[:8])
    # opvarenden: uitreis lang voor het vergaan
    ver = [(s["naam"], s["jaar"], s["opvarenden"]["vertrek"][:4]) for s in S if s["opvarenden"]
           and s["opvarenden"]["vertrek"][:4].isdigit() and s["jaar"] - int(s["opvarenden"]["vertrek"][:4]) > 3]
    print("  opvarenden: laatste uitreis meer dan 3 jaar voor het vergaan:", len(ver), ver[:10])
    klein = [(s["naam"], s["jaar"], s["opvarenden"]["n"]) for s in S if s["opvarenden"] and s["opvarenden"]["n"] < 20]
    print("  opvarenden: minder dan 20 mensen:", len(klein), klein[:10])
    # lading: boekjaar buiten de vaarjaren
    raar = []
    for s in S:
        for l in s["lading"]:
            bj = int(l["boekjaar"][:4])
            if bj > s["jaar"] + 1:
                raar.append((s["naam"], s["jaar"], l["boekjaar"], l["nr"]))
    print("  lading: boekjaar na het vergaan:", len(raar), raar[:8])
    # rijksmonumenten per kamer
    print("  rijksmonumenten per kamer:", {k: [m["nr"] for m in v] for k, v in D["rijksmonumenten"].items()})
    print("  schepen per kamer zonder monument:", Counter(s["kamer"] for s in S if s["kamer"] and s["kamer"] not in D["rijksmonumenten"]))
    print("  koloniale objecten:", {k: v["aantal"] for k, v in D["koloniaal"].items()},
          "| schepen per streek:", Counter(x for s in S for x in s["streken"]))
    zonder_beeld = [o["uri"] for v in D["koloniaal"].values() for o in v["objecten"] if not o["beeld"]]
    print("  getoonde objecten zonder beeld:", len(zonder_beeld))

    print("\n== WRAKKEN ZONDER NAAM:", len(W))
    print("  met foto's:", sum(1 for w in W if w["fotos"]), "| onderzoek:", sum(1 for w in W if w["onderzoek"]),
          "| Archis:", sum(1 for w in W if w["cho"]), "| rijksmonument:", sum(1 for w in W if w["rijksmonument"]),
          "| zonder jaar:", sum(1 for w in W if not w["jaar"]), "| ook VOC-schip:", [w["naam"] for w in W if w["voc"]])
    print("  onderzoek, datering bron tegenover MaSS:")
    for w in W:
        for o in w["onderzoek"]:
            print(f"      {o['bron']:8} {o['titel'][:55]:55} -> {w['naam']} ({w['van']}-{w['tot']})")
    print("  Archis-complex met datering die niet overlapt met MaSS:")
    n = 0
    for w in W:
        for c in w["cho"]:
            j = jaren(c["jaren"])
            if j and w["van"] and w["tot"] and (j[1] < w["van"] - 50 or j[0] > w["tot"] + 50):
                n += 1
                print(f"      {w['naam']} ({w['van']}-{w['tot']}) tegenover {c['klasse']} {c['jaren']} {c['uri']}")
    print("      aantal:", n)
    print("  Batavialand: de kavelcode van het wrak staat niet in de aanduiding van de collectie:")
    n = 0
    for w in W:
        if not w["aanduiding"]:
            continue
        codes = re.findall(r"[A-Z]{1,3} ?\d{1,4}", w["naam"].upper())
        plat = re.sub(r"[^A-Z0-9]", "", w["aanduiding"].upper())
        kern = re.sub(r"[^A-Z0-9]", "", re.sub(r"\(.*?\)", "", w["naam"]).upper())
        if not (kern in plat or any(c.replace(" ", "") in plat or c.replace(" ", "")[1:] in plat for c in codes)):
            n += 1
            print(f"      {w['id']} {w['naam']}  <->  {w['aanduiding'][:90]}")
    print("      aantal:", n)
    print("  rijksmonument bij wrak:")
    for w in W:
        if w["rijksmonument"]:
            print(f"      {w['rijksmonument']['nr']} {w['naam']:28} {w['rijksmonument']['tekst'][:70]}")

    if a.geen_links:
        return
    print("\n== LINKS")
    reg = "https://monumentenregister.cultureelerfgoed.nl/monumenten/"
    nrs = {m["nr"] for v in D["rijksmonumenten"].values() for m in v} | {w["rijksmonument"]["nr"] for w in W if w["rijksmonument"]}
    links("monumentenregister", [reg + n for n in nrs], 99, True)
    links("kennisbank", ["https://kennis.cultureelerfgoed.nl/index.php/Monumenten/" + w["rijksmonument"]["nr"] for w in W if w["rijksmonument"]], 99, True)
    links("foto's rijksmonumenten", [m["beeld"] for v in D["rijksmonumenten"].values() for m in v], 99, True)
    links("onderzoek (BoneInfo, RADAR)", [o["uri"] for x in S + W for o in x["onderzoek"]] + [o["rapport"] for x in S + W for o in x["onderzoek"]], 99, True)
    links("Archis in CHO", [c["uri"] for w in W for c in w["cho"]], 15, a.alles)
    links("koloniale objecten", [o["uri"] for v in D["koloniaal"].values() for o in v["objecten"]]
          + [o["beeld"] for v in D["koloniaal"].values() for o in v["objecten"]], 99, True)
    links("Batavialand-foto's", [f["beeld"] for w in W for f in w["fotos"]], 25, a.alles)
    links("Batavialand in Collectie Nederland", [f["uri"] for w in W for f in w["fotos"]], 10, a.alles)
    links("MaSS-wrak", ["https://mass.cultureelerfgoed.nl/id/" + x["id"] for x in S + W], 25, a.alles)
    links("MaSS-beeld", [x["beeld"] for x in S + W], 25, a.alles)
    links("Globalise-schip", ["https://id.globalise.nl/hdl:20.500.14722/ship:" + s["das"] for s in S], 15, a.alles)
    links("DAS-reis", [r["url"] for s in S for r in s["reizen"]], 10, a.alles)
    links("Boekhouder-Generaal", ["https://bgb.resources.huygens.knaw.nl/voyage/" + l["nr"] for s in S for l in s["lading"]], 10, a.alles)
    docs = []
    for s in S:
        for t in (s["brieven"] or {}).get("top", []):
            m = re.match(r"^NL-HaNA_1\.04\.02_([^_]+)_(.+)$", t["id"])
            docs.append(f"https://globalise.nl/hdl:20.500.14722/inventory:{m.group(1)}/{m.group(2)}" if m else "GEEN-PATROON:" + t["id"])
    print("  documenten zonder herkenbaar nummer:", sum(1 for d in docs if d.startswith("GEEN")))
    links("Globalise-leeszaal", [d for d in docs if not d.startswith("GEEN")], 10, a.alles)
    links("Dutch Ships and Sailors", ["https://semanticweb.cs.vu.nl/dss/browse/list_resource?r=" + urllib.parse.quote(
        "http://purl.org/collections/nl/dss/das/voyage-" + s["opvarenden"]["reis"].replace(".", "_"), safe="")
        for s in S if s["opvarenden"]], 5, a.alles)


if __name__ == "__main__":
    main()
