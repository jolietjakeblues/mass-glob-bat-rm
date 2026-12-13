#!/usr/bin/env python3
"""Koppelt reizen uit de Boekhouder-Generaal Batavia (BGB, Huygens Instituut) aan de
gekoppelde VOC-schepen en haalt per reis de lading op.

BGB beschrijft ruim 18.000 reizen met lading uit de achttiende eeuw. De pagina van een
reis verwijst bij reizen tussen Nederland en Azie zelf naar het DAS-reisnummer.

Stappen:
  1. data/bgb/reizen.xls   de export van alle reizen (wordt opgehaald als hij ontbreekt)
  2. kandidaten: zelfde scheepsnaam, boekjaar binnen de vaarjaren van het schip
  3. data/bgb/reis/{nr}.html   de pagina per kandidaat (cache)
  4. model/reizen_bgb.csv   de koppeltabel; data/bgb/lading.json   de lading per reis

Zekerheid: hoog = BGB noemt een DAS-reis van dit schip; middel = alleen naam en jaar
(reizen binnen Azie staan niet in DAS); strijdig = BGB noemt een DAS-reis van een ander schip.
"""
import argparse
import csv
import html
import json
import os
import re
import time
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

import xlrd

from koppel_mass_das import norm

BGB = "https://bgb.resources.huygens.knaw.nl/"
HIER = os.path.dirname(os.path.abspath(__file__))
MAP = os.path.join(HIER, "data", "bgb")
AGENT = {"User-Agent": "erfgoed-koppeltest/0.1"}


def haal(url, pad, pauze):
    if os.path.exists(pad) and os.path.getsize(pad) > 500:
        return
    with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=120) as r:
        inhoud = r.read()
    with open(pad, "wb") as f:
        f.write(inhoud)
    time.sleep(pauze)


def schoon(t):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", t))).strip()


def lees_reis(pad):
    """Geeft (velden, lading) van een reispagina."""
    with open(pad, encoding="utf-8", errors="replace") as f:
        t = re.sub(r"<!--.*?-->", "", f.read(), flags=re.S)
    velden = {schoon(a): schoon(b) for a, b in
              re.findall(r'<th class="label">(.*?)</th>\s*<td class="field">(.*?)</td>', t, flags=re.S)}
    m = re.search(r"field_voynumber=([\d.]+)", t)
    velden["das"] = m.group(1) if m else ""
    lading = []
    deel = t.split("Cargo details", 1)[1] if "Cargo details" in t else ""
    for rij in re.findall(r"<tr[^>]*>(.*?)</tr>", deel, flags=re.S):
        cel = [schoon(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", rij, flags=re.S)]
        if len(cel) >= 5 and cel[2] and not cel[0].lower().startswith("total"):
            lading.append({"aantal": cel[0], "eenheid": cel[1], "product": cel[2],
                           "soort": cel[3].strip("- "), "waarde": cel[4].strip("- "),
                           "waarde_indisch": cel[5].strip("- ") if len(cel) > 5 else ""})
    return velden, lading


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pauze", type=float, default=0.4)
    ap.add_argument("--draden", type=int, default=3)
    a = ap.parse_args()
    os.makedirs(os.path.join(MAP, "reis"), exist_ok=True)
    xls = os.path.join(MAP, "reizen.xls")
    haal(BGB + "voyages_results_excel?start=0&group_by_all=on", xls, 0)
    blad = xlrd.open_workbook(xls).sheet_by_index(0)

    with open(os.path.join(HIER, "site", "data.js"), encoding="utf-8") as f:
        schepen = json.loads(f.read()[len("window.DATA = "):].rstrip().rstrip(";"))["schepen"]
    per_naam = defaultdict(list)
    for s in schepen:
        jaren = [int(r["vertrek"][:4]) for r in s["reizen"] if r.get("vertrek")]
        s["_van"] = min(jaren + [s["bouwjaar"] or 9999, s["jaar"]]) - 1
        s["_das"] = {r["nr"].lstrip("0") for r in s["reizen"]}
        per_naam[norm(s["naam"])].append(s)

    kandidaten = []
    for i in range(blad.nrows):
        nr, naam, boekjaar, van, van_regio, aankomst, naar, naar_regio, waarde, _ = blad.row_values(i)
        m = re.match(r"\d{4}", str(boekjaar))
        if not m or not str(naam).strip():
            continue
        for s in per_naam.get(norm(str(naam)), []):
            if s["_van"] <= int(m.group()) <= s["jaar"] + 1:
                kandidaten.append((str(int(nr)), s, {"schip": naam, "boekjaar": boekjaar,
                                   "van": van or van_regio, "naar": naar or naar_regio}))
    nummers = sorted({k[0] for k in kandidaten}, key=int)
    print(len(kandidaten), "kandidaten,", len(nummers), "pagina's", flush=True)

    def een(nr):
        try:
            haal(BGB + "voyage/" + nr, os.path.join(MAP, "reis", nr + ".html"), a.pauze)
        except Exception as e:
            print("  fout bij", nr, e, flush=True)
    with ThreadPoolExecutor(a.draden) as pool:
        for i, _ in enumerate(pool.map(een, nummers), 1):
            if i % 250 == 0:
                print(f"  {i}/{len(nummers)}", flush=True)

    uit = os.path.join(HIER, "model", "reizen_bgb.csv")
    oud = {}
    if os.path.exists(uit):
        with open(uit, encoding="utf-8-sig", newline="") as f:
            oud = {(r["bgb_reis"], r["das_schip"]): r.get("beoordeling", "") for r in csv.DictReader(f, delimiter=";")}
    rijen, lading = [], {}
    for nr, s, x in kandidaten:
        pad = os.path.join(MAP, "reis", nr + ".html")
        if not os.path.exists(pad):
            continue
        velden, goederen = lees_reis(pad)
        das = velden["das"]
        zekerheid = "hoog" if das and das in s["_das"] else "strijdig" if das else "middel"
        lading[nr] = {"vertrek": velden.get("Departure date", "").strip("- "),
                      "aankomst": velden.get("Arrival date", "").strip("- "),
                      "waarde": velden.get("Total value Dutch guilders", "").strip("- "),
                      "waarde_indisch": velden.get("Total value Indian guilders", "").strip("- "),
                      "goederen": goederen}
        rijen.append({"bgb_reis": BGB + "voyage/" + nr, "schip": x["schip"], "boekjaar": x["boekjaar"],
                      "van": x["van"], "naar": x["naar"], "aankomst": lading[nr]["aankomst"],
                      "waarde_gulden": lading[nr]["waarde"], "regels_lading": len(goederen), "das_reis_volgens_bgb": das,
                      "das_schip": s["das"], "mass_uri": "https://mass.cultureelerfgoed.nl/id/" + s["id"],
                      "mass_naam": s["naam"], "zinkjaar": s["jaar"],
                      "methode": "DAS-reisnummer" if zekerheid == "hoog" else "naam+boekjaar",
                      "zekerheid": zekerheid, "beoordeling": oud.get((BGB + "voyage/" + nr, s["das"]), "")})
    # Past een reis op naam bij meer dan een schip, dan is ze voor geen van beide zeker.
    rijen.sort(key=lambda r: (r["mass_naam"], r["zinkjaar"], r["boekjaar"], r["bgb_reis"]))
    with open(uit, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rijen[0].keys()), delimiter=";")
        w.writeheader()
        w.writerows(rijen)
    with open(os.path.join(MAP, "lading.json"), "w", encoding="utf-8") as f:
        json.dump(lading, f, ensure_ascii=False)
    tel = defaultdict(int)
    for r in rijen:
        tel[r["zekerheid"]] += 1
    print("geschreven:", uit, dict(tel), "schepen met hoog:", len({r["das_schip"] for r in rijen if r["zekerheid"] == "hoog"}))


if __name__ == "__main__":
    main()
