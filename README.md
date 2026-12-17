# Yhteysloki

Oma, itse ylläpidettävä yhteyslokipalvelu viestiharjoituksille. Asemat kirjaavat onnistuneet ja epäonnistuneet yhteysyritykset, palvelu vahvistaa yhteydet molempien asemien kirjauksista ja näyttää toimineet ja toimimattomat yhteysvälit kartalla.

Mikään tieto ei lähde omalta palvelimelta: kirjastot, karttatiilet ja fontit tarjoillaan itse, eikä palvelussa ole analytiikkaa tai ulkoisia upotuksia. Selaimen Content-Security-Policy estää muualle tehtävät pyynnöt.

Suunnitelma ja tietomalli: [docs/ARKKITEHTUURI.md](docs/ARKKITEHTUURI.md). Asemakortin ja palautteen pohjat: [docs/pohjat](docs/pohjat).

## Ominaisuudet (vaihe 1)

- Omat tunnukset, roolit (ylläpitäjä, harjoituksen johto, aseman operaattori) ja pakollinen kaksivaiheinen tunnistautuminen (TOTP-todentajasovellus). Kirjautumisyritysten rajoitus.
- Harjoitukset ja asemat. Sijainnin voi syöttää MGRS-, WGS84-, ETRS-TM35FIN- tai Maidenhead-muodossa, ja se näytetään kaikissa muodoissa.
- Lokin kirjaus: UTC-aika, kutsut, taajuus, kaista, lähetelaji, RST, teho, eteneminen, radio, antenni, viestin tiedot, **tulos (onnistui / osittain / ei onnistunut)**, kommentit. Muutoshistoria.
- Yhteyksien vahvistus: kun molemmat asemat kirjaavat saman yhteyden (kutsut ristiin, sama kaista ja lähetelaji, aikaero alle 10 min), kirjaukset paritetaan.
- ADIF- ja CSV-tuonti esikatselulla ja kaksoiskappaleiden tunnistuksella, ADIF- ja CSV-vienti.
- Kartta: asemat ja yhteysvälit tilan mukaan väritettyinä (vahvistettu, yksipuolinen, osittain, epäonnistunut katkoviivalla), suodatus kaistan, lähetelajin ja ajan mukaan, aikaliukusäädin.
- Yhteysvälit: asema × asema -taulukko kaistoittain sekä välikohtainen yhteenveto (etäisyys, suunnat, molempien asemien radioiden mahdolliset lähetelajit, kokeillut ja kokeilematta olevat lajit).

## Ominaisuudet (vaihe 2)

- Harjoituksen valinta kirjautumisen jälkeen ja harjoituksen kuvake. Valinta pysyy, kunnes käyttäjä poistuu harjoituksesta kohdassa Asetukset.
- Asemakortti kokonaisuudessaan pohjan mukaan: radiot, antennit, syöttöjohdot, sähkö ja akut, yhteyssuunnitelma, havainnot ja kuvat (lisäys selaimesta tai puhelimella, myös useita kerralla). Tulostettava. Aseman voi kopioida edellisestä harjoituksesta pohjaksi.
- Sijainnit ensisijaisesti WGS84 asteina, minuutteina ja sekunteina; MGRS ja Maidenhead rinnalla.
- Päivystysvuorot ja vuoronvaihto: ponnahdusikkuna, jossa johdon muokattava tarkistuslista ja siirtyvät tiedot. Vaihdot tallentuvat asemakortille.
- Viestiperusteet: johto lataa Excel-taulukon (.xlsx), joka näytetään selaimessa välilehtineen. Vanhat versiot säilyvät.
- Tiedotteet: johto lähettää viestin kaikille tai valituille asemille. Kiireellinen tiedote näkyy kaikilla sivuilla, kunnes se kuitataan. Johto näkee lukukuittaukset.
- Operointitila: käyttäjä valitsee aseman, jolla operoi. Näkyvissä vain kirjaus, oman aseman loki, kartta, viestiperusteet, tiedotteet (kuittaamattomat korostettuina) ja vuoronvaihto. Paluu harjoituksen tietoihin yläpalkista.
- "Nyt"-nappi aikakenttien vieressä. Fontti IBM Plex Sans omalta palvelimelta.

## Palvelimen vaatimukset

Linux-virtuaalikone (esim. Debian 12 tai Ubuntu 24.04), Docker ja Docker Compose. 2 vCPU, 2–4 Gt muistia, 40 Gt levyä.

## Asennus

```sh
git clone https://github.com/gisestek/logiohjelma.git
cd logiohjelma
cp .env.example .env
python3 -c "import secrets; print(secrets.token_urlsafe(50))"   # liitä SECRET_KEY-kohtaan
nano .env                                                         # ALLOWED_HOSTS = palvelun osoite
mkdir -p data && sudo chown 1000:1000 data
docker compose up -d --build
docker compose exec lokipalvelu python manage.py createsuperuser
```

### Testaus sisäverkosta ennen NGINX-asetuksia

Jos haluat kokeilla palvelua suoraan selaimella osoitteessa `http://<koneen-ip>:8000`, aseta `.env`-tiedostoon:

```
ALLOWED_HOSTS=loki.9dvn.fi,10.10.10.48
KUUNTELUOSOITE=0.0.0.0
HTTPS=0
```

ja käynnistä uudelleen: `docker compose up -d`. Palauta `HTTPS=1`, kun palvelu on NGINX:n takana.

### NGINX

Lisää NGINX:ään [deploy/nginx.conf.example](deploy/nginx.conf.example) -tiedoston mukainen palvelinlohko. NGINX hoitaa HTTPS:n; sovellus kuuntelee vain porttia 8000.

Kirjaudu osoitteessa `https://<osoite>/`. Ensimmäisellä kirjautumisella palvelu pyytää ottamaan kaksivaiheisen tunnistautumisen käyttöön.

### Karttapohja

Karttapohja ladataan kerran palvelimelle. Se irrotetaan Protomapsin avoimesta OpenStreetMap-koonnista vain tarvittavalta alueelta:

```sh
scripts/hae_kartta.sh                          # Oulusta pohjoiseen (Lappi), zoom 14
scripts/hae_kartta.sh 19.0,59.3,32.0,70.2 14   # koko Suomi
```

Tiedostot tallentuvat hakemistoon `data/kartta/`. Lataus tehdään palvelimelta, joten selaimet eivät koskaan ota yhteyttä ulkopuolisiin karttapalveluihin. Ilman karttapohjaa kartta näyttää asemat ja yhteysvälit tyhjällä taustalla.

### Kokeilu esimerkkidatalla

```sh
docker compose exec lokipalvelu python manage.py esimerkkidata
```

Luo harjoituksen "Esimerkkiharjoitus" kuudella asemalla ja satunnaisilla kirjauksilla. Poista se ylläpitonäkymästä ennen oikeaa käyttöä.

## Käyttäjien hallinta

Ylläpitonäkymä on osoitteessa `/yllapito/` (vain ylläpitäjille).

- **Uusi käyttäjä:** Ylläpito → Käyttäjät → Lisää. Anna väliaikainen salasana; käyttäjä vaihtaa sen itse (Salasana-linkki).
- **Harjoituksen johto:** harjoituksen asetuksissa "johto". Johto voi muokata kaikkia harjoituksen asemia ja kirjauksia.
- **Aseman operaattorit:** aseman asetuksissa. Operaattori voi kirjata vain oman asemansa lokiin.
- **Kadonnut puhelin:** Ylläpito → OTP_TOTP → TOTP devices → poista käyttäjän laite. Seuraavalla kirjautumisella käyttäjä ottaa uuden laitteen käyttöön.

## Varmuuskopiot

```sh
docker compose exec lokipalvelu python manage.py varmuuskopio --sailyta 14
```

Kopiot tallentuvat hakemistoon `data/varmuuskopiot/`. Ajastetaan esim. cronilla kerran yössä ja kopioidaan `data/`-hakemisto myös toiselle koneelle. Palautus: pysäytä palvelu, kopioi varmuuskopio nimelle `data/lokipalvelu.sqlite3`, käynnistä.

## Päivitys

```sh
git pull        # tai kopioi uudet tiedostot palvelimelle
docker compose up -d --build
```

`--build` on tarpeen aina, kun `requirements.txt` muuttuu.

Tietokantamuutokset ajetaan automaattisesti käynnistyksessä.

## Kehitys

```sh
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
export DEBUG=1 OTP_PAKOLLINEN=0
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
python manage.py test tests
```

## Lisenssit

Mukana olevat kirjastot (`static/vendor`): MapLibre GL JS (BSD-3), PMTiles (BSD-3), Protomaps basemaps (BSD-3). Karttatiedot © OpenStreetMapin tekijät (ODbL).

## Tietosuojahuomio

Lomakkeen "Käytä laitteen sijaintia" -painike käyttää selaimen paikannusta. Laitteesta riippuen käyttöjärjestelmä voi käyttää paikannukseen ulkoista sijaintipalvelua. Jos tämä ei ole hyväksyttävää, syötä koordinaatit käsin GPS-laitteesta tai kartalta.
