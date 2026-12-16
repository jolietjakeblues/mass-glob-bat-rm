#!/usr/bin/env python3
"""Koppelt de begravenen van de Hollandsche begraafplaats in Nagasaki aan de vergane schepen.

Bron: de lijst die Leon Bok (Dodenakkers) aanleverde, data/opvarenden/Lijst begravenen
Hollandsche begraafplaats Nagasaki.xlsx (tabbladen 'Begraven aan land' en 'Begraven op zee').
Elke regel noemt het schip waarop iemand voer en het jaar van overlijden.

De koppeling gaat op scheepsnaam en jaar, langs het DAS-register:
  hoog    er was in dat jaar precies een DAS-schip met die naam in de vaart, dat schip is
          met zekerheid aan een MaSS-wrak gekoppeld en het overlijden valt niet na het zinkjaar;
  middel  er waren meer schepen met die naam in de vaart, waaronder een gekoppeld schip.
Regels zonder schip, met een schip buiten DAS of met een schip dat niet verging, komen niet
in de tabel; het script telt ze wel.

Staat dezelfde naam in het soldijboek van dat schip met hetzelfde sterfjaar, dan komt de
opvarende erbij in `dss_opvarende`. Het script kijkt in de uitreizen die voor het overlijden
vertrokken (data/opvarenden/, vanaf 1699). Met --haal haalt het de laatste uitreis voor elk
overlijden eerst op bij Dutch Ships and Sailors, als die er nog niet staat.

Uitvoer: model/nagasaki_begravenen.csv. De kolom `beoordeling` gaat voor en blijft bewaard.
Vraagt om openpyxl (pip install openpyxl).
"""
import argparse
import csv
import difflib
import json
import os
import re
import time
import unicodedata
from collections import Counter, defaultdict

from koppel_wrakken import HIER, bewaard, schrijf

BRON = os.path.join(HIER, "data", "opvarenden", "Lijst begravenen Hollandsche begraafplaats Nagasaki.xlsx")
UIT = os.path.join(HIER, "model", "nagasaki_begravenen.csv")
TABBLADEN = ("Begraven aan land", "Begraven op zee")
NA_LAATSTE_REIS = 15   # een schip dat niet verging, kon nog jaren in Azie varen
NAAM_GELIJK = 0.84     # drempel voor dezelfde naam in het soldijboek
NAAM_GELIJK_MET_HERKOMST = 0.75  # lagere drempel als ook de herkomst gelijk is
VELDEN = ["tabblad", "rij", "naam", "functie", "herkomst", "overleden_aan", "schip_in_lijst", "dag", "maand", "jaar",
          "steen", "bron", "das_schip", "mass_uri", "mass_naam", "mass_zinkjaar", "zekerheid", "toelichting",
          "dss_opvarende", "dss_naam", "beoordeling"]


def kern(t):
    """Scheepsnaam of persoonsnaam zonder lidwoorden, accenten en spellingverschillen."""
    t = unicodedata.normalize("NFKD", str(t)).encode("ascii", "ignore").decode().lower()
    t = re.sub(r"\b(de|het|'t|t|den|der|van|st\.?|sint|s)\b", " ", t)
    t = re.sub(r"[^a-z]", "", t)
    for a, b in (("ij", "y"), ("uy", "ui"), ("gh", "g"), ("ck", "k"), ("ae", "aa")):
        t = t.replace(a, b)
    return t


def lees_lijst():
    import openpyxl
    wb = openpyxl.load_workbook(BRON, data_only=True, read_only=True)
    for tab in TABBLADEN:
        rijen = wb[tab].iter_rows(values_only=True)
        kop = [str(k).strip() if k else "" for k in next(rijen)]
        for nr, r in enumerate(rijen, start=2):
            if any(c is not None for c in r):
                d = {k: (v.strip() if isinstance(v, str) else v) for k, v in zip(kop, r) if k}
                yield tab, nr, d


def das():
    """Per genormaliseerde naam de DAS-schepen, en per schip de jaren en de uitreizen."""
    pad = lambda n: os.path.join(HIER, "data", "das", n)
    namen, jaren, heen = defaultdict(set), defaultdict(list), defaultdict(list)
    with open(pad("das_shipNameVariant.csv"), encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            namen[kern(r["shipNameVariant"])].add(r["shipID"])
    with open(pad("das_voyage.csv"), encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            for veld in ("voyDepartureEDTF", "voyArrivalDateEDTF"):
                m = re.match(r"\d{4}", r[veld] or "")
                if m:
                    jaren[r["shipID"]].append(int(m.group()))
            if r["heenreis"] == "1" and (r["voyDepartureEDTF"] or "")[:4].isdigit():
                heen[r["shipID"]].append((int(r["voyDepartureEDTF"][:4]), r["voyNumberDAS"]))
    return namen, jaren, heen


def uitreizen(heen, jaar):
    """Reisnummers van de uitreizen (vanaf 1699) die voor of in het sterfjaar vertrokken, oudste eerst."""
    return [nr for vertrek, nr in sorted(heen) if 1699 <= vertrek <= jaar]


def haal(nr, pauze):
    """Haalt het soldijboek van een uitreis op als het er nog niet staat."""
    from fetch_opvarenden import vraag
    pad = os.path.join(HIER, "data", "opvarenden", nr + ".json")
    if os.path.exists(pad):
        return
    for poging in range(3):
        try:
            mensen = vraag(nr)
            with open(pad, "w", encoding="utf-8") as f:
                json.dump(mensen, f, ensure_ascii=False)
            print(f"  reis {nr}: {len(mensen)} opvarenden", flush=True)
            break
        except Exception as e:
            print(f"  fout bij {nr} (poging {poging + 1}): {e}", flush=True)
            time.sleep(20)
    time.sleep(pauze)


def in_soldijboek(naam, jaar, reizen, herkomst=""):
    """De opvarende met dezelfde naam en hetzelfde sterfjaar op een uitreis van dit schip.

    Is ook de herkomst gelijk, dan mag de naam iets meer afwijken (Spanning en Spanoge, beiden uit Dendermonde).
    """
    if kern(naam) in ("onbekend", "geennaam", ""):
        return None
    delen = str(naam).split(",", 1)
    sleutel = kern((delen[1] if len(delen) > 1 else "") + delen[0])
    beste = (0, None)
    for nr in reizen:
        pad = os.path.join(HIER, "data", "opvarenden", nr + ".json")
        if not os.path.exists(pad):
            continue
        with open(pad, encoding="utf-8") as f:
            for m in json.load(f):
                if m["einde_datum"][:4] != str(jaar):
                    continue
                score = difflib.SequenceMatcher(None, sleutel, kern(m["naam"])).ratio()
                if herkomst and kern(herkomst) == kern(m["herkomst"]):
                    score += NAAM_GELIJK - NAAM_GELIJK_MET_HERKOMST
                if score > beste[0]:
                    beste = (score, m)
    return beste[1] if beste[0] >= NAAM_GELIJK else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--haal", action="store_true", help="ontbrekende soldijboeken ophalen bij Dutch Ships and Sailors")
    ap.add_argument("--pauze", type=float, default=1.5)
    a = ap.parse_args()
    namen, jaren, heen = das()
    gekoppeld = {}
    with open(os.path.join(HIER, "koppeling_mass_das.csv"), encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f, delimiter=";"):
            if r["zekerheid"] == "hoog" and r["beoordeling"].strip().lower() != "nee" and r["mass_zinkjaar"].isdigit():
                gekoppeld[r["das_schip"].rsplit(":", 1)[-1]] = r
    oud = bewaard(UIT, ("tabblad", "rij", "das_schip"))
    stand, rijen, gezien = Counter(), [], set()
    for tab, nr, d in lees_lijst():
        schip, jaar = d.get("Schip waarop betrekking"), d.get("Overl.")
        if not schip or "dejima" in str(schip).lower() or not isinstance(jaar, int):
            stand["geen schip of geen jaar"] += 1
            continue
        kandidaten = namen.get(kern(schip), set())
        if not kandidaten:
            stand["scheepsnaam niet in DAS"] += 1
            continue
        in_de_vaart = []
        for sid in kandidaten:
            if not jaren[sid]:
                continue
            tot = int(gekoppeld[sid]["mass_zinkjaar"]) if sid in gekoppeld else max(jaren[sid]) + NA_LAATSTE_REIS
            if min(jaren[sid]) <= jaar <= tot:
                in_de_vaart.append(sid)
        raak = [s for s in in_de_vaart if s in gekoppeld]
        if not raak:
            stand["schip niet vergaan of jaar past niet"] += 1
            continue
        # Dezelfde persoon staat soms twee keer in de lijst (uit twee bronnen): een keer is genoeg.
        dubbel = (kern(d.get("Naam")), kern(schip), jaar, d.get("mnd"))
        if dubbel[0] not in ("onbekend", "geennaam") and dubbel in gezien:
            stand["dubbel in de lijst"] += 1
            continue
        gezien.add(dubbel)
        zeker = len(in_de_vaart) == 1
        stand["hoog" if zeker else "middel"] += 1
        for sid in raak:
            k = gekoppeld[sid]
            reizen = uitreizen(heen[sid], jaar) if zeker else []
            if a.haal and reizen:
                haal(reizen[-1], a.pauze)
            mens = in_soldijboek(d.get("Naam"), jaar, reizen, d.get("Afkomstig uit") or "")
            rijen.append({
                "tabblad": tab, "rij": nr, "naam": d.get("Naam") or "", "functie": d.get("Functie") or "",
                "herkomst": d.get("Afkomstig uit") or "", "overleden_aan": d.get("Overleden aan") or "",
                "schip_in_lijst": schip, "dag": d.get("Dag") or "", "maand": d.get("mnd") or "", "jaar": jaar,
                "steen": d.get("Steen") or "", "bron": d.get("Bron") or "",
                "das_schip": sid, "mass_uri": k["mass_uri"], "mass_naam": k["mass_naam"], "mass_zinkjaar": k["mass_zinkjaar"],
                "zekerheid": "hoog" if zeker else "middel",
                "toelichting": (f"enige DAS-schip met deze naam in de vaart in {jaar}; vergaan in {k['mass_zinkjaar']}" if zeker
                                else f"{len(in_de_vaart)} DAS-schepen met deze naam in de vaart in {jaar}"),
                "dss_opvarende": mens["uri"] if mens else "", "dss_naam": mens["naam"] if mens else "",
                "beoordeling": oud.get((tab, str(nr), sid), "")})
    rijen.sort(key=lambda r: (r["mass_naam"], r["jaar"], r["maand"] or 0, r["rij"]))
    schrijf(UIT, rijen, VELDEN)
    for k, v in stand.most_common():
        print(f"{v:4} {k}")
    print(f"{len(rijen)} regels naar {os.path.relpath(UIT, HIER)};",
          len({r['mass_uri'] for r in rijen if r['zekerheid'] == 'hoog'}), "schepen met zekerheid hoog;",
          sum(1 for r in rijen if r["dss_opvarende"]), "ook in het soldijboek")


if __name__ == "__main__":
    main()
