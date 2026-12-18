"""Ohjeiden oletussisältö. Luodaan tietokantaan ensimmäisellä kerralla; sen jälkeen ylläpitäjät muokkaavat palvelussa."""

SIVUT = [
    ("pikaopas", "Pikaopas", 10, """
Tämä on harjoituksen oma yhteysloki. Tiedot pysyvät omalla palvelimella eivätkä näy ulkopuolisille.

## Näin pääset alkuun {#alku}
1. Kirjaudu tunnuksella, jonka sait harjoituksen johdolta. Ensimmäisellä kerralla otat käyttöön puhelimen todentajasovelluksen (esim. Microsoft Authenticator tai Google Authenticator).
2. Valitse harjoitus.
3. Valitse harjoituksen sivulla **Aloita operointi** ja asema, jolla toimit. Yläpalkki muuttuu vihreäksi, ja siinä näkyy asemasi.
4. Kirjaa jokainen yhteys **ja jokainen yritys**, myös ne, jotka eivät onnistuneet.
5. Kun vuorosi päättyy, tee **vuoronvaihto** ja käy tarkistuslista läpi seuraavan päivystäjän kanssa.

## Operointitila {#operointi}
Operointitilassa näet vain sen, mitä asemalla tarvitaan: kirjauksen, oman aseman lokin, kartan, viestiperusteet ja tiedotteet. Kuittaamattomat tiedotteet näkyvät punaisena. Pääset takaisin harjoituksen tietoihin yläpalkin linkistä **Harjoituksen tiedot**.

## Ajat ovat UTC-aikaa {#utc}
Kaikki ajat kirjataan UTC-aikana (Z). Suomen talviaika on UTC + 2 tuntia, kesäaika UTC + 3 tuntia. Esimerkki: kun kello on Suomessa talvella 14:00, UTC-aika on 12:00. Aikakenttien vieressä oleva **Nyt**-nappi asettaa oikean UTC-ajan automaattisesti.
"""),
    ("kirjaus", "Yhteyden kirjaaminen", 20, """
Kirjaa jokainen yhteys ja jokainen yhteysyritys heti, kun se on tehty. Myös epäonnistuneet yritykset ovat tärkeää tietoa: niistä nähdään, mitkä yhteysvälit eivät toimi.

## Pakolliset tiedot {#pakolliset}
- **Aika (UTC)**: paina **Nyt**, jos kirjaat heti. Jos kirjaat jälkikäteen, korjaa aika.
- **Vasta-asema**: toisen aseman kutsu, esim. `OH0XKA`. Harjoituksen asemien kutsut tulevat ehdotuksina, kun alat kirjoittaa.
- **Taajuus (MHz)**: esim. `3.643`. Jos viestiperusteissa taajuus on kilohertseinä (3643 kHz), jaa tuhannella. Kaista (esim. 80m) päätellään taajuudesta automaattisesti.
- **Lähetelaji**: esim. SSB, CW, FT8 tai VARA HF.
- **Tulos**: valitse yksi.

## Tulos {#tulos}
- **Onnistui**: yhteys saatiin ja tiedot (esim. viesti tai kuittaus) välittyivät.
- **Osittain**: kuultiin, mutta huonosti, tai vain toinen suunta toimi, tai viesti jäi kesken.
- **Ei onnistunut**: kutsuttiin, mutta vastausta ei saatu. Kirjoita huomioihin, mitä kokeiltiin.

Kun vasta-asema kirjaa saman yhteyden omaan lokiinsa, palvelu yhdistää kirjaukset ja yhteys näkyy **vahvistettuna**.

## Raportti (RST) {#rst}
RST kertoo, miten hyvin vasta-asema kuului. Puheella kaksi numeroa, sähkötyksellä kolme.
- **R** = luettavuus 1–5 (1 = ei saa selvää, 5 = täysin selvä)
- **S** = voimakkuus 1–9 (1 = tuskin kuuluu, 9 = erittäin voimakas)
- **T** = sävy 1–9, vain sähkötyksessä

Esimerkki: `59` = täysin selvä ja voimakas, `35` = vaikeasti luettava, keskivoimakas. **Lähetetty** on raportti, jonka annoit vasta-asemalle, **vastaanotettu** on raportti, jonka sait.

## Teho {#teho}
Lähetysteho watteina sillä hetkellä. Lomake ehdottaa viimeksi käytettyä tehoa.

## Radio ja antenni {#laitteet}
Valitse pudotusvalikosta käytetty radio ja antenni. Vaihtoehdot tulevat asemakortilta, ja oletuksena on viimeksi käytetty. Jos laitetta ei ole listassa, lisää se asemakorttiin.

## Lisätiedot {#lisatiedot}
- **Eteneminen**: miten signaali todennäköisesti kulki. Maa-aalto lyhyillä matkoilla, ionosfääri (myös NVIS) pidemmillä HF-matkoilla, näköyhteys VHF/UHF-taajuuksilla. Jätä tyhjäksi, jos et tiedä.
- **Operaattori**: kuka kirjasi, jos asemalla on useita.
- **Vasta-aseman lokaattori**: tarvitaan vain, jos vasta-asema ei ole harjoituksen asema.
- **Viestin tunniste ja pituus**: jos välitit viestin, sen numero ja pituus.
- **Kommentti**: lyhyt huomio. **Huomiot**: pidempi kuvaus esim. häiriöistä.
"""),
    ("vuoronvaihto", "Päivystysvuorot ja vuoronvaihto", 30, """
Asemalla on aina yksi vastuullinen päivystäjä. Vuorot ja vuoronvaihdot tallentuvat asemakortille.

## Vuoron aloitus {#aloitus}
Kun asema aloittaa toiminnan, paina **Aloita vuoro** ja valitse päivystäjä. Jos henkilöllä ei ole tunnusta, kirjoita nimi tai kutsu.

## Vuoronvaihto {#vaihto}
1. Paina **Vuoronvaihto**.
2. Valitse uusi päivystäjä.
3. Käykää tarkistuslista läpi yhdessä. Rastita kohta, kun asia on käyty läpi, ja kirjoita tarvittaessa lyhyt huomio.
4. Kirjoita **siirtyvät tiedot**: mitä seuraavan pitää tietää (avoimet viestit, sovitut yhteydet, viat, akkujen tila).
5. Paina **Kuittaa vuoronvaihto**.

Seuraava päivystäjä näkee siirtyvät tiedot kirjaussivulla. Harjoituksen johto muokkaa tarkistuslistaa harjoituksen sivulta.
"""),
    ("asemakortti", "Asemakortin täyttäminen", 40, """
Asemakortti dokumentoi aseman niin, että sama asema voidaan pystyttää seuraavalla kerralla samalla tavalla ja tuloksia voidaan verrata. Täytä niin paljon kuin tiedät; tuntemattomat kohdat voi jättää tyhjiksi.

## Perustiedot ja sijainti {#sijainti}
Sijainnin voi syöttää usealla tavalla. Ensisijainen muoto on **WGS84 asteina, minuutteina ja sekunteina**, esim. `66°30'00"N 25°43'48"E`. Myös MGRS (`35W MP 02300 77500`), Maidenhead-lokaattori (`KP36ol`) ja desimaaliasteet (`66.5, 25.73`) käyvät. Palvelu näyttää sijainnin kaikissa muodoissa.

## Radiot {#radiot}
Rastita radion **taajuusalueet** ja **lähetelajit**. Näiden perusteella palvelu näyttää yhteysväleillä, mitä lähetelajeja kahden aseman välillä voi kokeilla. Kirjaa maksimiteho; käytetty teho kirjataan lokiin jokaiseen yhteyteen.

## Antennit {#antennit}
Valitse ensin **antennityyppi**. Lomake näyttää sille kuuluvat kentät.

**Suunnat kirjataan asteina pohjoisesta myötäpäivään**: 0° = pohjoinen, 90° = itä, 180° = etelä, 270° = länsi.

- **Lanka-antennit** (dipoli, inverted V, NVIS-dipoli, päätesyötetty lanka): kirjaa **langan suunta** 0–179°. Esimerkki: lanka kulkee pohjoisesta etelään → 0°. Lanka kulkee idästä länteen → 90°. Dipoli säteilee voimakkaimmin kohtisuoraan lankaa vastaan, joten 90°:n lanka säteilee pohjoiseen ja etelään.
- **Suunta-antennit** (yagi, LPDA, moxon): kirjaa **pääsuunta** 0–359° eli suunta, johon antenni osoittaa.
- **Pystyantennit ja piiskat** säteilevät joka suuntaan; suuntaa ei tarvita. Kirjaa pituus ja vastapainot.
- **Korkeus**: syöttöpisteen tai keskikohdan korkeus maasta metreinä.
- **Polarisaatio**: vaaka (vaakasuora lanka), pysty (pystysuora säteilijä), vino (esim. vinossa kulkeva päätesyötetty lanka). Lomake ehdottaa tavallisinta arvoa tyypin mukaan.
- **Säteilykuvio**: ympärisäteilevä, kaksisuuntainen (dipoli), suunnattu (yagi) tai NVIS (matala dipoli, säteily ylöspäin).

## Syöttöjohdot ja liittimet {#syotot}
Kirjaa jokainen kaapeli: mistä mihin (esim. `R1 → A1`), kaapelityyppi, pituus ja liittimet molemmissa päissä. Tämä auttaa varaosien ja adapterien suunnittelussa.

## Sähkö ja akut {#sahko}
Kirjaa akkujen lataustila alussa ja lopussa sekä käyttöaika. Näistä nähdään, riittääkö kapasiteetti seuraavalla kerralla.

## Kuvat {#kuvat}
Kuvaa vähintään asema kokonaisuutena, antennit ja niiden kiinnitys, liitinkytkennät, sähkökytkennät ja näkymä pääsuuntiin. Puhelimella voit ottaa kuvan suoraan lomakkeelta.

## Havainnot {#havainnot}
Kirjaa lopuksi, mikä toimi, mitkä olivat ongelmat ja mitä tehdään ensi kerralla toisin. Tämä on tärkein osa seuraavaa harjoitusta varten.
"""),
    ("tuonti", "Lokien tuonti ja vienti (ADIF, CSV)", 50, """
## Tuonti {#tuonti}
Jos asema pitää lokia jollakin lokiohjelmalla (N1MM, Log4OM, WSJT-X, JS8Call, fldigi) tai taulukossa, sen voi tuoda palveluun. Avaa **Loki** ja valitse **Tuo ADIF/CSV**.

1. Valitse oma asema ja tiedosto.
2. Tarkista esikatselu. Jo lokissa olevat kirjaukset tunnistetaan ja ohitetaan.
3. Paina **Tallenna lokiin**.

Tuo vain tämän harjoituksen kirjaukset. Jos vahingossa toit väärän tiedoston, harjoituksen johto voi perua koko tuonnin.

## CSV-tiedoston sarakkeet {#csv}
Ensimmäisellä rivillä sarakkeiden nimet: `aika` (esim. 2027-03-14T08:30Z), `kutsu`, `taajuus` (MHz), `lahetelaji`, ja halutessa `rst_lahetetty`, `rst_vastaanotettu`, `teho`, `tulos` (onnistui / osittain / ei), `kommentti`, `huomiot`.

## Vienti {#vienti}
Lokisivulla voit viedä näkyvät kirjaukset ADIF-, CSV- tai Excel-muodossa. Harjoituksen johto voi viedä koko harjoituksen (asemakortit, lokit, yhteysvälit, vuorot) yhteen Excel-tiedostoon harjoituksen sivulta.
"""),
    ("tiedotteet", "Tiedotteet ja viestiperusteet", 60, """
## Tiedotteet {#tiedotteet}
Harjoituksen johto lähettää tiedotteita kaikille tai valituille asemille. Yläpalkin **Tiedotteet**-linkissä näkyy kuittaamattomien määrä. Kiireellinen tiedote näkyy punaisena jokaisella sivulla, kunnes kuittaat sen luetuksi. Johto näkee, kuka on kuitannut.

## Viestiperusteet {#viestiperusteet}
Viestiperusteet ovat harjoituksen tärkein asiakirja: asemat ja kutsut, taajuudet, yhteysaikataulu ja varayhteydet. Johto lataa ne Excel-taulukkona, ja ne näkyvät **Viestiperusteet**-sivulla. Tarkista aina, että katsot uusinta versiota.
"""),
    ("lomakkeet", "Asemien lomakkeet ja A5-vihko", 35, """
Asemalla täytetään viittä lomaketta. Ne voi täyttää palvelussa (**Lomakkeet** yläpalkissa) tai paperisessa A5-vihkossa, joka tulostetaan samalta sivulta. Paperin ja palvelun kentät ovat samat, joten siirto on suoraviivaista. Merkitse paperille siirretyt rivit, ettei mitään kirjata kahteen kertaan.

Kaikki ajat UTC.

## Energiankulutuksen seuranta {#energia}
Valitse energialähde: voimakone (aggregaatti), energiapankki (EcoFlow tms.), akusto tai ajoneuvo. Lomake näyttää vain sille kuuluvat kentät.
- **Voimakone**: tuntimittarin lukema, tankatut litrat ja arvio jäljellä olevasta polttoaineesta. Kirjaa lukema **aina tankatessa**, niin palvelu laskee kulutuksen litroina tunnissa.
- **Energiapankki ja akusto**: varaus %, jännite, kuorma (ulos W) ja lataus (sisään W) sekä latauslähde.
- **Ajoneuvo**: matkamittari, tankkaukset, tyhjäkäynnin minuutit edellisestä merkinnästä ja akun jännite.
Kirjaa lukemat noin kahden tunnin välein sekä ennen ja jälkeen latauksen tai tankkauksen.

## Kuuluvuuskartoitus {#kuuluvuus}
Partio ajaa eri paikkoihin ja testaa, kuuluuko ajoneuvoradio tai käsiradio vasta-asemaan. Jokaisesta paikasta ja vasta-asemasta oma rivi.
- **Paikka ja koordinaatti** (WGS84, MGRS tai lokaattori).
- **Väline**: Meshtastic, VHF, UHF, PMR tai LVE. **Radio**: ajoneuvo-, käsi- tai kiinteä radio tai Meshtastic-solmu.
- **Meidät kuultiin / me kuulimme**: selvä, heikko tai ei kuulu. Kirjaa molemmat suunnat erikseen.
- Meshtasticissa kirjaa RSSI, SNR ja hyppyjen määrä.

## Hätäilmoitus {#hata}
Hätäilmoituksessa virhe voi maksaa ihmishengen. Toimi aina näin:
1. **Kirjaa sanasta sanaan** lomakkeen järjestyksessä (METHANE): mitä on tapahtunut, tarkka sijainti, vaarat, kulkureitti, loukkaantuneiden määrä ja tila sekä tarvittava apu.
2. **Tavaa** nimet ja paikat (Aarne, Bertta, Celsius…) ja sano numerot yksitellen ("kolme-kuusi-neljä-kolme").
3. **Lue koko ilmoitus takaisin** ilmoittajalle ja rastita, kun hän on vahvistanut sen oikeaksi.
4. **Välitä heti** eteenpäin ja kirjaa aika, tapa ja vastaanottaja.
5. **Vaadi vastaanottajaa toistamaan** ilmoitus. Tarkista toisto omaa kirjaustasi vasten ja rastita.
6. Kirjaa kuittausaika ja kaikki virheet tai korjaukset kohtaan **Virheet ja poikkeamat**. Poikkeamista opitaan, joten kirjaa ne rehellisesti.

Palvelu näyttää ilmoitukset, joista puuttuu takaisinluku, toisto tai kuittaus, sekä välitysviiveen.

## Asemapäiväkirja {#asemapaivakirja}
Antennien ja muun kaluston tapahtumat: viat, korjaukset, huollot, lumen- ja jäänpoisto, tarkastukset ja muutokset. Yhteydet kirjataan lokiin ja energia energialomakkeelle, ei tänne. Kohteeksi asemakortin tunnus (A1, R1, S1) tai esim. masto, aggregaatti, teltta. Merkitse avoimeksi vika, jota ei vielä ole korjattu.

## Operaattoripäiväkirja {#operaattori}
Jokainen kirjaa oman kuormituksensa: päivystys, ajo, uni, lepo, ruokailu, rakentaminen ja huolto, siirtyminen jalan. Merkitse jakson alku ja loppu sekä oma vireysarvio 1–5 jakson lopussa. Palvelu laskee tunnit, unen määrän, pisimmän valveillaolon ja viimeisimmän ruokailun. Johto näkee yhteenvedosta, kuka tarvitsee lepoa.

## A5-vihkon tulostus {#vihko}
**Lomakkeet → Tulosta A5-vihko**: valitse asema, lomakkeet ja sivumäärä. Jokaisella sivulla on harjoituksen kuvake ja nimi, jotta eri harjoitusten laput eivät mene sekaisin. Tulosta A5-paperille tai A4-arkille tulostimen vihko- (booklet) asetuksella. Selaimen tulostusikkunasta saa myös PDF:n.
"""),
    ("suunnittelu", "Viestiperusteiden suunnittelu", 65, """
Harjoituksen johto voi suunnitella viestiperusteet graafisesti: **Viestiperusteet → Suunnittele viestiperusteet graafisesti** tai harjoituksen sivulta. Luonnokset näkyvät vain johdolle, kunnes ne julkaistaan.

## Kaavio {#kaavio}
Vaaka-akselilla on aika (UTC), pystyakselilla taajuus logaritmisena 1,5–30 MHz. VHF/UHF-ikkunat näkyvät ylimmällä rivillä. Harmaat vyöt ovat amatöörikaistoja.
- **Vihreä alue** on taajuudet foF2:n alapuolella. Niillä NVIS eli lähes pystysuora heijastus toimii, ja lyhyetkin välit (alle n. 300 km) saadaan.
- **Katkoviivat** ovat arvioitu käyttötaajuus (FOT, 85 % MUF:sta) asetuksissa valituille väleille. Pidemmillä väleillä voi käyttää korkeampaa taajuutta.
- Punainen viiva on nykyhetki.

## Ikkunan piirtäminen {#piirto}
1. **Vedä** tyhjään kohtaan vaakasuunnassa haluamallesi taajuudelle. Aika pyöristyy 15 minuuttiin. Jos aloitat vedon olemassa olevan ikkunan taajuuden kohdalta, uusi ikkuna saa saman taajuuden ja kanavan.
2. Täydennä oikealle aukeavaan paneeliin tarkka taajuus, lähetelaji, käyttö, **johtoasema** ja **osallistujat** listoilta ja tallenna.
3. **Raahaa** ikkunaa siirtääksesi sitä ajassa tai taajuudessa. **Klikkaa** ikkunaa tai taulukon riviä muokataksesi.
4. **Toista 1. vuorokausi koko ajalle** kopioi ensimmäisen vuorokauden aikataulun seuraaville päiville.

## Varoitukset {#varoitukset}
Ikkuna merkitään punaisella, jos sen taajuus on jollain tunnilla yli arvioidun käyttötaajuuden. Tarkastelu tehdään johtoaseman ja osallistujien **lyhimmälle yli 40 km välille**, koska MUF kasvaa etäisyyden mukana ja lyhin väli putoaa ensimmäisenä katvealueelle. Alle 40 km välit hoituvat yleensä maa-aallolla. Välin voi myös antaa käsin.

## Etenemisarvio {#eteneminen}
Arvio on **karkea malli**, ei ennuste: foF2:n tyypillinen vuorokausivaihtelu pohjoisessa vuodenajan ja auringon aktiivisuuden (SFI) mukaan. Ennen harjoitusta arvot kannattaa korvata mitatuilla, esimerkiksi Sodankylän ionosondin edellisten päivien tunnittaisilla foF2-arvoilla. Syötä ne kohtaan **Asetukset ja etenemisarvio** ja kirjaa lähde. Palvelu ei hae mitään verkosta.

## Taulukot, vienti ja julkaisu {#julkaisu}
Kaavion alla on yhteysaikataulu ja kanavalista. Kanavat (K1, K2…) numeroidaan automaattisesti, jos niitä ei anna itse. **Vie Exceliin** tekee luonnoksen viestiperusteiden muotoon. **Julkaise viestiperusteiksi** tallentaa sen uudeksi viestiperusteiden versioksi, jonka kaikki osallistujat näkevät. Aiemmat versiot säilyvät.
"""),
    ("johto", "Ohje harjoituksen johdolle ja ylläpitäjille", 70, """
## Harjoituksen perustaminen {#perustaminen}
1. **Ylläpito → Käyttäjät**: luo tunnukset osallistujille.
2. **Uusi harjoitus**: nimi, aika, kuvake ja johto. Valitse edellinen harjoitus, jos jatketaan siitä.
3. Lisää asemat ja liitä operaattorit. Edellisen harjoituksen asemat voi kopioida pohjaksi.
4. Lataa viestiperusteet ja tarkista vuoronvaihdon tarkistuslista.

## Kirjausten poistaminen {#poisto}
Lokisivulla johto voi valita kirjauksia ja poistaa ne kerralla, tai poistaa kaikki suodatetut kirjaukset. Tuontisivulla voi perua koko tuonnin, jos joku toi väärän tiedoston. Jokaisesta poistosta jää merkintä muutoshistoriaan.

## Vienti ja arkistointi {#vienti}
Harjoituksen sivulta **Vie harjoitus (Excel)** tallentaa asemakortit, lokit, yhteysvälit, vuorot ja tiedotteet yhteen tiedostoon. Asemakortit saa tulostettua tai tallennettua PDF:ksi kohdasta **Tulosta asemakortit** (selaimen tulostusikkunassa valitse "Tallenna PDF:nä").

## Ohjeiden muokkaaminen {#ohjeet}
Ylläpitäjät voivat muokata näitä ohjeita kunkin sivun alalaidan **Muokkaa ohjetta** -linkistä.
"""),
]
