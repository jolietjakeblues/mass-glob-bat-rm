# Vergaan onderweg

Een ontwerp voor een erfgoedsite die scheepswrakken verbindt met wat andere bronnen over
hetzelfde schip weten. De site heeft twee ingangen:

- **Schepen met een reis.** 537 schepen van de VOC, gevolgd van de kade tot de zeebodem:
  de kamer en haar rijksmonumenten, de reizen, de lading, de opvarenden, het vergaan en de
  documenten uit het VOC-archief.
- **Wrakken zonder naam.** 237 wrakken in Nederland, met de opgravingsfoto's, het onderzoek
  aan dierlijke en plantaardige resten, de registratie in Archis en de status als rijksmonument.

Alle koppelingen zijn automatisch gemaakt en nog niet met de hand nagekeken. Dat staat ook
in de site zelf.

## Bekijken

De site is statisch: `site/index.html`, `site/about.html` en `site/data.js`.

```
python -m http.server 8765 --directory site
```

Open daarna `http://localhost:8765/`. De kaart en de lettertypen komen van een CDN, dus er
is een internetverbinding nodig.

## Bronnen

| Bron | Wat de site eruit haalt | Licentie |
|---|---|---|
| [Beeldbank](https://beeldbank.cultureelerfgoed.nl/) en bibliotheek, RCE | Foto's van de gebouwen van de kamers; boeken en artikelen per monument, wrak en schip | CC BY-SA; catalogus vrij |
| [Rijksmuseum](https://www.rijksmuseum.nl/nl/collectie) | Vondsten uit de wrakken van Hollandia, Witte Leeuw, Vliegend Hart en Batavia; prenten van de Woestduin | publiek domein, metadata CC0 |
| [Nationaal Archief](https://www.nationaalarchief.nl/onderzoeken/archief/4.VEL), verzameling Leupe | Kaart van de plek waar de Zeewijk verging (1727) | publiek domein |
| [MaSS](https://mass.cultureelerfgoed.nl/), Rijksdienst voor het Cultureel Erfgoed | Het wrak: plaats, jaar, verhaal, beeld | CC BY-SA 4.0 |
| [GLOBALISE](https://globalise.nl/), Huygens Instituut | Schip, trajecten, plaatsen, documenten uit het VOC-archief | CC BY 4.0, transcripties CC0 |
| [Dutch-Asiatic Shipping, verrijkte set](https://doi.org/10.34894/RJ7UEA) (Petram 2026) | Reizen, kamer, bouwjaar, de zin over het verlies | CC BY 4.0 |
| [Boekhouder-Generaal Batavia](https://bgb.huygens.knaw.nl/), Huygens Instituut | Lading per reis in de achttiende eeuw | niet vermeld |
| [Dutch Ships and Sailors](https://semanticweb.cs.vu.nl/dss/home), VU Amsterdam (VOC Opvarenden, Nationaal Archief) | Opvarenden van de laatste uitreis, vanaf ongeveer 1700 | niet vermeld |
| [Museum Batavialand](https://www.batavialand.nl/), via Collectie Nederland | Opgravingsfoto's van de maritieme rijkscollectie | CC BY-SA 3.0 |
| [BoneInfo](https://linkeddata.cultureelerfgoed.nl/archeozoologie/boneinfo) en [RADAR](https://linkeddata.cultureelerfgoed.nl/archeobotanie/radar) | Onderzoek aan dierlijke en plantaardige resten uit wrakken | zie de datasets |
| [Cultuurhistorische objecten](https://linkeddata.cultureelerfgoed.nl/rce/cho), RCE | Rijksmonumenten, en vondstlocaties, terreinen en complexen uit Archis | zie de dataset |
| [Objecten uit een koloniale context](https://linkeddata.cultureelerfgoed.nl/rce/colonialobjects), Rijkscollectie | Objecten uit de streken waar de schepen kwamen | CC BY-SA 4.0 |

Waar een bron geen licentie vermeldt, toont de site alleen een uittreksel of tellingen, met
een link naar de bron. De tekeningen van Batavialand (rechten voorbehouden) worden alleen geteld.

De MaSS-records en de koppeling met de beelden van Batavialand komen uit
[mass-linked-data](https://github.com/jolietjakeblues/mass-linked-data). De scripts verwachten
die map naast deze, op `C:\AI\projects\mass-linked-data`; het pad staat bovenin
`build_site_data.py` en `koppel_wrakken.py`.

## Opnieuw bouwen

De opgehaalde gegevens staan in `data/` en zitten niet in git. De zes tabellen van de
verrijkte DAS-set (`das_ship.csv`, `das_shipNameVariant.csv`, `das_voyage.csv`,
`das_place.csv`, `das_shipType.csv`, `das_chamber.csv`) zet je met de hand in `data/das/`;
download ze van DataverseNL via de DOI hierboven. De rest halen de scripts op. Alle
ophaalscripts bewaren wat ze al hebben, dus opnieuw draaien is goedkoop.

Nodig: Python 3 met `xlrd` (voor de Excel-export van de Boekhouder-Generaal).

| Stap | Script | Maakt |
|---|---|---|
| 1 | `koppel_mass_das.py` | `koppeling_mass_das.csv`: wrak ↔ schip |
| 2 | `fetch_globalise.py` | `data/globalise/`: schepen, reizen, plaatsen |
| 3 | `build_site_data.py` | een eerste `site/data.js` (de stappen 4 tot en met 6 lezen daaruit de schepen) |
| 4 | `fetch_brieven.py` | `data/brieven/`: documenten per schip (ongeveer een half uur) |
| 5 | `fetch_bgb.py` | `data/bgb/` en `model/reizen_bgb.csv`: lading per reis |
| 6 | `fetch_opvarenden.py` | `data/opvarenden/`: opvarenden per laatste uitreis |
| 7 | `fetch_koloniaal.py` | `data/koloniaal.json`: objecten per streek |
| 8 | `maak_rijksmonumenten.py` | `model/rijksmonumenten_voc.csv`: monumenten per kamer |
| 9 | `koppel_wrakken.py` | `model/wrakken_onderzoek.csv` en `model/wrakken_cho.csv` |
| 10 | `koppel_wrakmonumenten.py` | `model/wrakken_rijksmonument.csv` |
| 11 | `build_site_data.py` | de definitieve `site/data.js` |

## Wat er naast de pagina's staat

- `site/stand.js`: de aantallen voor de pagina 'Over deze site'; `build_site_data.py` schrijft dit bestand mee.
- `site/favicon.svg`, `site/apple-touch-icon.png` en `site/og.png`: pictogram en het beeld bij delen.
- `404.html` en `sitemap.xml` in de hoofdmap, voor GitHub Pages. De adressen daarin en in de
  `<head>` van de pagina's gaan uit van `https://jolietjakeblues.github.io/vergaan-onderweg/`.

## Nalopen

`python controleer.py` loopt de gebouwde `site/data.js` na: schepen die aan twee wrakken hangen,
reizen na het vergaan, dateringen die niet bij elkaar passen, en een steekproef van alle links.
Met `--alles` test het elke link. Het script verandert niets.

## Koppeltabellen beoordelen

Elke koppeling staat in een CSV met puntkomma's, met de kolommen `methode`, `zekerheid` en
`beoordeling`. De site toont alleen regels met zekerheid `hoog`. De kolom `beoordeling` gaat
voor: `ja` laat een regel altijd meedoen, `nee` nooit. Je invulling blijft bewaard als je een
script opnieuw draait. Draai daarna `build_site_data.py`.

| Tabel | Koppelt | Hoog betekent |
|---|---|---|
| `koppeling_mass_das.csv` | wrak ↔ VOC-schip | naam gelijk, en het zinkjaar valt op de laatste reis of DAS noemt het verlies |
| `model/reizen_bgb.csv` | reis met lading ↔ schip | de Boekhouder-Generaal noemt zelf een DAS-reis van dit schip |
| `model/rijksmonumenten_voc.csv` | rijksmonument ↔ kamer | met de hand gekozen; `nee` haalt er een weg |
| `model/wrakken_onderzoek.csv` | BoneInfo en RADAR ↔ wrak | naam of kavelcode gelijk, binnen 5 km |
| `model/wrakken_cho.csv` | Archis ↔ wrak | de kavelcode komt bij één wrak voor |
| `model/wrakken_rijksmonument.csv` | rijksmonument ↔ wrak | het wrak ligt in het terrein, of de omschrijving noemt het |

## Wat je moet weten

- Geen enkele koppeling is met de hand nagekeken.
- De lijn op de kaart is een schematische zeeweg tussen de plaatsen die de bronnen noemen,
  niet de gevaren koers. IJsselmeer en Markermeer zijn grof met de hand ingetekend.
- De documenten uit het VOC-archief zijn gezocht op scheepsnaam binnen de vaarjaren. Een ander
  schip met dezelfde naam komt mee. De transcripties zijn door een computer gemaakt.
- Lading en opvarenden bestaan alleen voor de achttiende eeuw. Vroege schepen, zoals de
  Batavia, hebben die blokken niet.
- De opvarenden zijn de mensen die aanmonsterden voor de laatste uitreis. Niet iedereen was
  nog aan boord toen het schip verging.
- De objecten uit de Rijkscollectie zijn niet met deze schepen vervoerd; ze komen uit dezelfde streek.
- Van de kamer Rotterdam staat geen gebouw meer overeind (Oost-Indisch Huis verwoest in 1940); de zin
  daarover staat in `model/kamers_toelichting.csv`. Het zeemagazijn in Delfshaven hoort bij de kamer Delft.
- De VOC was een koloniale onderneming. De schepen vervoerden ook soldaten, tot slaaf gemaakte
  mensen en geroofde goederen, en de bronnen zijn vanuit de Compagnie geschreven.

## Museum, kaart en literatuur

`fetch_verrijking.py` haalt vier aanvullingen op en bewaart de antwoorden in `data/verrijking/`.
Alles wordt alleen gekoppeld als het zeker is:

- **Beeldbank RCE**: foto's die de Beeldbank zelf aan het rijksmonumentnummer hangt, en voor de
  verdwenen Oost-Indische Huizen van Rotterdam en Middelburg foto's waarvan titel en plaats kloppen.
- **Rijksmuseum**: de vaste lijst in `model/rijksmuseum_wrakken.csv`. Per object moet de titel het
  schip noemen, de datering voor het vergaan liggen en het beeld publiek domein zijn.
- **Bibliotheek RCE**: `model/literatuur.csv`, met `zekerheid` en `beoordeling`. Hoog is: het
  monumentnummer staat in de catalogus, de titel noemt het wrak bij naam of code, of de titel noemt
  het VOC-schip met het jaar van vergaan (zonder jaar alleen als er geen naamgenoot is). De rest
  staat op middel en komt niet op de site.
- **Leupe, Nationaal Archief**: kaarten waarvan de titel "het schip X" noemt met het jaar van vergaan.

Wikidata en Wikimedia Commons worden niet gebruikt.

## Oorzaak, rampen, oorlogen, vloten en route

`build_site_data.py` leidt dit af; niets ervan staat zo in een bron bij het schip, en de site zegt dat.

- **Oorzaak**: trefwoorden in de verlieszin van DAS. Tabel `model/oorzaak_vergaan.csv` met het trefwoord
  en `beoordeling` (nee haalt de oorzaak weg).
- **Samen vergaan**: schepen die volgens MaSS binnen zeven dagen en ongeveer 150 km van elkaar vergingen.
- **Oorlogen**: `model/oorlogen.csv`, als banden in de grafiek. De jaartallen hebben nog geen bronvermelding.
- **Uitvaartvloot**: `model/uitvaartvloten.csv`, uit de vertrekmaand van de laatste uitreis
  (Bruijn, Gaastra en Schöffer, Dutch-Asiatic Shipping I, p. 62).
- **Reisduur**: uit de data van vertrek, Kaap en aankomst in DAS, met de mediaan van alle reizen ernaast.
- **Route**: een geschetste stippellijn met het wagenspoor en de Brouwerroute (idem, p. 65-70).
