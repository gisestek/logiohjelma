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

Lisää rivi jokaisesta radiosta.

| # | Valmistaja ja malli (`radio.malli`) | Sarjanro / tunniste (`radio.tunniste`) | Taajuusalueet (`radio.alueet`) | Lähetelajit (`radio.lahetelajit`) | Maksimiteho W (`radio.teho_max_w`) | Käytetty teho W (`radio.teho_kaytetty_w`) | Ohjelmisto / firmware (`radio.ohjelmisto`) | Huom. (`radio.huom`) |
|---|---|---|---|---|---|---|---|---|
| R1 | | | | | | | | |
| R2 | | | | | | | | |

Lisälaitteet (viritin, vahvistin, suodattimet, modeemi, tietokone, TNC, äänikortti): `radio.lisalaitteet`

## 4. Antennit

Lisää rivi jokaisesta antennista.

| # | Tyyppi (dipoli, EFHW, NVIS, GP, yagi…) (`antenni.tyyppi`) | Malli / oma rakenne (`antenni.malli`) | Taajuusalue (`antenni.alue`) | Korkeus maasta m (`antenni.korkeus_m`) | Suuntaus / asento (`antenni.suunta`) | Pituus / mitat (`antenni.mitat`) | Maadoitus / vastapainot (`antenni.maadoitus`) | SWR mitattu (`antenni.swr`) | Liitetty radioon (`antenni.radio`) |
|---|---|---|---|---|---|---|---|---|---|
| A1 | | | | | | | | | |
| A2 | | | | | | | | | |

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
