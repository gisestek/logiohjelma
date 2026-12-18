# Harjoituksen dokumenttipohjat

| Tiedosto | Käyttö | Kuka täyttää |
|---|---|---|
| `asemakortti.md` | Yksi kortti per viestiasema | Aseman vastaava |
| `palaute_yksilo.md` | Henkilökohtainen palaute ja oppiminen | Jokainen osallistuja |
| `palaute_yhteinen.md` | Yhteinen jälkikatselmus (AAR) ja jatkotoimet | Katselmuksen kirjuri |

## Siirto lokipalveluun

Jokaisella kentällä on pysyvä avain (esim. `sijainti.mgrs`). Avaimen ensimmäinen osa kertoo, mihin tietueeseen kenttä kuuluu:

- **Kerran per asema:** `asema`, `sijainti`, `sahko`, `suunnitelma`, `havainto`
- **Toistuvat rivit (oma taulu, viittaus asemaan):** `radio`, `antenni`, `syotto`, `akku`, `kuva`
- **Yksilöpalaute:** `yksilo`, viittaa harjoitukseen ja henkilöön
- **Yhteinen palaute:** `aar`; aikajana, yhteysvälit, syyt ja jatkotoimet ovat toistuvia rivejä

Riviviittaukset (R1, A1, S1, B1, K1) yhdistävät esim. antennin syöttöjohtoon ja radioon. Jatkotoimet (`aar.jatkotoimet`) siirtyvät seuraavan harjoituksen kohtaan `aar.edelliset_toimet`, jolloin harjoitukset jatkuvat siitä mihin jäätiin.

Valintaruudut (`[ ]`) vastaavat palvelun lomakkeen valintoja: radion taajuusalueet ja lähetelajit sekä antennin tyyppi, polarisaatio ja säteilykuvio. Antennin suunnat kirjataan asteina pohjoisesta myötäpäivään. Lanka-antennista kirjataan langan suunta, suunta-antennista pääsuunta. Näin tiedot ovat samassa muodossa myöhempää vertailua ja simulointia varten.

## Asemavihkon lomakkeet (A5)

Energiankulutuksen seuranta, kuuluvuuskartoitus, hätäilmoituksen vastaanotto ja välitys, asemapäiväkirja ja operaattoripäiväkirja tulostetaan palvelusta: **Lomakkeet → Tulosta A5-vihko**. Sivuilla on harjoituksen kuvake ja nimi, ja kentät ovat samat kuin palvelun sähköisessä lomakkeessa. Tulosteen voi tallentaa PDF:ksi ja monistaa.
