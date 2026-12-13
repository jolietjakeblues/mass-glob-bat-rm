#!/usr/bin/env python3
"""Koppelt MaSS-vindplaatsen aan onderzoek en registratie van wrakken in Nederland.

Bronnen (alle drie via de zoekindexen op de Linked Data Voorziening van de RCE):
  BoneInfo   archeozoologie/boneinfo-elastic, service Boneinfo   (dierlijke resten)
  RADAR      archeobotanie/radar-elastic, service Radar          (plantenresten)
  CHO        rce/erfgoed, service Erfgoed-ceo                    (Archis: vondstlocaties,
             terreinen en complexen; zonder coordinaten)

Uitvoer:
  model/wrakken_onderzoek.csv   BoneInfo/RADAR -> MaSS, op naam of kavelcode en afstand
  model/wrakken_cho.csv         CHO -> MaSS, op naam of kavelcode in de tekst
De ruwe antwoorden staan in data/onderzoek/. De kolom `beoordeling` gaat voor
(`ja` telt altijd mee, `nee` nooit) en blijft bij opnieuw draaien bewaard.
"""
import csv
import glob
import json
import math
import os
import re
import unicodedata
import urllib.request
from collections import defaultdict

LDV = "https://api.linkeddata.cultureelerfgoed.nl/datasets/"
HIER = os.path.dirname(os.path.abspath(__file__))
MASS_MAP = r"C:\AI\projects\mass-linked-data\data\records\nl"
RUW = os.path.join(HIER, "data", "onderzoek")
P = "https://linkeddata cultureelerfgoed nl/def/ceo-elastic#"


def zoek(dienst, body, naam):
    """Voert een zoekvraag uit en bewaart het antwoord; leest het de volgende keer uit de map."""
    pad = os.path.join(RUW, naam + ".json")
    if os.path.exists(pad):
        with open(pad, encoding="utf-8") as f:
            return json.load(f)
    req = urllib.request.Request(LDV + dienst + "/_search", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        hits = json.load(r)["hits"]["hits"]
    docs = []
    for h in hits:
        d = {k.rsplit("#", 1)[-1].rsplit("/", 1)[-1]: v for k, v in h["_source"].items()}
        d["uri"] = h["_id"]
        docs.append(d)
    os.makedirs(RUW, exist_ok=True)
    with open(pad, "w", encoding="utf-8") as f:
        json.dump(docs, f, ensure_ascii=False)
    return docs


def plat(t):
    """Hoofdletters, geen accenten of leestekens, en 'M 65' wordt 'M65'."""
    t = unicodedata.normalize("NFKD", t or "")
    t = "".join(c for c in t if not unicodedata.combining(c)).upper()
    t = re.sub(r"[^A-Z0-9]+", " ", t)
    t = re.sub(r"\b([A-Z]{1,3}) (\d{1,4}[A-Z]?)\b", r"\1\2", t)
    return " " + re.sub(r"\s+", " ", t).strip() + " "


CODE = re.compile(r"^[A-Z]{1,3}\d{1,4}[A-Z]?$")
GEEN_CODE = re.compile(r"^(NR|NO|NUM)\d")       # 'nr. 5' is een volgnummer, geen kavel
POLDERPLAATS = {"LELYSTAD", "ALMERE", "ALMERE-BUITEN", "ALMERE-HAVEN", "ALMERE-STAD", "ZEEWOLDE", "DRONTEN", "SWIFTERBANT",
                "BIDDINGHUIZEN", "EMMELOORD", "ESPEL", "CREIL", "BANT", "RUTTEN", "NAGELE", "URK", "ENS", "MARKNESSE",
                "LUTTELGEEST", "KRAGGENBURG", "TOLLEBEEK"}
WATER = {"NOORDZEE", "WADDENZEE", "WESTERSCHELDE", "OOSTERSCHELDE", "IJSSELMEER", "MARKERMEER"}


def in_polder(pos):
    return bool(pos) and 52.25 < pos[0] < 52.86 and 5.15 < pos[1] < 6.0


def plaats_klopt(pos, plaats):
    """Een wrak in de polder hoort niet bij een melding op zee, en omgekeerd."""
    p = (plaats or "").upper().strip()
    if p in WATER and in_polder(pos):
        return False
    if p in POLDERPLAATS and not in_polder(pos):
        return False
    return True
ALGEMEEN = {"WRAK", "SCHEEPSWRAK", "SCHIP", "NOORD", "ZUID", "OOST", "WEST", "NOORDZEE", "WADDENZEE", "ONBEKEND"}


def sleutels(naam):
    """Geeft (codes, kavels, frase) waarmee een MaSS-naam in andere teksten te vinden is."""
    p = plat(naam).split()
    codes = {w for w in p if CODE.match(w) and not GEEN_CODE.match(w)}
    # Poldercodes in MaSS beginnen met de sectie (N, O, Z): OM65 is kavel M65.
    kavels = {c[1:] for c in codes if re.match(r"^[NOZ][A-Z]{1,2}\d", c)}
    kern = plat(re.sub(r"\(.*?\)", " ", naam)).strip()
    woorden = [w for w in kern.split() if w not in ALGEMEEN]
    frase = kern if (len(woorden) >= 2 or (len(woorden) == 1 and len(woorden[0]) >= 8)) and not CODE.match(kern) else ""
    return codes, kavels, frase


def km(a, b):
    dlat = (a[0] - b[0]) * 111.2
    dlon = (a[1] - b[1]) * 111.2 * math.cos(math.radians((a[0] + b[0]) / 2))
    return math.hypot(dlat, dlon)


def punt(doc):
    m = re.search(r"Point ?\((-?[\d.]+) (-?[\d.]+)\)", " ".join(doc.get("asWKT") or []), re.I)
    return (float(m.group(2)), float(m.group(1))) if m else None


def bewaard(pad, sleutel):
    if not os.path.exists(pad):
        return {}
    with open(pad, encoding="utf-8-sig", newline="") as f:
        return {tuple(r[k] for k in sleutel): r.get("beoordeling", "") for r in csv.DictReader(f, delimiter=";")}


def schrijf(pad, rijen, velden):
    os.makedirs(os.path.dirname(pad), exist_ok=True)
    with open(pad, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=velden, delimiter=";")
        w.writeheader()
        w.writerows(rijen)


def twijfel(m, tekst, plaats):
    """Reden om een treffer op kavelcode niet te vertrouwen, of ''."""
    if not plaats_klopt(m["pos"], plaats):
        return "plaats past niet bij de ligging in MaSS"
    w = re.search(r" WERKNAAM ([A-Z]{1,3}\d{1,4}[A-Z]?) ", tekst)
    if w and w.group(1) not in m["codes"]:
        return "de werknaam van de melding is een ander wrak"
    # 'NK47-I' is een ander wrak dan 'NK47-II': het volgnummer moet ook kloppen.
    volg = re.search(r"-(I{1,3}|IV|V)\s*$", m["naam"].upper())
    if volg:
        for c in m["codes"]:
            na = re.findall(rf" {c} (I{{1,3}}|IV|V) ", tekst)
            if na and volg.group(1) not in na:
                return "de melding gaat over een ander volgnummer op dezelfde kavel"
    return ""


def main():
    mass = []
    for pad in glob.glob(os.path.join(MASS_MAP, "*.json")):
        with open(pad, encoding="utf-8") as f:
            m = json.load(f)
        if m.get("deleted_on"):
            continue
        try:
            pos = (float(m["lat"]), float(m["lon"]))
        except (TypeError, ValueError):
            pos = None
        naam = re.sub(r"\s*\(\+?\d{4}\)\s*$", "", m.get("name") or "")
        codes, kavels, frase = sleutels(naam)
        mass.append({"id": m["id"], "naam": naam, "pos": pos, "codes": codes, "kavels": kavels, "frase": frase,
                     "nl": 50.5 < (pos[0] if pos else 0) < 54.5 and 2.5 < (pos[1] if pos else 0) < 7.5})
    nl = [m for m in mass if m["nl"]]
    print(len(mass), "MaSS-vindplaatsen, waarvan in en om Nederland:", len(nl))

    # ---------- BoneInfo en RADAR ----------
    bone = zoek("archeozoologie/boneinfo-elastic/services/Boneinfo", {"size": 200, "query": {"query_string": {
        "query": "complextype:Scheepvaart OR scheepswrak OR wrak OR scheepsinventaris"}}}, "boneinfo")
    radar = zoek("archeobotanie/radar-elastic/services/Radar", {"size": 200, "query": {"query_string": {
        "query": "scheepswrak OR scheepslading OR wrak"}}}, "radar")
    rijen = []
    for bron, docs in (("BoneInfo", bone), ("RADAR", radar)):
        for d in docs:
            soort = " ".join(d.get("complextype") or [])
            tekst = plat(" ".join((d.get("locatienaam") or []) + (d.get("plaats") or [])))
            lang = plat(" ".join((d.get("locatienaam") or []) + (d.get("omschrijving") or []) + (d.get("titel") or [])))
            if not re.search("scheep|schip|wrak", soort + " " + lang, re.I):
                continue
            pos = punt(d)
            beste = None
            for m in nl:
                afst = km(pos, m["pos"]) if pos and m["pos"] else None
                hoe = ""
                if any(f" {c} " in lang for c in m["codes"]):
                    hoe = "code"
                elif m["frase"] and f" {m['frase']} " in lang:
                    hoe = "naam"
                elif any(f" {k} " in tekst for k in m["kavels"]) and afst is not None and afst < 5:
                    hoe = "kavel+afstand"
                if not hoe:
                    continue
                if afst is not None and afst > 15:
                    continue                      # zelfde naam, andere plek
                rang = ({"code": 0, "naam": 1, "kavel+afstand": 2}[hoe], afst if afst is not None else 99)
                if beste is None or rang < beste[0]:
                    beste = (rang, m, hoe, afst)
            rij = {"bron": bron, "uri": d["uri"], "locatienaam": " ".join(d.get("locatienaam") or []),
                   "plaats": " ".join(d.get("plaats") or []), "complextype": soort,
                   "jaren": f"{(d.get('beginjaar') or [''])[0]}-{(d.get('eindjaar') or [''])[0]}",
                   "waarnemingsnummer": " ".join(d.get("waarnemingsnummer") or []),
                   "mass_uri": "", "mass_naam": "", "methode": "", "afstand_km": "", "zekerheid": "", "beoordeling": ""}
            if beste:
                _, m, hoe, afst = beste
                rij.update({"mass_uri": "https://mass.cultureelerfgoed.nl/id/" + m["id"], "mass_naam": m["naam"],
                            "methode": hoe, "afstand_km": "" if afst is None else round(afst, 1),
                            "zekerheid": "hoog" if afst is not None and afst < 5 else "middel"})
            rijen.append(rij)
    pad = os.path.join(HIER, "model", "wrakken_onderzoek.csv")
    oud = bewaard(pad, ("uri",))
    for r in rijen:
        r["beoordeling"] = oud.get((r["uri"],), "")
    rijen.sort(key=lambda r: (r["zekerheid"] == "", r["bron"], r["locatienaam"]))
    schrijf(pad, rijen, list(rijen[0].keys()))
    print("onderzoek:", len(rijen), "documenten over wrakken; gekoppeld:", sum(1 for r in rijen if r["mass_uri"]))

    # ---------- CHO-archeologie ----------
    velden = [P + v for v in ("klasse", "omschrijving", "overigeOmschrijving", "locatienaam", "type", "typegroep",
                              "archis2Waarnemingsnummer", "archis2Monumentnummer", "archis2Complexnummer",
                              "beginjaar", "eindjaar", "beginperiode", "eindperiode", "gemeente", "woonplaatsnaam",
                              "archeologischeWaardering", "bevatObject", "ligtInObject")]
    cho = zoek("rce/erfgoed/services/Erfgoed-ceo", {"size": 6000, "_source": velden, "query": {"bool": {
        "must": [{"query_string": {"query": "scheepvaart OR scheepswrak OR vaartuig OR wrak", "fields": [
            P + "typegroep", P + "type", P + "omschrijving", P + "overigeOmschrijving", P + "locatienaam"]}}],
        "must_not": [{"exists": {"field": P + "rijksmonumentnummer"}}]}}}, "cho")
    per_code, per_frase = defaultdict(list), defaultdict(list)
    for m in nl:
        for c in m["codes"]:
            per_code[c].append(m)
        if m["frase"]:
            per_frase[m["frase"]].append(m)
    rijen = []
    for d in cho:
        klasse = (d.get("klasse") or [""])[0].rsplit("#", 1)[-1]
        if klasse not in ("Vondstlocatie", "ArcheologischTerrein", "ArcheologischComplex"):
            continue
        ruw = " ".join((d.get("omschrijving") or []) + (d.get("overigeOmschrijving") or []) + (d.get("locatienaam") or []))
        tekst = plat(ruw)
        gevonden = {}
        for w in set(tekst.split()):
            for m in per_code.get(w, []):
                gevonden[m["id"]] = (m, "code")
        for frase, ms in per_frase.items():
            if f" {frase} " in tekst:
                for m in ms:
                    gevonden.setdefault(m["id"], (m, "naam"))
        for m, hoe in gevonden.values():
            rijen.append({"cho_uri": d["uri"], "klasse": klasse, "tekst": re.sub(r"\s+", " ", ruw)[:160],
                          "type": "; ".join(d.get("type") or []),
                          "jaren": f"{(d.get('beginjaar') or [''])[0]}-{(d.get('eindjaar') or [''])[0]}",
                          "archis": " ".join((d.get("archis2Waarnemingsnummer") or []) + (d.get("archis2Monumentnummer") or [])
                                             + (d.get("archis2Complexnummer") or [])),
                          "plaats": " ".join(d.get("woonplaatsnaam") or d.get("gemeente") or []),
                          "mass_uri": "https://mass.cultureelerfgoed.nl/id/" + m["id"], "mass_naam": m["naam"],
                          "methode": hoe, "zekerheid": "", "beoordeling": "",
                          "_twijfel": twijfel(m, tekst, " ".join(d.get("woonplaatsnaam") or d.get("gemeente") or []))})
    # (zie twijfel() hieronder voor de redenen om een codetreffer toch niet te vertrouwen)
    # Eenduidig = hoog; past een CHO-object op meer vindplaatsen, of is alleen de naam gelijk, dan middel.
    per_cho = defaultdict(int)
    for r in rijen:
        per_cho[r["cho_uri"]] += 1
    for r in rijen:
        reden = r.pop("_twijfel")
        r["zekerheid"] = "hoog" if r["methode"] == "code" and per_cho[r["cho_uri"]] == 1 and not reden else "middel"
        r["toelichting"] = reden
    pad = os.path.join(HIER, "model", "wrakken_cho.csv")
    oud = bewaard(pad, ("cho_uri", "mass_uri"))
    for r in rijen:
        r["beoordeling"] = oud.get((r["cho_uri"], r["mass_uri"]), "")
    rijen.sort(key=lambda r: (r["zekerheid"], r["mass_naam"], r["klasse"]))
    kolommen = [k for k in rijen[0] if k != "beoordeling"] + ["beoordeling"]
    schrijf(pad, rijen, kolommen)
    print("CHO:", len(cho), "objecten opgehaald;", len(rijen), "koppelingen voor",
          len({r["mass_uri"] for r in rijen}), "vindplaatsen; hoog:",
          len({r["mass_uri"] for r in rijen if r["zekerheid"] == "hoog"}))


if __name__ == "__main__":
    main()
