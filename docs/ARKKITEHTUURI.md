# Yhteyslokipalvelu – arkkitehtuuriehdotus

Luonnos 17.12.2026, päivitetty vaiheen 1 toteutuksen mukaan. Tarkoitus: oma, itse ylläpidettävä qrz.com-tyyppinen yhteysloki viestiharjoituksille, johon liitetään myöhemmin asemakortit ja harjoituspalaute (`pohjat/`).

## 1. Periaatteet

1. **Mikään tieto ei lähde omalta palvelimelta.** Ei CDN-kirjastoja, ei ulkoisia fontteja, ei analytiikkaa, ei ulkoisia karttatiiliä. Selain saa ladata vain omalta palvelimelta (Content-Security-Policy `default-src 'self'`).
2. **Yksi palvelin, yksi kontti, helppo varmuuskopio.** 10–20 käyttäjää ei tarvitse raskasta infraa.
3. **Harjoitus on kaiken juuri.** Asemat, yhteydet ja palautteet kuuluvat harjoitukseen, ja jatkotoimet siirtyvät seuraavaan harjoitukseen.
4. **Pohjien avaimet ovat tietomallin kenttänimet.** `sijainti.mgrs` → taulu `sijainti`, kenttä `mgrs`. Näin paperilla tai Markdownina täytetyt kortit voidaan tuoda suoraan.

## 2. Teknologia (suositus)

| Osa | Valinta | Miksi |
|---|---|---|
| Taustapalvelu | Python 3.12 + Django 5 | Valmiit tunnukset, istunnot, oikeudet, ylläpitonäkymä ja tietokantamigraatiot. Lomakepainotteinen sovellus (kortit, palautteet) sopii Djangolle hyvin. |
| Käyttöliittymä | Palvelimella renderöidyt sivut + htmx, ei erillistä SPA:ta | Vähemmän liikkuvia osia, toimii heikollakin yhteydellä. |
| Tietokanta | SQLite (WAL-tila) | Riittää reilusti tälle käyttäjämäärälle, varmuuskopio on yksi tiedosto. Vaihto PostgreSQL:ään onnistuu myöhemmin ilman koodimuutoksia. |
| Kartta | MapLibre GL JS + oma PMTiles-karttatiedosto (Suomi, OpenStreetMap-aineisto) | Karttatiilet tulevat omalta palvelimelta, joten katseltu alue ei näy kolmansille osapuolille. Toimii myös ilman internetiä. |
| Koordinaatit | `pyproj` + `mgrs` palvelimella, `proj4js` + `mgrs`-JS selaimessa (paikallisesti) | Syöttö ja näyttö MGRS, WGS84, ETRS-TM35FIN ja Maidenhead. Tallennus aina WGS84:nä. |
| Ajo | Docker Compose, gunicorn, olemassa olevan NGINX-käänteisvälityspalvelimen takana | Yksi komento käynnistää. NGINX hoitaa HTTPS:n ja varmenteet. |
| Varmuuskopio | Yöllinen SQLite-kopio + liitteet (kuvat) tiedostona | Helppo palauttaa ja siirtää. |

## 3. Tietomalli

```
Harjoitus ─┬─ Asema ─┬─ Sijainti (1:1)
           │         ├─ Radio (R1..) ─┐
           │         ├─ Antenni (A1..)├─ viittaukset toisiinsa
           │         ├─ Syöttö (S1..) ┘
           │         ├─ Sähkö (1:1), Akku (B1..)
           │         ├─ Suunnitelma (1:1), Havainto (1:1)
           │         └─ Kuva (K1..)
           ├─ Yhteys (QSO tai yritys) ── asema → vasta-asema
           ├─ Yksilöpalaute (henkilö)
           └─ AAR ─┬─ aikajana, yhteysvälit, syyt
                   └─ Jatkotoimi (J1..) ──> seuraavan harjoituksen "edelliset_toimet"
Käyttäjä ── rooli: ylläpitäjä / harjoituksen johto / asemanjohtaja / operaattori
```

Jokaisessa taulussa on lisäksi vapaa `lisatiedot`-kenttä (JSON), jotta pohjiin lisättävät uudet avaimet eivät vaadi heti tietokantamuutosta.

### Yhteys-tietue (loki)

Kentät noudattavat ADIF 3.1 -nimeämistä, jotta tuonti ja vienti on suoraviivaista:

- Aika: `QSO_DATE`, `TIME_ON`, `TIME_OFF` (UTC)
- Kutsut: oma (`STATION_CALLSIGN`, `OPERATOR`), vasta-asema (`CALL`)
- `FREQ`, `FREQ_RX`, `BAND`, `MODE`, `SUBMODE`
- `RST_SENT`, `RST_RCVD`, `TX_PWR`, `RX_PWR`
- `MY_GRIDSQUARE`, `GRIDSQUARE`, sijainnit (lat/lon) ja sitä kautta etäisyys ja suunta
- `PROP_MODE` (maa-aalto, NVIS, ionosfääri…), `ANT_PATH`, käytetty antenni ja radio (viittaus asemakorttiin)
- Viestiliikenne: viestin tunniste, viestin pituus, perillemenoaika, kuittaus
- **Tulos: onnistui / osittain / ei onnistunut.** Toisin kuin harrastelokeissa, myös epäonnistuneet yritykset kirjataan, koska ne ovat harjoituksen tärkeintä tietoa.
- `COMMENT`, `NOTES`
- Kirjaaja ja kirjausaika (muutoshistoria säilytetään)

### Yhteysvälin vahvistus (qrz-tyyli)

Kun molemmat asemat kirjaavat saman yhteyden, palvelu yhdistää kirjaukset automaattisesti (kutsut ristiin, sama kaista ja lähetelaji, aikaero alle esim. 10 min). Yhteysväli on silloin **vahvistettu**. Yksipuolinen kirjaus näkyy **vahvistamattomana**.

## 4. Näkymät

1. **Kirjautuminen** (omat tunnukset, ylläpitäjä luo käyttäjät, ei avointa rekisteröitymistä). Valinnainen kaksivaiheinen tunnistus (TOTP).
2. **Lokin syöttö** nopealla näppäimistökäytöllä: kutsu, taajuus, lähetelaji, RST, tulos. UTC-aika täyttyy itsestään.
3. **Loki-taulukko**: suodatus harjoituksen, aseman, kaistan, lähetelajin ja tuloksen mukaan; ADIF- ja CSV-vienti.
4. **Kartta**: asemat pisteinä, yhteysvälit viivoina. Värit: vahvistettu / yksipuolinen / osittain / epäonnistunut. Suodatus kaistan, ajan (aikaliukusäädin) ja lähetelajin mukaan. Klikkaus näyttää yhteysvälin kaikki kirjaukset, etäisyyden ja suunnan.
5. **Yhteysvälimatriisi**: asema × asema -taulukko, jossa näkyy mitkä välit toimivat millä kaistalla. Tästä syntyy suoraan AAR:n kohta "yhteysvälien toteuma".
6. **Asemakortti** (vaihe 2): lomake pohjan mukaan, kuvien liitto, tulostettava versio. "Kopioi edellisestä harjoituksesta" -toiminto.
7. **Palautteet** (vaihe 3): yksilöpalaute ja AAR, jatkotoimien seuranta harjoituksesta toiseen, yhteenvedot arvosanoista.

## 5. ADIF

- Tuonti: ADIF (.adi) ja CSV. Esikatselu ennen tallennusta, kaksoiskappaleiden tunnistus, kutsujen yhdistäminen harjoituksen asemiin.
- Vienti: ADIF 3.1.x. Omat kentät (tulos, viesti, asemaviittaus) `APP_VIESTI_*`-kenttinä, jotta muut ohjelmat ohittavat ne.
- Tämä mahdollistaa myös sen, että kentällä lokia pidetään millä tahansa lokiohjelmalla tai paperilla ja tiedot tuodaan palveluun jälkikäteen.

## 6. Tietoturva

- HTTPS pakollinen, istuntoevästeet `Secure` + `HttpOnly`, CSRF-suojaus (Django vakiona).
- Kaikki näkymät vaativat kirjautumisen. Roolit rajaavat muokkauksen (operaattori muokkaa vain oman asemansa kirjauksia).
- Ei ulkoisia pyyntöjä selaimesta eikä palvelimelta. Sähköposti (salasanan palautus) vain, jos oma SMTP määritetään; muuten ylläpitäjä nollaa salasanat.
- Kirjautumisyritysten rajoitus ja tapahtumaloki.
- Palvelimen voi ajaa myös vain sisäverkossa tai VPN:n takana.
- Karttatiedosto tarjoillaan sovelluksen kautta vain kirjautuneille.

## 7. Vaiheistus

| Vaihe | Sisältö | Arvio |
|---|---|---|
| 1. Runko | Tunnukset ja roolit, harjoitukset, asemat ja sijainnit (koordinaattimuunnokset), lokin syöttö ja taulukko, ADIF-tuonti/vienti, kartta omilla tiilillä, Docker-ajo | 3–4 viikkoa |
| 2. Asemakortit | Kaikki pohjan kentät, toistuvat rivit, kuvat, tulostus, Markdown-pohjan tuonti | 2 viikkoa |
| 3. Palaute | Yksilöpalaute, AAR, jatkotoimet harjoituksesta toiseen, yhteenvedot | 2 viikkoa |
| 4. Viimeistely | Yhteysvälimatriisi, raportit, varmuuskopiot, käyttöohje, koeharjoitus | 1–2 viikkoa |

## 8. Avoimet kysymykset

1. ~~Offline-kirjaus kentällä~~ Päätetty 17.12.: ei tarvita, kentällä kirjataan muilla lokiohjelmilla tai paperille ja tiedot tuodaan jälkikäteen ADIF- tai CSV-tiedostona.
2. ~~Ympäristö~~ Päätetty 17.12.: Linux-virtuaalikone ja Docker, palvelu internetissä 9dvn.fi-aliverkkotunnuksessa NGINX-käänteisvälityspalvelimen takana. Kaksivaiheinen tunnistautuminen pakollinen.
