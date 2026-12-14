#!/usr/bin/env python3
"""Koppelt MaSS-vindplaatsen aan schepen uit de verrijkte DAS-set van GLOBALISE.

Invoer:  MaSS-records (map data/records/nl van mass-linked-data) en data/das/*.csv
         (Petram 2026, https://doi.org/10.34894/RJ7UEA, CC BY 4.0).
Uitvoer: koppeling_mass_das.csv, een regel per kandidaat, met zekerheid.

Zekerheid:
  hoog     naam gelijk, en het zinkjaar valt op de laatste reis van het schip of de
           DAS-tekst noemt het verlies van dit schip in dat jaar; en er is maar een
           schip dat zo past
  middel   naam gelijk en het zinkjaar valt binnen de vaartijd van het schip, of er
           passen meer schepen op de laatste reis
  laag     naam gelijk, maar de jaren passen niet of MaSS heeft geen zinkjaar
"""
import argparse
import csv
import glob
import json
import os
import re
import unicodedata
from collections import defaultdict

GLOBALISE = "https://id.globalise.nl/hdl:20.500.14722/ship:"
MASS = "https://mass.cultureelerfgoed.nl/id/"
VERLIES = re.compile(r"wreck|lost|sank|sunk|stranded|blown up|blew up|burnt|burned|set on fire|"
                     r"captured|taken by|foundered|perished|aground|ashore|missing|exploded|"
                     r"capsized|destroyed|went down", re.I)
HOOFDLETTERNAAM = re.compile(r"\b[A-Z][A-Z'’.\- ]{2,}[A-Z]\b")
LIDWOORDEN = {"de", "het", "t", "s", "den", "der", "van", "te", "ter", "ten", "d", "the", "of"}


def norm(naam):
    """Naam terugbrengen tot een vergelijkbare vorm."""
    s = re.sub(r"\(\+?[^)]*\)", " ", naam)          # "(+1629)" en andere toevoegingen
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    s = s.replace("ij", "y").replace("ck", "k").replace("ae", "aa")
    s = re.sub(r"[^a-z0-9]+", " ", s)
    s = re.sub(r"(?<=n)t\b", "d", s)               # 'Vliegent Hart' is 'Vliegend Hart'
    woorden = [w for w in s.split() if w not in LIDWOORDEN]
    return " ".join(woorden)


def jaar(waarde):
    m = re.match(r"\s*(\d{4})", str(waarde or ""))
    return int(m.group(1)) if m else None


def verlieszin(teksten, namen, m_van, m_tot):
    """Zoekt een zin die het verlies van dit schip in het zinkjaar noemt."""
    eigen = {norm(n) for n in namen}
    jaren = {str(j) for j in range(m_van, m_tot + 1)}
    for tekst in teksten:
        for zin in re.split(r"(?<=[.;])\s+", tekst):
            if not VERLIES.search(zin) or not any(j in zin for j in jaren):
                continue
            # Noemt de zin een schip in hoofdletters, dan moet het dit schip zijn.
            genoemd = [norm(n) for n in HOOFDLETTERNAAM.findall(zin)]
            genoemd = [n for n in genoemd if n]
            if genoemd and not any(n in eigen for n in genoemd):
                continue
            return zin.strip()
    return ""


def lees_csv(pad):
    with open(pad, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def laad_das(map_):
    schepen = {r["shipID"]: r for r in lees_csv(os.path.join(map_, "das_ship.csv"))}
    plaatsen = {r["placeID"]: r["toponym_standardized"]
                for r in lees_csv(os.path.join(map_, "das_place.csv"))}
    namen = defaultdict(set)          # shipID -> naamvarianten
    for r in lees_csv(os.path.join(map_, "das_shipNameVariant.csv")):
        namen[r["shipID"]].add(r["shipNameVariant"])
    reizen = defaultdict(list)
    for r in lees_csv(os.path.join(map_, "das_voyage.csv")):
        reizen[r["shipID"]].append(r)
    das = {}
    for sid, s in schepen.items():
        rz = sorted(reizen.get(sid, []), key=lambda r: r["voyDepartureEDTF"] or "9999")
        jaren = [j for r in rz for j in (jaar(r["voyDepartureEDTF"]), jaar(r["voyArrivalDateEDTF"])) if j]
        laatste = rz[-1] if rz else None
        das[sid] = {
            "id": sid,
            "namen": sorted(namen.get(sid, [])),
            "bouwjaar": jaar(s.get("voyBuiltY")),
            "eerste": min(jaren) if jaren else None,
            "laatste_vertrek": jaar(laatste["voyDepartureEDTF"]) if laatste else None,
            "laatste_jaar": max(jaren) if jaren else None,
            "laatste_reis": laatste["voyNumberDAS"] if laatste else "",
            "laatste_van": plaatsen.get(laatste["voyDeparturePlaceID"], "") if laatste else "",
            "laatste_naar": plaatsen.get(laatste["voyArrivalPlaceID"], "") if laatste else "",
            "laatste_aangekomen": bool(laatste and laatste["voyArrivalDateEDTF"]),
            "bijzonderheden": (laatste["voyParticulars"] or "") if laatste else "",
            "aantal_reizen": len(rz),
            "teksten": [r["voyParticulars"] for r in rz if r["voyParticulars"]],
        }
    return das


def laad_mass(map_):
    recs = []
    for pad in glob.glob(os.path.join(map_, "*.json")):
        with open(pad, encoding="utf-8") as f:
            r = json.load(f)
        if r.get("deleted_on"):
            continue
        recs.append(r)
    return recs


def beoordeel(m_van, m_tot, s):
    """Geeft (zekerheid, toelichting) voor een MaSS-zinkperiode tegen een DAS-schip."""
    if m_van is None:
        return "laag", "MaSS heeft geen zinkjaar"
    start = s["bouwjaar"] or s["eerste"]
    lv, lj = s["laatste_vertrek"], s["laatste_jaar"]
    if lv is None:
        return "laag", "DAS heeft geen gedateerde reis"
    # Op de laatste reis: vanaf het vertrek tot een jaar na het laatst bekende jaar.
    if m_tot >= lv and m_van <= lj + 1:
        return "hoog", "zinkjaar valt op de laatste reis"
    if m_tot - m_van <= 5 and verlieszin(s["teksten"], s["namen"], m_van, m_tot):
        if lv > m_tot + 1:
            return "middel", "DAS-tekst noemt het verlies, maar het schip vertrekt daarna nog op reis"
        return "hoog", "DAS-tekst noemt het verlies in het zinkjaar"
    if start is not None and m_tot >= start and m_van <= lj + 3:
        return "middel", "zinkjaar valt binnen de vaartijd, niet op de laatste reis"
    if m_van > lj:
        return "laag", f"zinkjaar {m_van - lj} jaar na de laatste reis"
    return "laag", "zinkjaar voor de vaartijd van het schip"


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--mass", default=r"C:\AI\projects\mass-linked-data\data\records\nl")
    ap.add_argument("--das", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "das"))
    ap.add_argument("--uit", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "koppeling_mass_das.csv"))
    a = ap.parse_args()

    das = laad_das(a.das)
    op_naam = defaultdict(set)
    for sid, s in das.items():
        for n in s["namen"]:
            if norm(n):
                op_naam[norm(n)].add(sid)

    mass = laad_mass(a.mass)
    rijen, per_record = [], defaultdict(list)
    for r in mass:
        m_van = jaar(r.get("lastyear"))
        m_tot = jaar(r.get("lastyearend")) or m_van
        # Alleen de tijd van de voorcompagnieen en de VOC (1595-1800), of zonder jaar.
        if m_van is not None and not (m_tot >= 1595 and m_van <= 1800):
            continue
        for sid in sorted(op_naam.get(norm(r.get("name") or ""), ())):
            s = das[sid]
            zekerheid, toelichting = beoordeel(m_van, m_tot, s)
            rij = {
                "mass_uri": MASS + str(r["id"]),
                "mass_naam": r.get("name") or "",
                "mass_zinkjaar": r.get("lastyear") or "",
                "mass_locatie": r.get("location") or "",
                "das_schip": GLOBALISE + sid,
                "das_namen": " | ".join(s["namen"]),
                "das_bouwjaar": s["bouwjaar"] or "",
                "das_eerste_jaar": s["eerste"] or "",
                "das_laatste_jaar": s["laatste_jaar"] or "",
                "das_aantal_reizen": s["aantal_reizen"],
                "das_laatste_reis": s["laatste_reis"],
                "das_laatste_route": f'{s["laatste_van"]} -> {s["laatste_naar"]}',
                "das_laatste_reis_aangekomen": "ja" if s["laatste_aangekomen"] else "nee",
                "methode": "naam+tekst" if toelichting.startswith("DAS-tekst") else "naam+jaar",
                "zekerheid": zekerheid,
                "toelichting": toelichting,
                "das_verlieszin": verlieszin(s["teksten"], s["namen"], m_van, m_tot)[:300]
                                  if m_van is not None and m_tot - m_van <= 5 else "",
                "das_bijzonderheden": s["bijzonderheden"][:300],
                "beoordeling": "",
            }
            rijen.append(rij)
            per_record[r["id"]].append(rij)

    # Meer schepen met 'hoog' voor dezelfde vindplaats: niet eenduidig, dus 'middel'.
    for rs in per_record.values():
        hoog = [x for x in rs if x["zekerheid"] == "hoog"]
        if len(hoog) > 1:
            for x in hoog:
                x["zekerheid"] = "middel"
                x["toelichting"] = f"{len(hoog)} schepen passen op naam en jaar"

    # Een schip vergaat een keer. Is een schip 'hoog' voor meer dan een vindplaats, dan blijft
    # alleen de vindplaats waarvan DAS het verlies noemt; de andere worden 'middel'.
    per_schip = defaultdict(list)
    for x in rijen:
        if x["zekerheid"] == "hoog":
            per_schip[x["das_schip"]].append(x)
    for xs in per_schip.values():
        if len(xs) > 1:
            met_zin = [x for x in xs if x["das_verlieszin"]]
            for x in xs:
                if x not in met_zin or len(met_zin) != 1:
                    x["zekerheid"] = "middel"
                    x["toelichting"] = "hetzelfde schip past ook op een andere vindplaats"

    # Een eerder ingevulde beoordeling blijft staan.
    if os.path.exists(a.uit):
        with open(a.uit, encoding="utf-8-sig", newline="") as f:
            oud = {(r["mass_uri"], r["das_schip"]): r.get("beoordeling", "") for r in csv.DictReader(f, delimiter=";")}
        for x in rijen:
            x["beoordeling"] = oud.get((x["mass_uri"], x["das_schip"]), "")

    volgorde = {"hoog": 0, "middel": 1, "laag": 2}
    rijen.sort(key=lambda x: (volgorde[x["zekerheid"]], x["mass_naam"]))
    with open(a.uit, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rijen[0].keys()), delimiter=";")
        w.writeheader()
        w.writerows(rijen)

    beste = defaultdict(int)
    for rs in per_record.values():
        beste[min((x["zekerheid"] for x in rs), key=volgorde.get)] += 1
    in_periode = sum(1 for r in mass if (jaar(r.get("lastyear")) or 0) and
                     (jaar(r.get("lastyearend")) or jaar(r.get("lastyear"))) >= 1595 and jaar(r.get("lastyear")) <= 1800)
    print(f"MaSS-records: {len(mass)}, waarvan zinkjaar 1595-1800: {in_periode}")
    print(f"DAS-schepen: {len(das)}, genormaliseerde namen: {len(op_naam)}")
    print(f"Kandidaatregels: {len(rijen)} voor {len(per_record)} MaSS-vindplaatsen")
    for z in ("hoog", "middel", "laag"):
        print(f"  beste zekerheid {z}: {beste[z]} vindplaatsen")
    print(f"Geschreven: {a.uit}")


if __name__ == "__main__":
    main()
