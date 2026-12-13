#!/usr/bin/env python3
"""Zoekt rijksmonumenten die een scheepswrak beschermen en koppelt ze aan MaSS.

Bron: de zoekindex van de CHO-data (rce/erfgoed, service Erfgoed-ceo). Een monument telt
mee als de omschrijving of de naam een wrak noemt. De koppeling met MaSS gaat op afstand
tussen de vindplaats en het monumentterrein, en op naam.

Uitvoer: model/wrakken_rijksmonument.csv. Zekerheid: hoog = vindplaats binnen het terrein
(of binnen 50 m van het midden) of de naam is gelijk en de afstand is kleiner dan 5 km;
middel = binnen 1,5 km. De kolom `soort` scheidt het monument dat zelf een wrak is van een terrein
waarin een wrak ligt; de site toont beide en zegt welke het is. De kolom `beoordeling` gaat voor en blijft bewaard.
"""
import csv
import os
import re

from koppel_wrakken import HIER, MASS_MAP, P, bewaard, km, plat, schrijf, zoek

WRAK = re.compile(r"wrak|koopvaarder|scheepsrest", re.I)


def main():
    import glob
    import json
    docs = zoek("rce/erfgoed/services/Erfgoed-ceo", {"size": 300, "query": {"bool": {
        "must": [{"exists": {"field": P + "rijksmonumentnummer"}},
                 {"query_string": {"query": "scheepswrak OR wrak OR wrakken OR scheepswrakken OR koopvaarder OR scheepsresten",
                                   "fields": [P + "omschrijving", P + "naam", P + "locatienaam"]}}]}}}, "wrakmonumenten")
    mass = []
    for pad in glob.glob(os.path.join(MASS_MAP, "*.json")):
        with open(pad, encoding="utf-8") as f:
            m = json.load(f)
        try:
            pos = (float(m["lat"]), float(m["lon"]))
        except (TypeError, ValueError):
            continue
        if m.get("deleted_on") or not (50.5 < pos[0] < 54.5 and 2.5 < pos[1] < 7.5):
            continue
        mass.append((m["id"], re.sub(r"\s*\(\+?\d{4}\)\s*$", "", m.get("name") or ""), pos))

    rijen = []
    for d in docs:
        tekst = re.sub(r"\s+", " ", " ".join(d.get("omschrijving") or []))
        naam = (d.get("naam") or [""])[0]
        if not WRAK.search(tekst[:400] + " " + naam) or "rijksmonument" not in (d.get("juridischeStatus") or []):
            continue
        paren = [(float(b), float(a)) for a, b in re.findall(r"(-?\d+\.\d+) (-?\d+\.\d+)", " ".join(d.get("asWKT") or []))]
        if not paren:
            continue
        midden = (sum(p[0] for p in paren) / len(paren), sum(p[1] for p in paren) / len(paren))
        straal = max(km(midden, p) for p in paren)
        nr = d["rijksmonumentnummer"][0]
        basis = {"rijksmonumentnummer": nr, "soort": "wrak" if naam.lower().startswith("scheepswrak") else "terrein met wrak",
                 "naam": naam, "plaats": (d.get("woonplaatsnaam") or d.get("gemeente") or [""])[0],
                 "omschrijving": tekst[:200], "lat": round(midden[0], 5), "lon": round(midden[1], 5),
                 "straal_km": round(straal, 2)}
        kern = plat(re.sub(r"scheepswrak", "", naam, flags=re.I)).strip()
        gevonden = False
        for mid, mnaam, pos in mass:
            afst = km(midden, pos)
            zelfde_naam = bool(kern) and kern == plat(mnaam).strip()
            genoemd = f" {plat(mnaam).strip()} " in plat(tekst)
            # Een groot terrein (De Meern) bevat meer dan wrakken: daar telt alleen het wrak dat de tekst noemt.
            if (afst <= max(straal, 0.05) and straal <= 1) or genoemd or (zelfde_naam and afst < 5):
                zekerheid = "hoog"
            elif afst <= 1.5:
                zekerheid = "middel"
            else:
                continue
            gevonden = True
            rijen.append({**basis, "mass_uri": "https://mass.cultureelerfgoed.nl/id/" + mid, "mass_naam": mnaam,
                          "afstand_km": round(afst, 2), "methode": "naam+afstand" if zelfde_naam or genoemd else "afstand",
                          "zekerheid": zekerheid, "beoordeling": ""})
        if not gevonden:
            rijen.append({**basis, "mass_uri": "", "mass_naam": "", "afstand_km": "", "methode": "", "zekerheid": "", "beoordeling": ""})
    pad = os.path.join(HIER, "model", "wrakken_rijksmonument.csv")
    oud = bewaard(pad, ("rijksmonumentnummer", "mass_uri"))
    for r in rijen:
        r["beoordeling"] = oud.get((r["rijksmonumentnummer"], r["mass_uri"]), "")
    rijen.sort(key=lambda r: (r["zekerheid"] or "z", r["rijksmonumentnummer"], r["afstand_km"] or 0))
    schrijf(pad, rijen, list(rijen[0].keys()))
    print(len({r["rijksmonumentnummer"] for r in rijen}), "monumenten met een wrak;",
          len({r["rijksmonumentnummer"] for r in rijen if r["zekerheid"] == "hoog"}), "eenduidig aan MaSS gekoppeld")
    for r in rijen:
        print(r["rijksmonumentnummer"], "|", r["naam"] or r["omschrijving"][:60], "|", r["plaats"], "|", r["straal_km"],
              "->", r["mass_naam"], r["afstand_km"], r["zekerheid"])


if __name__ == "__main__":
    main()
