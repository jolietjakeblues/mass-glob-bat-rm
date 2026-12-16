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

De site is statisch: `site/index.html`, `site/about.html`, `site/data.js` en `site/opvarenden.js`.

```
python -m http.server 8765 --directory site
```

Open daarna `http://localhost:8765/`. De kaart en de lettertypen komen van een CDN, dus er
is een internetverbinding nodig.

## Gebruiken

- **Ingang kiezen.** Bovenaan wissel je tussen "Schepen met een reis" en "Wrakken zonder naam".
- **Zoeken.** Typ een scheepsnaam, of in de ingang met schepen de naam van een opvarende. Bij
  een scheepsnaam ga je naar het schip. Anders krijg je een lijst met schepen en opvarenden;
  een klik op een persoon opent het schip met die persoon aangewezen in de namenlijst.
- **Kaart en grafiek.** Een klik op een stip kiest dat schip of wrak. Met "Eerder" en "Later"
  blader je op jaar. De knoppen + en − zoomen; op een telefoon schuif je de kaart met twee vingers.
- **Lezen.** De tekst volgt het schip: aan de wal, onderweg, aan boord, vergaan, in de brieven.
  Lange lijsten (alle namen, literatuur, de voorgeschreven route) klappen uit.
- **Delen.** Het adres in de adresbalk wijst naar het gekozen schip of wrak.
- **Bronnen.** "Over de bronnen" toont alle bronnen met hun licentie; "Over deze site" legt uit
  wat je ziet en wat je erover moet weten.

## Bronnen

| Bron | Wat de site eruit haalt | Licentie |
|---|---|---|
| [Beeldbank](https://beeldbank.cultureelerfgoed.nl/) en bibliotheek, RCE | Foto's van de gebouwen van de kamers; boeken en artikelen per monument, wrak en schip | CC BY-SA; catalogus vrij |
| [Rijksmuseum](https://www.rijksmuseum.nl/nl/collectie) | Vondsten uit de wrakken van Hollandia, Witte Leeuw, Vliegend Hart en Batavia; prenten van de Woestduin | publiek domein, metadata CC0 |
| [Nationaal Archief](https://www.nationaalarchief.nl/onderzoeken/archief/4.VEL), verzameling Leupe | Kaart van de plek waar de Zeewijk verging (1727) | publiek domein |
| [MaSS](https://mass.cultureelerfgoed.nl/), Rijksdienst voor het Cultureel Erfgoed | Het wrak: plaats, jaar, verhaal, beeld | CC BY-SA 4.0 |
| [GLOBALISE](https://globalise.nl/), Huygens Instituut | Schip, trajecten, plaatsen, documenten uit het VOC-archief | CC BY 4.0, transcripties CC0 |
| [Dutch-Asiatic Shipping, verrijkte set](https://doi.org/10.34894/RJ7UEA) (Petram 2026) | Reizen, kamer, bouwjaar, de zin over het verlies | CC BY 4.0 |
| [Dutch-Asiatic Shipping, deel I](https://resources.huygens.knaw.nl/retroapp/service_das/GS165/html/das_gs165_062.html) (Bruijn, Gaastra en Schöffer 1987) | Uitvaartvloten, het wagenspoor en de Brouwerroute | geciteerd |
| [Boekhouder-Generaal Batavia](https://bgb.huygens.knaw.nl/), Huygens Instituut | Lading per reis in de achttiende eeuw | niet vermeld |
| [Dutch Ships and Sailors](https://semanticweb.cs.vu.nl/dss/home), VU Amsterdam (VOC Opvarenden, Nationaal Archief) | Opvarenden van de laatste uitreis, vanaf ongeveer 1700, met naam | CC0, [bij DANS](https://doi.org/10.17026/DANS-Z57-KFKQ) |
| Lijst begravenen Hollandsche begraafplaats Nagasaki, ter beschikking gesteld door Leon Bok ([Dodenakkers](https://www.dodenakkers.nl/)) | Opvarenden die in Japan stierven, bij het schip waarop ze voeren | met toestemming, met bronvermelding |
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
| 11 | `fetch_verrijking.py` | `data/verrijking/` en `model/literatuur.csv`: foto's, museum, literatuur, kaart |
| 12 | `koppel_nagasaki.py` | `model/nagasaki_begravenen.csv`: begravenen in Nagasaki per schip (vraagt om `openpyxl` en de lijst in `data/opvarenden/`) |
| 13 | `build_site_data.py` | de definitieve `site/data.js`, `site/opvarenden.js` en `site/stand.js` |

## Wat er naast de pagina's staat

- `site/opvarenden.js`: de namen van de opvarenden per reis; `build_site_data.py` schrijft dit
  bestand mee. Het laadt pas als iemand een namenlijst opent of op een naam zoekt.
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
| `model/literatuur.csv` | boek of artikel ↔ monument, wrak of schip | de titel of de catalogus noemt het zelf |
| `model/rijksmuseum_wrakken.csv` | Rijksmuseum ↔ wrak | vaste lijst van vijf schepen, met de hand gekozen |
| `model/oorzaak_vergaan.csv` | oorzaak ↔ schip | een trefwoord in de verlieszin; `nee` haalt de oorzaak weg |

Drie tabellen zijn geen koppeling maar een lijst die je kunt aanpassen: `model/oorlogen.csv`
(de grijze banden in de grafiek), `model/uitvaartvloten.csv` (de maanden per vloot) en
`model/kamers_toelichting.csv` (de zin bij een kamer zonder bewaard gebouw).

## Wat je moet weten

- Geen enkele koppeling is met de hand nagekeken.
- De lijn op de kaart is een schematische zeeweg tussen de plaatsen die de bronnen noemen,
  niet de gevaren koers. IJsselmeer en Markermeer zijn grof met de hand ingetekend.
- De documenten uit het VOC-archief zijn gezocht op scheepsnaam binnen de vaarjaren. Een ander
  schip met dezelfde naam komt mee. De transcripties zijn door een computer gemaakt.
- Lading en opvarenden bestaan alleen voor de achttiende eeuw. Vroege schepen, zoals de
  Batavia, hebben die blokken niet.
- De namen van de opvarenden (45.688 op 179 schepen) staan in `site/opvarenden.js`. Dat bestand
  laadt pas als iemand een namenlijst opent of op een naam zoekt. De spelling is die van het
  soldijboek; varianten zijn niet gelijkgetrokken.
- De begravenen in Nagasaki (96 op 35 schepen) zijn gekoppeld op scheepsnaam en jaar: alleen als
  er in dat jaar één VOC-schip met die naam voer en dat schip later verging. De lijst zelf telt
  790 begravenen; wie op een schip voer dat niet verging, staat niet op de site. Elf namen
  staan met hetzelfde sterfjaar ook in het soldijboek van het schip (de uitreis voor het
  overlijden; `koppel_nagasaki.py --haal` haalt die op); de maand verschilt soms. De meeste
  anderen kwamen op een ander schip naar Azië en staan dus in een ander soldijboek.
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

## Dank

Deze site bestaat dankzij het werk van anderen. Dank aan:

- **Victor de Boer** (Vrije Universiteit Amsterdam) en de makers van
  [Dutch Ships and Sailors](https://doi.org/10.17026/DANS-ZVJ-DFJ7), voor de opvarenden als
  linked data en voor het meedenken over hergebruik. En aan Van Velzen en Gaastra, die de
  VOC Opvarenden uit de soldijboeken samenstelden.
- **Lodewijk Petram** (Huygens Instituut), voor de
  [verrijkte set van Dutch-Asiatic Shipping](https://doi.org/10.34894/RJ7UEA), en Bruijn, Gaastra
  en Schöffer, van wie het register en de inleiding zijn waarop alles hier steunt.
- De teams van **GLOBALISE** en de **Boekhouder-Generaal Batavia** bij het Huygens Instituut.
- De **Rijksdienst voor het Cultureel Erfgoed**, voor MaSS, de Beeldbank, de bibliotheek en de
  linked data over monumenten, archeologie, BoneInfo, RADAR en objecten uit een koloniale
  context. En iedereen die wrakken in MaSS heeft beschreven.
- **Museum Batavialand**, het **Rijksmuseum** en het **Nationaal Archief**, voor beeld dat vrij
  te gebruiken is.
- **DANS** en **DataverseNL**, die de datasets bewaren en vindbaar houden.

Ontbreekt er iemand, of wil je anders vermeld worden? Meld het via de
[issues](https://github.com/jolietjakeblues/vergaan-onderweg/issues).
