#!/usr/bin/env python3
"""Haalt bij GLOBALISE de schepen, reizen en plaatsen op die bij de koppeltabel horen.

Leest koppeling_mass_das.csv (zekerheid 'hoog', of wat --ook noemt) en bewaart per
entiteit de JSON-LD van https://id.globalise.nl in data/globalise/{ship,voyage,place}/.
Wat er al staat, wordt niet opnieuw opgehaald. Stopt bij HTTP 429, en bij 403 als
ook een bekend record niet meer te halen is (403 betekent anders: bestaat niet).
"""
import argparse
import csv
import gzip
import json
import os
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

BASIS = "https://id.globalise.nl/hdl:20.500.14722/"
HIER = os.path.dirname(os.path.abspath(__file__))
UIT = os.path.join(HIER, "data", "globalise")


class Stop(Exception):
    pass


def pad(soort, ident):
    return os.path.join(UIT, soort, ident.replace(":", "_").replace("/", "_") + ".json")


def haal(soort, ident, pauze):
    """Geeft de JSON van een entiteit; uit de map als die er al staat."""
    p = pad(soort, ident)
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    req = urllib.request.Request(BASIS + f"{soort}:{ident}.json",
                                 headers={"Accept-Encoding": "gzip", "User-Agent": "erfgoed-koppeltest/0.1"})
    for poging in range(3):
        try:
            with urllib.request.urlopen(req, timeout=40) as r:
                ruw = r.read()
                if r.headers.get("Content-Encoding") == "gzip" or ruw[:2] == b"\x1f\x8b":
                    ruw = gzip.decompress(ruw)
            d = json.loads(ruw.decode("utf-8"))
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w", encoding="utf-8") as f:
                json.dump(d, f, ensure_ascii=False)
            time.sleep(pauze)
            return d
        except urllib.error.HTTPError as e:
            # De opslag geeft 403 voor een record dat niet bestaat. Alleen stoppen als
            # ook een record dat zeker bestaat niet meer te halen is.
            if e.code == 429 or (e.code == 403 and not bereikbaar()):
                raise Stop(f"HTTP {e.code} bij {soort}:{ident}")
            if e.code in (403, 404):
                print(f"  niet gevonden: {soort}:{ident}", flush=True)
                return None
            time.sleep(5 * (poging + 1))
        except Exception as e:                       # netwerkfout: even wachten en opnieuw
            print(f"  fout bij {soort}:{ident}: {e}", flush=True)
            time.sleep(5 * (poging + 1))
    print(f"  opgegeven: {soort}:{ident}", flush=True)
    return None


def bereikbaar():
    """Is een record dat zeker bestaat nog op te halen?"""
    try:
        with urllib.request.urlopen(BASIS + "ship:DAS_ship0001.json", timeout=40) as r:
            return r.status == 200
    except Exception:
        return False


def ids_in(obj, soort):
    """Alle verwijzingen naar entiteiten van deze soort ergens in de JSON."""
    gevonden = set()
    merk = BASIS + soort + ":"

    def loop(o):
        if isinstance(o, dict):
            i = o.get("id")
            if isinstance(i, str) and i.startswith(merk):
                gevonden.add(i[len(merk):])
            for v in o.values():
                loop(v)
        elif isinstance(o, list):
            for v in o:
                loop(v)
    loop(obj)
    return gevonden


def haal_veel(soort, ids, pauze, draden):
    """Haalt een reeks entiteiten op met een paar aanvragen tegelijk; geeft de JSON's terug."""
    ids = sorted(ids)
    uit = []
    with ThreadPoolExecutor(max_workers=draden) as pool:
        for n, d in enumerate(pool.map(lambda i: haal(soort, i, pauze), ids), 1):
            if d:
                uit.append(d)
            if n % 250 == 0:
                print(f"  {soort} {n}/{len(ids)}", flush=True)
    return uit


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--tabel", default=os.path.join(HIER, "koppeling_mass_das.csv"))
    ap.add_argument("--ook", nargs="*", default=[], help="extra zekerheden, bv. middel")
    ap.add_argument("--pauze", type=float, default=0.2, help="seconden na elke aanroep, per draad")
    ap.add_argument("--draden", type=int, default=6, help="aantal aanvragen tegelijk")
    a = ap.parse_args()

    with open(a.tabel, encoding="utf-8-sig", newline="") as f:
        rijen = list(csv.DictReader(f, delimiter=";"))
    mee = {"hoog", *a.ook}
    schepen = sorted({r["das_schip"].rsplit(":", 1)[1] for r in rijen
                      if r["zekerheid"] in mee and r["beoordeling"].lower() != "nee"})
    print(f"{len(schepen)} schepen", flush=True)

    try:
        reizen, plaatsen = set(), set()
        for d in haal_veel("ship", schepen, a.pauze, a.draden):
            reizen |= ids_in(d, "voyage")
            plaatsen |= ids_in(d, "place")
        print(f"{len(reizen)} reizen", flush=True)
        for d in haal_veel("voyage", reizen, a.pauze, a.draden):
            plaatsen |= ids_in(d, "place")
        print(f"{len(plaatsen)} plaatsen", flush=True)
        haal_veel("place", plaatsen, a.pauze, a.draden)
    except Stop as e:
        print(f"Gestopt: {e}. De stand is bewaard; start later opnieuw.", flush=True)
        sys.exit(2)
    print("Klaar.", flush=True)


if __name__ == "__main__":
    main()
