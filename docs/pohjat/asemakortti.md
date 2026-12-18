# Asemakortti – viestiasema

> Täytä yksi kortti jokaisesta perustettavasta asemasta. Sarake **Avain** on kentän pysyvä tunniste, jolla tiedot siirretään myöhemmin lokipalveluun. Älä muuta avaimia, vaikka muuttaisit kentän otsikkoa. Jätä tuntemattomat kentät tyhjiksi tai merkitse `?`.
> Ajat UTC-aikana muodossa `2027-03-14T08:30Z`.

## 1. Perustiedot

| Kenttä | Avain | Arvo |
|---|---|---|
| Aseman tunnus / nimi | `asema.tunnus` | |
| Kutsu(t) | `asema.kutsut` | |
| Harjoitus | `asema.harjoitus` | |
| Aseman tyyppi (kiinteä / siirrettävä / ajoneuvo / reppu) | `asema.tyyppi` | |
| Vastuuhenkilö | `asema.vastaava` | |
| Muut operaattorit | `asema.operaattorit` | |
| Toiminnassa alkaen (UTC) | `asema.alku` | |
| Toiminnassa asti (UTC) | `asema.loppu` | |
| Kortin täyttäjä ja pvm | `asema.kortin_taytto` | |

## 2. Sijainti

| Kenttä | Avain | Arvo |
|---|---|---|
| MGRS (esim. `35V LG 12345 67890`) | `sijainti.mgrs` | |
| WGS84 desimaaliasteina (lat, lon) | `sijainti.wgs84` | |
| ETRS-TM35FIN (N, E) | `sijainti.tm35fin` | |
| Maidenhead-lokaattori (6 merkkiä) | `sijainti.lokaattori` | |
| Korkeus merenpinnasta (m) | `sijainti.korkeus_m` | |
| Paikan kuvaus / osoite / ajo-ohje | `sijainti.kuvaus` | |
| Maasto ja esteet (mäki, metsä, rakennukset, suunta johon avointa) | `sijainti.maasto` | |
| Kulkuyhteys ja pysäköinti | `sijainti.kulku` | |
| Lupa / maanomistajan yhteystieto | `sijainti.lupa` | |
| Paikannuksen lähde (GPS-laite, kartta, puhelin) | `sijainti.lahde` | |

## 3. Radiot

Täytä yksi lohko jokaisesta radiosta. Rastita taajuusalueet ja lähetelajit, joita radiolla voi käyttää tässä harjoituksessa. Käytetty teho kirjataan lokiin jokaisen yhteyden kohdalle, ei tähän.

### R1

| Kenttä | Arvo |
|---|---|
| Valmistaja ja malli (`radio.malli`) | |
| Sarjanro / tunniste (`radio.tunniste`) | |
| Maksimiteho W (`radio.teho_max_w`) | |
| Ohjelmisto / firmware (`radio.ohjelmisto`) | |
| Huom. (`radio.huom`) | |

Taajuusalueet (`radio.alueet`):
[ ] HF yleispeitto 1.6–30 MHz  [ ] 160m  [ ] 80m  [ ] 60m  [ ] 40m  [ ] 30m  [ ] 20m  [ ] 17m  [ ] 15m  [ ] 12m  [ ] 10m
[ ] 6m  [ ] 4m  [ ] 2m  [ ] 70cm  [ ] VHF muu  [ ] UHF muu   Muu: ______

Lähetelajit (`radio.lahetelajit`):
[ ] SSB  [ ] CW  [ ] AM  [ ] FM  [ ] DIGITALVOICE  [ ] RTTY  [ ] PSK  [ ] OLIVIA  [ ] MFSK  [ ] FT8  [ ] JS8
[ ] VARA HF  [ ] ARDOP  [ ] PACKET  [ ] ALE  [ ] DMR   Muu: ______

### R2

Kopioi R1:n lohko tarvittaessa.

Lisälaitteet (viritin, vahvistin, suodattimet, modeemi, tietokone, TNC, äänikortti): `radio.lisalaitteet`

## 4. Antennit

Täytä yksi lohko jokaisesta antennista. **Suunnat ovat asteita pohjoisesta myötäpäivään** (0 = pohjoinen, 90 = itä, 180 = etelä, 270 = länsi). Mittaa suunta kompassilla tai kartalta.

**Mikä suunta kirjataan?**

- **Lanka-antenni** (dipoli, inverted V, NVIS, EFHW): kirjaa **langan suunta** 0–179°. Esimerkki: lanka kulkee pohjoisesta etelään → 0°, idästä länteen → 90°, koillisesta lounaaseen → 45°. Dipoli säteilee voimakkaimmin **kohtisuoraan lankaa vastaan**, eli langan suunta 0° tarkoittaa pääsuuntia itä ja länsi.
- **Suunta-antenni** (yagi, LPDA, moxon) ja **magneettisilmukka**: kirjaa **pääsuunta** 0–359°, eli mihin antenni osoittaa.
- **Pystyantenni, piiska ja vaakasilmukka**: suuntaa ei kirjata, ne säteilevät joka suuntaan.

Rastita antennityyppi ja täytä sen riviltä merkityt kentät (●). Muut kentät voi jättää tyhjiksi.

| Antennityyppi (`antenni.laji`) | Langan suunta ° | Pääsuunta ° | Pituus / koko m | Kärkikulma ° | Vastapainot | Vahvistus dBi | Elementtejä | Tyypillinen polarisaatio / kuvio |
|---|---|---|---|---|---|---|---|---|
| [ ] Dipoli (vaaka) | ● | | ● | | | | | vaaka / kahdeksikko |
| [ ] Inverted V | ● | | ● | ● | | | | vaaka / kahdeksikko |
| [ ] NVIS-dipoli (matala vaakadipoli) | ● | | ● | | | | | vaaka / NVIS |
| [ ] Päätesyötetty lanka (EFHW, pitkälanka) | ● | | ● | | ● | | | vino / kahdeksikko |
| [ ] Vaakasilmukka (loop) | | | ● | | | | | vaaka / ympärisäteilevä |
| [ ] Magneettisilmukka | | ● | ● | | | | | pysty / kahdeksikko |
| [ ] Pystyantenni / GP | | | ● | | ● | | | pysty / ympärisäteilevä |
| [ ] Ajoneuvo- tai reppupiiska | | | ● | | ● | | | pysty / ympärisäteilevä |
| [ ] Suunta-antenni (yagi, LPDA, moxon) | | ● | | | | ● | ● | vaaka / suunnattu |
| [ ] Muu: ______ | ● | ● | ● | | ● | ● | | |

### A1

| Kenttä | Arvo |
|---|---|
| Antennityyppi (`antenni.laji`) | rastita yllä |
| Tarkenne, esim. G5RV, trap-dipoli 80/40 (`antenni.tyyppi`) | |
| Malli / oma rakenne (`antenni.malli`) | |
| Taajuusalue, esim. 80m, 40m (`antenni.alue`) | |
| Polarisaatio (`antenni.polarisaatio`) | [ ] vaaka  [ ] pysty  [ ] vino / sekoitettu  [ ] ympyrä |
| Säteilykuvio (`antenni.sateilykuvio`) | [ ] ympärisäteilevä  [ ] kaksisuuntainen (kahdeksikko)  [ ] suunnattu  [ ] NVIS (pääosin ylöspäin) |
| Korkeus maasta m, syöttöpiste tai keskikohta (`antenni.korkeus_m`) | |
| Langan suunta ° 0–179 (`antenni.lanka_suunta_ast`) | |
| Pääsuunta ° 0–359 (`antenni.atsimuutti_ast`) | |
| Pituus / koko m (`antenni.pituus_m`) | |
| Kärkikulma ° (`antenni.kulma_ast`) | |
| Vastapainot, määrä ja pituus (`antenni.vastapainot`) | |
| Vahvistus dBi (`antenni.vahvistus_dbi`) | |
| Elementtejä (`antenni.elementit`) | |
| Maadoitus (`antenni.maadoitus`) | |
| SWR mitattu (`antenni.swr`) | |
| Liitetty radioon R# (`antenni.radio`) | |
| Huom. (`antenni.huom`) | |

### A2

Kopioi A1:n lohko tarvittaessa.

Masto, tuenta ja kiinnitys (`antenni.masto`):

Pystytysaika ja henkilömäärä (`antenni.pystytys`):

## 5. Syöttöjohdot ja liittimet

| # | Väli (mistä → mihin) (`syotto.vali`) | Kaapelityyppi (RG-58, RG-213, LMR-400…) (`syotto.kaapeli`) | Pituus m (`syotto.pituus_m`) | Liitin päässä A (`syotto.liitin_a`) | Liitin päässä B (`syotto.liitin_b`) | Adapterit (`syotto.adapterit`) | Balun / unun / kuristin (`syotto.balun`) | Huom. (`syotto.huom`) |
|---|---|---|---|---|---|---|---|---|
| S1 | | | | | | | | |
| S2 | | | | | | | | |

Mukana olevat varaliittimet ja adapterit (`syotto.varaosat`):

## 6. Sähkö ja akut

| Kenttä | Avain | Arvo |
|---|---|---|
| Virtalähde (verkko / aggregaatti / akku / aurinko / ajoneuvo) | `sahko.lahde` | |
| Jännite (V) ja suurin virta (A) | `sahko.jannite_virta` | |
| Arvioitu kulutus RX / TX (A tai W) | `sahko.kulutus` | |
| Virtaliittimet (Anderson PowerPole, XT60, tupakansytytin…) | `sahko.liittimet` | |
| Sulakkeet (koko, sijainti) | `sahko.sulakkeet` | |
| Maadoitus ja sähköturvallisuus | `sahko.maadoitus` | |

Akut, rivi per akku:

| # | Kemia (LiFePO4, lyijy, Li-ion) (`akku.kemia`) | Nimellisjännite V (`akku.jannite_v`) | Kapasiteetti Ah (`akku.kapasiteetti_ah`) | Lataustila alussa % (`akku.alku_pct`) | Lataustila lopussa % (`akku.loppu_pct`) | Käyttöaika h (`akku.kayttoaika_h`) | Lataustapa (`akku.lataus`) | Huom. (kylmä, ikä) (`akku.huom`) |
|---|---|---|---|---|---|---|---|---|
| B1 | | | | | | | | |

Aggregaatti: malli, teho, polttoaineen kulutus ja määrä (`sahko.aggregaatti`):

## 7. Taajuudet ja yhteyssuunnitelma

| Kenttä | Avain | Arvo |
|---|---|---|
| Suunnitellut taajuudet / kanavat | `suunnitelma.taajuudet` | |
| Suunnitellut vastaasemat | `suunnitelma.vastaasemat` | |
| Yhteysaikataulu (UTC) | `suunnitelma.aikataulu` | |
| Varayhteydet ja -taajuudet | `suunnitelma.varayhteydet` | |

## 8. Kuvat

Kuvaa vähintään: asema kokonaisuutena, antennit ja niiden kiinnitys, liitinkytkennät, sähkökytkennät, näkymä pääsuuntiin. Nimeä tiedostot `<asematunnus>_<aihe>_<nro>.jpg`.

| # | Tiedosto (`kuva.tiedosto`) | Mitä kuvassa (`kuva.kuvaus`) | Suunta / kuvauspaikka (`kuva.suunta`) |
|---|---|---|---|
| K1 | | | |
| K2 | | | |

## 9. Havainnot

| Kenttä | Avain | Arvo |
|---|---|---|
| Mikä toimi | `havainto.toimi` | |
| Ongelmat ja viat (aika UTC, mitä tapahtui, miten korjattiin) | `havainto.ongelmat` | |
| Häiriöt (paikalliset, sää, kohina) | `havainto.hairiot` | |
| Sää ja olosuhteet | `havainto.saa` | |
| Puuttuneet tai turhat varusteet | `havainto.varusteet` | |
| Seuraavalla kerralla tehdään toisin | `havainto.ensi_kerralla` | |
