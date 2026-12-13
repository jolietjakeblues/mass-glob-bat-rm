#!/usr/bin/env python3
"""Zoekt per gekoppeld schip de documenten in het VOC-archief die het schip noemen.

Gebruikt de MCP-server van GLOBALISE (https://mcp.globalise.nl/mcp, alleen lezen,
60 aanvragen per minuut). GLOBALISE heeft maar weinig scheepsnamen aan een schip
gekoppeld. Daarom wordt gezocht op de scheepsnaam als gemarkeerde scheepsnaam in de
tekst, binnen de jaren waarin het schip voer tot twee jaar na de ondergang. Een ander
schip met dezelfde naam in dezelfde jaren komt dus mee.

Bewaart per schip data/brieven/{schip}.json. Wat er al staat, wordt overgeslagen.
"""
import argparse
import csv
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

MCP = "https://mcp.globalise.nl/mcp"
HIER = os.path.dirname(os.path.abspath(__file__))
UIT = os.path.join(HIER, "data", "brieven")


def roep(naam, argumenten):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                       "params": {"name": naam, "arguments": argumenten}}).encode("utf-8")
    req = urllib.request.Request(MCP, data=body, headers={
        "Content-Type": "application/json", "Accept": "application/json, text/event-stream",
        "User-Agent": "erfgoed-koppeltest/0.1"})
    with urllib.request.urlopen(req, timeout=90) as r:
        tekst = r.read().decode("utf-8")
    m = re.search(r"\{.*\}", tekst, re.S)
    d = json.loads(m.group(0))
    if "error" in d:
        raise RuntimeError(str(d["error"])[:300])
    res = d["result"]
    if res.get("isError"):
        raise RuntimeError(str(res.get("content"))[:300])
    return json.loads(res["content"][0]["text"])


def jaar(w):
    m = re.match(r"\s*(\d{4})", str(w or ""))
    return int(m.group(1)) if m else None


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--tabel", default=os.path.join(HIER, "koppeling_mass_das.csv"))
    ap.add_argument("--pauze", type=float, default=2.5, help="seconden tussen aanvragen; sneller geeft HTTP 429")
    ap.add_argument("--max", type=int, default=0, help="hooguit zoveel schepen (0 = alle)")
    a = ap.parse_args()
    os.makedirs(UIT, exist_ok=True)

    with open(a.tabel, encoding="utf-8-sig", newline="") as f:
        rijen = [r for r in csv.DictReader(f, delimiter=";")
                 if r["zekerheid"] == "hoog" and r["beoordeling"].lower() != "nee"]
    gedaan = 0
    for n, r in enumerate(rijen, 1):
        sid = r["das_schip"].rsplit(":", 1)[1]
        pad = os.path.join(UIT, sid + ".json")
        if os.path.exists(pad):
            continue
        zink = jaar(r["mass_zinkjaar"])
        begin = jaar(r["das_eerste_jaar"]) or jaar(r["das_bouwjaar"]) or (zink - 1 if zink else None)
        if not zink or not begin:
            continue
        van, tot = max(1595, min(begin, zink)), min(1800, zink + 2)
        for poging in range(3):
            try:
                x = roep("search_documents", {
                    "query": f"ship:{sid}", "match_records": "links_and_names",
                    "year_from": van, "year_to": tot, "page_size": 3,
                    "snippets_per_document": 1, "places_per_document": 0})
                break
            except urllib.error.HTTPError as e:
                if e.code == 429:
                    print("  te veel aanvragen, een minuut wachten", flush=True)
                    time.sleep(65)
                else:
                    print(f"  HTTP {e.code} bij {sid}", flush=True)
                    time.sleep(10)
                x = None
            except Exception as e:
                print(f"  fout bij {sid}: {e}", flush=True)
                time.sleep(10)
                x = None
        if x is None:
            continue
        gevonden = (x.get("record_matching") or {}).get("documents_found") or {}
        uit = {
            "schip": sid, "van": van, "tot": tot,
            "documenten": x.get("matching_documents", 0),
            "via_koppeling": gevonden.get("links", 0),
            "zoek_url": (x.get("search_on_globalise_nl") or {}).get("url", ""),
            "top": [{"id": d.get("document_id"), "titel": d.get("title"), "datum": d.get("date"),
                     "plaats": d.get("settlement"), "soort": d.get("document_types"),
                     "vermeldingen": d.get("mentions"), "fragment": (d.get("snippets") or [""])[0]}
                    for d in (x.get("results") or [])[:3]],
        }
        with open(pad, "w", encoding="utf-8") as f:
            json.dump(uit, f, ensure_ascii=False)
        gedaan += 1
        if n % 25 == 0:
            print(f"  {n}/{len(rijen)}", flush=True)
        if a.max and gedaan >= a.max:
            break
        time.sleep(a.pauze)
    print("Klaar.", flush=True)


if __name__ == "__main__":
    sys.exit(main())
