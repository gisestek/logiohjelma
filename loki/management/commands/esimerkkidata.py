"""Luo esimerkkiharjoituksen kokeilua varten: python manage.py esimerkkidata

Kaikki tiedot ovat keksittyjä. Komento poistaa aiemman esimerkkiharjoituksen (tunnus "esimerkki")
ja luo sen uudelleen: Lapin asemat, asemakortit (radiot, antennit, syötöt, sähkö, akut, suunnitelma,
havainnot, kuvat), päivystysvuorot ja vuoronvaihdot, tiedotteet, viestiperusteet ja loki.
"""
import io
import random
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.db import transaction

from harjoitukset import excel, koordinaatit
from harjoitukset.models import (
    Akku, Antenni, Asema, Harjoitus, Havainto, Kuva, Radio, Sahko, Sijainti, Suunnitelma, Syotto, Tarkistuskohta,
    Viestiperusteet, Vuoro, Vuoronvaihto,
)
from loki import vahvistus
from loki.models import Yhteys
from tiedotteet.models import Kuittaus, Tiedote

TUNNUS = "esimerkki"
ALKU = datetime(2027, 3, 13, 6, tzinfo=timezone.utc)
LOPPU = datetime(2027, 3, 14, 18, tzinfo=timezone.utc)

# tunnus, kutsut, lat, lon, tyyppi, paikka, korkeus
ASEMAT = [
    ("LAPPI", "OH0XJA, OH0XJB", 66.5000, 25.7300, "kiintea", "Rovaniemi, Ounasvaaran rinne", 160),
    ("KEMI", "OH0XKA, OH0XKB", 66.7100, 27.4300, "siirrettava", "Kemijärvi, Pöyliövaaran parkkipaikka", 190),
    ("SODA", "OH0XSA, OH0XSB", 67.4200, 26.5900, "ajoneuvo", "Sodankylä, Kommattivaaran tie", 210),
    ("IVALO", "OH0XIA, OH0XIB", 68.6600, 27.5400, "siirrettava", "Ivalo, Akujärven leirintäalue", 150),
    ("KITTI", "OH0XTA, OH0XTB", 67.6600, 24.9100, "reppu", "Kittilä, Levitunturin itärinne", 320),
    ("KILPI", "OH0XPA, OH0XPB", 69.0400, 20.8000, "siirrettava", "Kilpisjärvi, Saanan juuri", 480),
]

# Radiot: (malli, alueet, lajit, max W)
RADIOT = {
    "LAPPI": [("Icom IC-7300", "160m, 80m, 60m, 40m, 30m, 20m", "SSB, CW, FT8, VARA HF", 100),
              ("Yaesu FT-991A", "80m, 60m, 40m, 2m, 70cm", "SSB, FM, FT8", 100)],
    "KEMI": [("Yaesu FT-891", "160m, 80m, 60m, 40m", "SSB, CW, FT8, VARA HF", 100)],
    "SODA": [("Icom IC-7100", "80m, 60m, 40m, 2m", "SSB, FM, VARA HF", 100)],
    "IVALO": [("Elecraft KX3", "160m, 80m, 60m, 40m, 30m", "SSB, CW, FT8", 15),
              ("Xiegu G90", "80m, 60m, 40m", "SSB, CW", 20)],
    "KITTI": [("Elecraft KX2", "80m, 60m, 40m", "SSB, CW, FT8", 10)],
    "KILPI": [("Icom IC-705", "160m, 80m, 60m, 40m, 2m", "SSB, CW, FT8, VARA HF, FM", 10),
              ("Yaesu FT-891", "80m, 60m, 40m", "SSB, CW", 100)],
}

# Antennit: dict-kentät, "radio" = radiorivin indeksi
ANTENNIT = {
    "LAPPI": [
        dict(laji="nvis", tyyppi="80/60 m", alue="80m, 60m", polarisaatio="vaaka", sateilykuvio="nvis", korkeus_m=4,
             lanka_suunta_ast=90, pituus_m=40, maadoitus="ei", swr="1.3 @ 3.643", radio=0),
        dict(laji="inverted_v", tyyppi="160 m", alue="160m", polarisaatio="vaaka", sateilykuvio="kaksi", korkeus_m=14,
             lanka_suunta_ast=20, pituus_m=80, kulma_ast=110, swr="1.6 @ 1.960", radio=0),
        dict(laji="pysty", tyyppi="2m/70cm X-50", alue="2m, 70cm", polarisaatio="pysty", sateilykuvio="ympari",
             korkeus_m=10, pituus_m=Decimal("1.7"), vastapainot="ei tarvita", radio=1),
    ],
    "KEMI": [
        dict(laji="dipoli", tyyppi="trap-dipoli 80/40", alue="80m, 40m", polarisaatio="vaaka", sateilykuvio="kaksi",
             korkeus_m=9, lanka_suunta_ast=135, pituus_m=34, swr="1.4", radio=0),
    ],
    "SODA": [
        dict(laji="piiska", tyyppi="ajoneuvon HF-piiska", alue="80m, 60m, 40m", polarisaatio="pysty",
             sateilykuvio="ympari", korkeus_m=Decimal("1.5"), pituus_m=Decimal("2.4"), vastapainot="auton kori",
             maadoitus="korimaadoitus", radio=0),
        dict(laji="nvis", tyyppi="mastoon nostettava", alue="80m, 60m", polarisaatio="vaaka", sateilykuvio="nvis",
             korkeus_m=3, lanka_suunta_ast=0, pituus_m=42, radio=0),
    ],
    "IVALO": [
        dict(laji="efhw", tyyppi="EFHW 80–10", alue="80m, 60m, 40m, 30m", polarisaatio="vino", sateilykuvio="kaksi",
             korkeus_m=8, lanka_suunta_ast=160, pituus_m=Decimal("41.5"), vastapainot="1 × 2 m", swr="1.5", radio=0),
        dict(laji="magneettisilmukka", tyyppi="AlexLoop", alue="40m, 30m", polarisaatio="pysty", sateilykuvio="kaksi",
             korkeus_m=Decimal("1.5"), atsimuutti_ast=215, pituus_m=Decimal("0.9"), radio=1),
    ],
    "KITTI": [
        dict(laji="piiska", tyyppi="reppupiiska AX1", alue="40m, 60m", polarisaatio="pysty", sateilykuvio="ympari",
             korkeus_m=Decimal("1.8"), pituus_m=Decimal("1.3"), vastapainot="1 × 10 m maassa", radio=0),
        dict(laji="nvis", tyyppi="kevyt lanka puiden väliin", alue="80m, 60m", polarisaatio="vaaka", sateilykuvio="nvis",
             korkeus_m=2, lanka_suunta_ast=45, pituus_m=40, radio=0),
    ],
    "KILPI": [
        dict(laji="yagi", tyyppi="2 el. moxon 40 m", alue="40m", polarisaatio="vaaka", sateilykuvio="suunnattu",
             korkeus_m=9, atsimuutti_ast=120, vahvistus_dbi=Decimal("5.5"), elementit=2, radio=1),
        dict(laji="pysty", tyyppi="GP 80/60", alue="80m, 60m", polarisaatio="pysty", sateilykuvio="ympari",
             korkeus_m=0, pituus_m=12, vastapainot="4 × 20 m", maadoitus="vastapainot maassa", radio=1),
        dict(laji="inverted_v", tyyppi="80 m", alue="80m", polarisaatio="vaaka", sateilykuvio="kaksi", korkeus_m=10,
             lanka_suunta_ast=30, pituus_m=40, kulma_ast=100, radio=0),
    ],
}

# Viestiperusteiden kanavat: (kanava, MHz, laji, alilaji, aikaväli UTC tai None)
KANAVAT = [
    ("K1", Decimal("3.643"), "SSB", "USB", (6, 16)),
    ("K2", Decimal("3.578"), "VARA HF", "", (6, 18)),
    ("K3", Decimal("5.3725"), "SSB", "USB", None),
    ("K4", Decimal("7.074"), "FT8", "", (10, 14)),
    ("K5", Decimal("1.960"), "SSB", "LSB", (16, 6)),
    ("K6", Decimal("145.500"), "FM", "", None),
]

OPERAATTORIT = {
    "LAPPI": ["Aino", "Mikko", "Jari"], "KEMI": ["Tiina", "Pekka", "Ville"], "SODA": ["Sanna", "Heikki", "Ossi"],
    "IVALO": ["Riikka", "Antti", "Lasse"], "KITTI": ["Elina", "Timo", "Kalle"], "KILPI": ["Maija", "Juha", "Esa"],
}

HAVAINNOT = {
    "LAPPI": dict(toimi="NVIS 80 m toimi koko päivän kaikille alle 300 km väleille.", ongelmat="10:40Z VARA-modeemi jumittui, uudelleenkäynnistys auttoi.",
                  hairiot="Kaupungin S7 kohina 80 m:llä iltaisin.", saa="-12 °C, pilvistä, heikko tuuli.",
                  varusteet="Toinen jatkojohto puuttui.", ensi_kerralla="Erillinen tietokone VARA-liikenteelle."),
    "KEMI": dict(toimi="Trap-dipoli riitti hyvin LAPPI- ja SODA-väleille.", ongelmat="Aggregaatin polttoaine loppui 14:10Z, 20 min katko.",
                 hairiot="", saa="-15 °C, selkeää.", varusteet="Lisäkanisteri.", ensi_kerralla="Polttoaineseuranta vuoronvaihtoon."),
    "SODA": dict(toimi="Ajoneuvopiiska toimi siirtymien aikana, NVIS-lanka paikallaan selvästi parempi.",
                 ongelmat="Auton laturi aiheutti häiriöitä moottorin käydessä.", hairiot="Laturin vinkuna 40 m:llä.",
                 saa="-18 °C, lumisadetta.", varusteet="Ferriittejä puuttui.", ensi_kerralla="Häiriösuodatus virtajohtoon."),
    "IVALO": dict(toimi="EFHW nopea pystyttää, toimi LAPPI-välille iltapäivällä.", ongelmat="KX3:n akku tyhjeni kylmässä 3 h:ssa.",
                  hairiot="", saa="-22 °C, tyyntä.", varusteet="Lämpöpussi akuille.", ensi_kerralla="Akut lämpimään tilaan."),
    "KITTI": dict(toimi="Reppuasema kevyt. FT8 läpäisi kun puhe ei kuulunut.", ongelmat="Piiska heikko yli 200 km.",
                  hairiot="", saa="-20 °C, tuulista tunturissa.", varusteet="Kevyt masto puuttui.", ensi_kerralla="NVIS-lanka heti alussa."),
    "KILPI": dict(toimi="Moxon kohti Rovaniemeä toimi 40 m:llä keskipäivällä.", ongelmat="80 m GP heikko NVIS-yhteyksiin.",
                  hairiot="Revontulet häiritsivät 18Z jälkeen.", saa="-25 °C, kova tuuli.", varusteet="Vastapainolangat jäätyivät.",
                  ensi_kerralla="Vaakalanka 80 m:lle NVIS-käyttöön."),
}


class Command(BaseCommand):
    help = "Luo esimerkkiharjoituksen (Lappi) kaikkine tietoineen. Poistaa aiemman esimerkkiharjoituksen."

    def handle(self, *args, **opts):
        rnd = random.Random(2027)
        with transaction.atomic():
            vanha = Harjoitus.objects.filter(tunnus=TUNNUS).first()
            if vanha:
                vanha.delete()
                self.stdout.write("Aiempi esimerkkiharjoitus poistettu.")
            h = self._harjoitus()
            asemat = [self._asema(h, rivi, rnd) for rivi in ASEMAT]
            self._viestiperusteet(h)
            self._vuorot(h, asemat, rnd)
            self._tiedotteet(h, asemat)
            self._loki(h, asemat, rnd)
            _lomakkeet_data(self, h, asemat, rnd)
            _suunnitelma(h, asemat)
            vahvistus.yhdista_asemiin(h)
        vahvistettuja = h.yhteydet.filter(pari__isnull=False).count()
        self.stdout.write(self.style.SUCCESS(
            f"Luotu: {h} – {len(asemat)} asemaa, {h.yhteydet.count()} kirjausta ({vahvistettuja} vahvistettu). "
            f"Avaa /harjoitukset/{h.tunnus}/"
        ))

    # --- Harjoitus ja kuvake -------------------------------------------------------------

    def _harjoitus(self):
        h = Harjoitus.objects.create(
            tunnus=TUNNUS, nimi="Lapin viestiharjoitus 1/2027 (esimerkki)", alku=ALKU, loppu=LOPPU,
            kuvaus="Keksitty esimerkkidata palvelun kokeilua varten. Kuusi asemaa Rovaniemeltä Kilpisjärvelle.",
            tavoitteet="1. HF-yhteydet (NVIS ja maa-aalto) 100–450 km etäisyyksillä.\n"
                       "2. VARA HF -viestiliikenteen läpimeno.\n3. Vuoronvaihdot ja kirjaaminen kylmissä olosuhteissa.",
        )
        h.kuvake.save("esimerkki.png", ContentFile(_kuvake()), save=True)
        johtajat = get_user_model().objects.filter(is_superuser=True)
        h.johto.add(*johtajat)
        return h

    # --- Asemakortti --------------------------------------------------------------------

    def _asema(self, h, rivi, rnd):
        tunnus, kutsut, lat, lon, tyyppi, paikka, korkeus = rivi
        nimet = OPERAATTORIT[tunnus]
        a = Asema.objects.create(
            harjoitus=h, tunnus=tunnus, kutsut=kutsut, tyyppi=tyyppi, alku=ALKU, loppu=LOPPU,
            operaattorit_muut=", ".join(nimet), kortin_taytto=f"{nimet[0]}, 2027-03-12",
            radio_lisalaitteet="Kannettava tietokone (VARA HF, WSJT-X), USB-äänikortti" if tunnus != "KITTI" else "Puhelin + FT8-sovellus",
            antenni_masto={"kiintea": "12 m teleskooppimasto, harukset 3 suuntaan"}.get(tyyppi, "7 m lasikuitumasto, harukset ja maapiikit"),
            antenni_pystytys="2 henkilöä, 30 min" if tyyppi != "reppu" else "1 henkilö, 10 min",
            syotto_varaosat="2 × PL-259, BNC–PL-adapteri, N–PL-adapteri, vulkanoiva teippi",
        )
        piste = koordinaatit.Piste(lat, lon)
        Sijainti.objects.create(
            asema=a, lat=lat, lon=lon, syotetty=piste.dms, korkeus_m=korkeus, kuvaus=paikka,
            maasto="Avoin rinne etelään, metsää pohjoisessa." if tyyppi != "reppu" else "Tunturin rinne, puuraja 200 m alempana.",
            kulku="Talvitie aurattu, pysäköinti tien varressa." if tyyppi != "reppu" else "Moottorikelkalla 4 km.",
            lupa="Maanomistajan lupa saatu (esimerkki).", lahde="GPS",
        )
        radiot = []
        for malli, alueet, lajit, teho in RADIOT[tunnus]:
            radiot.append(Radio.objects.create(
                asema=a, malli=malli, tunniste=f"SN{rnd.randint(10000, 99999)}", alueet=alueet, lahetelajit=lajit,
                teho_max_w=teho, ohjelmisto="uusin" if rnd.random() < 0.5 else "",
            ))
        for i, tiedot in enumerate(ANTENNIT[tunnus], start=1):
            tiedot = dict(tiedot)
            tiedot["radio"] = radiot[tiedot.get("radio", 0)]
            Antenni.objects.create(asema=a, **tiedot)
            Syotto.objects.create(
                asema=a, vali=f"{tiedot['radio'].nro} → A{i}", kaapeli="RG-58" if tyyppi in ("reppu", "ajoneuvo") else "RG-213",
                pituus_m=Decimal(rnd.choice([5, 10, 15, 20])), liitin_a="PL-259" if tunnus != "KITTI" else "BNC",
                liitin_b="PL-259", balun="1:1 kuristin" if tiedot["laji"] in ("dipoli", "nvis", "inverted_v") else
                ("49:1 unun" if tiedot["laji"] == "efhw" else ""),
            )
        akkuja = 1 if tyyppi == "reppu" else 2
        for _ in range(akkuja):
            Akku.objects.create(
                asema=a, kemia="LiFePO4", jannite_v=Decimal("12.8"),
                kapasiteetti_ah=Decimal(6 if tyyppi == "reppu" else rnd.choice([40, 100])),
                alku_pct=100, loppu_pct=rnd.randint(15, 70), kayttoaika_h=Decimal(rnd.randint(6, 30)),
                lataus="aurinkopaneeli 100 W" if tyyppi != "kiintea" else "verkkolaturi",
                huom="Säilytettävä lämpimässä, kapasiteetti putoaa pakkasessa." if tunnus in ("IVALO", "KILPI") else "",
            )
        Sahko.objects.create(
            asema=a, lahde={"kiintea": "verkko + akku", "ajoneuvo": "ajoneuvo + akku", "reppu": "akku"}.get(tyyppi, "aggregaatti + akku"),
            jannite_virta="13,8 V / 25 A", kulutus="RX 1 A / TX 20 A" if tyyppi != "reppu" else "RX 0,2 A / TX 2 A",
            liittimet="Anderson PowerPole", sulakkeet="25 A radion johdossa, 40 A akun navalla",
            maadoitus="Maadoituspiikki masto ja aggregaatti." if tyyppi == "siirrettava" else "",
            aggregaatti="Honda EU22i, 2,2 kW, n. 1 l/h, bensiini" if tyyppi == "siirrettava" else "",
        )
        Suunnitelma.objects.create(
            asema=a, taajuudet="K1 3.643 USB, K2 3.578 VARA HF, K3 5.3725 USB, K5 1.960 LSB (yö)",
            vastaasemat="LAPPI (johtoasema), " + ", ".join(t for t, *_ in ASEMAT if t not in (tunnus, "LAPPI")),
            aikataulu="Kutsut 06, 10, 14, 18 ja 00 UTC viestiperusteiden mukaan.",
            varayhteydet="K3, jos K1 ei toimi 15 min. Yöllä K5.",
        )
        Havainto.objects.create(asema=a, **HAVAINNOT[tunnus])
        for i, (aihe, suunta) in enumerate([("Asema kokonaisuutena", "etelästä"), ("Antenni A1 ja kiinnitys", "lännestä")]):
            k = Kuva(asema=a, kuvaus=f"{aihe} (esimerkkikuva)", suunta=suunta)
            k.tiedosto.save(f"{tunnus.lower()}_{i + 1}.jpg", ContentFile(_esimerkkikuva(tunnus, aihe, i)), save=False)
            k.save()
            k.tee_pienoiskuva()
            k.save(update_fields=["pienoiskuva"])
        return a

    # --- Viestiperusteet ----------------------------------------------------------------

    def _viestiperusteet(self, h):
        polku = Path(settings.BASE_DIR) / "docs" / "viestiperusteet_esimerkki.xlsx"
        if not polku.exists():
            self.stdout.write(self.style.WARNING(f"{polku} puuttuu, viestiperusteet ohitetaan."))
            return
        data = polku.read_bytes()
        vp = Viestiperusteet(
            harjoitus=h, versio=1, alkuperainen_nimi=polku.name, muutokset="Ensimmäinen versio.",
            sisalto=excel.lue(io.BytesIO(data)),
        )
        vp.tiedosto.save(polku.name, ContentFile(data), save=False)
        vp.save()

    # --- Päivystysvuorot ja vuoronvaihdot -------------------------------------------------

    def _vuorot(self, h, asemat, rnd):
        kohdat = [k.teksti for k in Tarkistuskohta.harjoitukselle(h)]
        for a in asemat:
            nimet = OPERAATTORIT[a.tunnus]
            vuorot = []
            hetki = ALKU
            i = 0
            while hetki < LOPPU:
                loppu = min(hetki + timedelta(hours=6), LOPPU)
                vuorot.append(Vuoro.objects.create(
                    asema=a, paivystaja_nimi=nimet[i % len(nimet)], alku=hetki, loppu=loppu,
                    huomiot="Yövuoro, K5" if hetki.hour >= 18 or hetki.hour < 6 else "",
                ))
                hetki = loppu
                i += 1
            edellinen = None
            for v in vuorot:
                tarkistus = []
                for teksti in kohdat:
                    ok = edellinen is None or rnd.random() > 0.08
                    huom = "" if ok else rnd.choice(["Ei ehditty", "Kesken, sovittu seuraavaan kutsuun"])
                    if ok and "Akkujen" in teksti and edellinen is not None:
                        huom = f"{rnd.randint(40, 95)} %"
                    tarkistus.append({"teksti": teksti, "ok": ok, "huom": huom})
                Vuoronvaihto.objects.create(
                    asema=a, aika=v.alku, luovutettu_vuoro=edellinen, uusi_vuoro=v, kohdat=tarkistus,
                    siirtyvat_tiedot="" if edellinen is None else rnd.choice([
                        "LAPPI pyysi akkujen tilan seuraavassa kutsussa.",
                        "K1 kohinainen, K3 toimi paremmin viimeisen tunnin.",
                        "Viesti 0412 kuittaamatta, lähetetään uudelleen K2:lla.",
                        "Ei avoimia asioita.",
                    ]),
                )
                edellinen = v

    # --- Tiedotteet ---------------------------------------------------------------------

    def _tiedotteet(self, h, asemat):
        lahettaja = get_user_model().objects.filter(is_superuser=True).first()
        nimella = {a.tunnus: a for a in asemat}
        tiedotteet = [
            ("Harjoitus alkaa", "Aamukutsu K1:llä 06:00Z. Kaikki asemat ilmoittavat QRV ja sijainnin.", False, [], ALKU - timedelta(minutes=30)),
            ("Siirtykää varakanavalle K3", "K1:llä voimakas häiriö. IVALO ja KILPI siirtyvät K3:lle heti.", True, ["IVALO", "KILPI"], ALKU + timedelta(hours=6, minutes=20)),
            ("Akkujen tila", "Ilmoittakaa akkujen varaustila 14:00Z kutsussa.", False, [], ALKU + timedelta(hours=7)),
            ("Yöjärjestelyt", "16:00Z alkaen K5 (1.960 LSB). Yövuorossa vähintään yksi päivystäjä.", False, [], ALKU + timedelta(hours=9)),
        ]
        for otsikko, teksti, kiire, kohteet, aika in tiedotteet:
            t = Tiedote.objects.create(harjoitus=h, lahettaja=lahettaja, otsikko=otsikko, teksti=teksti, kiireellinen=kiire)
            Tiedote.objects.filter(pk=t.pk).update(luotu=aika)
            t.asemat.set([nimella[k] for k in kohteet])
            if lahettaja:
                Kuittaus.objects.get_or_create(tiedote=t, kayttaja=lahettaja)

    # --- Loki -----------------------------------------------------------------------------

    def _loki(self, h, asemat, rnd):
        """Kirjaukset viestiperusteiden aikataulun mukaan. Onnistuminen riippuu etäisyydestä, kaistasta ja ajasta."""
        laitteet = {a.pk: (list(a.radiot.all()), list(a.antennit.all())) for a in asemat}
        lappi = asemat[0]
        hetki = ALKU
        while hetki < LOPPU:
            tunti = hetki.hour
            for a in asemat:
                for b in asemat:
                    if a.pk >= b.pk:
                        continue
                    # Johtoasemaverkko: kaikki LAPPI:n kanssa, muut välit harvemmin
                    if lappi.pk not in (a.pk, b.pk) and rnd.random() > 0.35:
                        continue
                    kanava = _kanava(tunti, rnd)
                    if kanava is None:
                        continue
                    nimi, f, laji, alilaji, _ = kanava
                    km = koordinaatit.etaisyys_km(a.piste, b.piste)
                    p = _todennakoisyys(km, f, tunti, a, b)
                    kirjaaja, vasta = (a, b) if rnd.random() < 0.6 else (b, a)
                    aika = hetki + timedelta(minutes=rnd.randint(0, 50))
                    tulos = "onnistui" if rnd.random() < p else ("osittain" if rnd.random() < 0.35 else "ei")
                    y = self._kirjaus(h, kirjaaja, vasta, aika, f, laji, alilaji, tulos, km, laitteet, rnd)
                    if tulos != "ei" and rnd.random() < 0.7:
                        vastaus = tulos if rnd.random() < 0.8 else "osittain"
                        self._kirjaus(h, vasta, kirjaaja, aika + timedelta(minutes=rnd.randint(0, 2)), f, laji, alilaji,
                                      vastaus, km, laitteet, rnd, viesti=y.viesti_tunniste)
                    elif tulos == "ei" and rnd.random() < 0.3:
                        # Uusintayritys varakanavalla
                        self._kirjaus(h, kirjaaja, vasta, aika + timedelta(minutes=10), Decimal("5.3725"), "SSB", "USB",
                                      "onnistui" if rnd.random() < p + 0.15 else "ei", km, laitteet, rnd)
            hetki += timedelta(hours=2)

    def _kirjaus(self, h, a, b, aika, f, laji, alilaji, tulos, km, laitteet, rnd, viesti=""):
        radiot, antennit = laitteet[a.pk]
        sopivat = [r for r in radiot if laji.upper() in r.lahetelajilista] or radiot
        radio = rnd.choice(sopivat)
        vhf = f > 30
        ant = [x for x in antennit if x.radio_id == radio.pk and (("2m" in x.alue) == vhf)] or antennit
        antenni = rnd.choice(ant)
        teho = min(radio.teho_max_w or 100, Decimal(rnd.choice([10, 25, 50, 100])))
        rst = ""
        if tulos != "ei" and laji == "SSB":
            rst = f"{rnd.randint(3, 5) if tulos == 'onnistui' else rnd.randint(1, 3)}{rnd.randint(3, 9)}"
        elif tulos != "ei" and laji == "FT8":
            rst = f"{rnd.randint(-22, 5):+d}"
        if laji == "VARA HF" and not viesti and tulos != "ei":
            viesti = f"{rnd.randint(100, 999):04d}"
        eteneminen = "LOS" if vhf else ("GWAVE" if km < 60 else ("F2" if km < 600 else ""))
        nimet = OPERAATTORIT[a.tunnus]
        y = Yhteys.objects.create(
            harjoitus=h, asema=a, oma_kutsu=a.paakutsu, vasta_kutsu=b.paakutsu, aika_alku=aika,
            aika_loppu=aika + timedelta(minutes=rnd.randint(1, 6)), taajuus_mhz=f, lahetelaji=laji, alilaji=alilaji,
            rst_lahetetty=rst, rst_vastaanotettu=rst if tulos == "onnistui" else "", teho_w=teho, tulos=tulos,
            eteneminen=eteneminen, operaattori=nimet[(aika.hour // 6) % len(nimet)],
            kaytetty_radio=radio, kaytetty_antenni=antenni,
            viesti_tunniste=viesti if laji == "VARA HF" else "", viesti_pituus=rnd.randint(20, 120) if viesti else None,
            kuitattu=bool(viesti) and tulos == "onnistui",
            kommentti={"ei": rnd.choice(["Ei kuulunut", "Kohina S9", "Ei vastausta kolmeen kutsuun"]),
                       "osittain": rnd.choice(["Vain yksi suunta", "Heikko, osa viestistä jäi", "Häipyi kesken"])}.get(tulos, ""),
            lahde=Yhteys.Lahde.KASIN,
        )
        return y


ENERGIALAHDE = {
    "LAPPI": ("akusto", "2 × 100 Ah LiFePO4 + verkkolaturi"), "KEMI": ("aggregaatti", "Honda EU22i"),
    "SODA": ("ajoneuvo", "Toyota Hilux ABC-123"), "IVALO": ("aggregaatti", "Yamaha EF2000iS"),
    "KITTI": ("energiapankki", "EcoFlow River 2 Pro"), "KILPI": ("energiapankki", "EcoFlow Delta 2"),
}

# Kuuluvuuspartion reitti Sodankylästä etelään: (paikka, lat, lon)
REITTI = [
    ("Sodankylä, Kommattivaara", 67.420, 26.590), ("Petkula", 67.300, 26.660), ("Vuojärvi", 67.110, 26.700),
    ("Vikajärvi", 66.620, 26.200), ("Pelkosenniemi", 67.110, 27.510), ("Luosto", 67.150, 26.910),
]


def _lomakkeet_data(self, h, asemat, rnd):
    from lomakkeet.models import Asematapahtuma, Energiakirjaus, Hatailmoitus, Kuuluvuusmittaus, Operaattorimerkinta

    # Energia
    for a in asemat:
        lahde, laite = ENERGIALAHDE[a.tunnus]
        tunnit, km, varaus, polttoaine = Decimal("412.0"), 84210, 100, 3.6
        hetki = ALKU
        while hetki <= LOPPU:
            tiedot = dict(asema=a, harjoitus=h, aika=hetki, lahde=lahde, laite=laite,
                          lampotila_c=Decimal(rnd.randint(-26, -10)))
            if lahde == "aggregaatti":
                tunnit += Decimal(2)
                polttoaine -= 1.1 + rnd.random() * 0.3
                tankattu = None
                if polttoaine < 1.2:
                    tankattu = Decimal(round(3.6 - polttoaine, 1))
                    polttoaine = 3.6
                tiedot.update(kayntitunnit=tunnit, tankattu_l=tankattu, polttoaine_jaljella=f"{polttoaine:.1f} l",
                              kuorma_w=Decimal(rnd.randint(150, 420)))
            elif lahde == "ajoneuvo":
                ajo = rnd.choice([0, 0, 12, 35])
                km += ajo
                tankattu = Decimal(45) if hetki.hour == 6 and hetki.date() != ALKU.date() else None
                tiedot.update(matkamittari_km=km, tankattu_l=tankattu, polttoaine_jaljella=rnd.choice(["3/4", "1/2", "1/4"]),
                              tyhjakaynti_min=rnd.choice([0, 15, 30, 45]), jannite_v=Decimal(f"{rnd.uniform(12.2, 14.1):.2f}"))
            else:
                lataus = Decimal(rnd.choice([0, 0, 60, 120, 200])) if 8 <= hetki.hour <= 15 else Decimal(0)
                varaus = max(8, min(100, varaus - rnd.randint(6, 12) + int(lataus) // 15))
                tiedot.update(varaus_pct=varaus, jannite_v=Decimal(f"{12.4 + varaus / 100:.2f}"),
                              kuorma_w=Decimal(rnd.randint(25, 90)), lataus_w=lataus,
                              latauslahde="aurinkopaneeli 100 W" if lataus else "")
            Energiakirjaus.objects.create(**tiedot)
            hetki += timedelta(hours=2)

    # Kuuluvuuskartoitus: SODA:n partio
    soda = next(a for a in asemat if a.tunnus == "SODA")
    lappi = asemat[0]
    hetki = ALKU + timedelta(hours=3)
    for paikka, lat, lon in REITTI:
        piste = koordinaatit.Piste(lat, lon)
        for valine, radio, kanava, vasta, kohde in (
            ("vhf", "ajoneuvo", "145.500 FM", "OH0XSA", soda),
            ("vhf", "kasi", "145.500 FM", "OH0XSA", soda),
            ("meshtastic", "solmu", "LongFast", "SODA-mesh", soda),
            ("vhf", "ajoneuvo", "145.500 FM", "OH0XJA", lappi),
        ):
            km = koordinaatit.etaisyys_km(piste, kohde.piste)
            raja = {"ajoneuvo": 35, "kasi": 12, "solmu": 25}[radio]

            def arvio():
                x = km / raja * rnd.uniform(0.7, 1.3)
                return "selva" if x < 0.6 else ("heikko" if x < 1 else "ei")

            meni, tuli = arvio(), arvio()
            Kuuluvuusmittaus.objects.create(
                harjoitus=h, asema=soda, partio="PARTIO 1 (Hilux)", aika=hetki, paikka=paikka, koordinaatti=piste.dms,
                valine=valine, radio=radio, kanava=kanava, teho_w=Decimal({"ajoneuvo": 25, "kasi": 5, "solmu": 1}[radio]),
                vasta_asema=vasta, lahtevat=meni, tulevat=tuli,
                rssi=rnd.randint(-125, -95) if valine == "meshtastic" and meni != "ei" else None,
                snr=Decimal(f"{rnd.uniform(-15, 8):.1f}") if valine == "meshtastic" and meni != "ei" else None,
                hypyt=rnd.choice([0, 1, 2]) if valine == "meshtastic" and meni != "ei" else None,
                huom=rnd.choice(["", "", "Mäen takana", "Metsää, lunta puissa", "Avoin suo"]),
            )
            hetki += timedelta(minutes=4)
        hetki += timedelta(minutes=25)

    # Hätäilmoitukset
    ivalo = next(a for a in asemat if a.tunnus == "IVALO")
    Hatailmoitus.objects.create(
        harjoitus=h, asema=soda, vastaanotettu=ALKU + timedelta(hours=7, minutes=12), vastaanottotapa="radio",
        vastaanotto_kanava="145.500", ilmoittaja="PARTIO 1", ilmoittajan_tavoitettavuus="145.500 FM, ajoneuvo",
        tapahtuma="Moottorikelkka kaatunut ojaan, kuljettaja jäänyt kelkan alle (harjoitus).",
        sijainti="Vt 4 Petkulan kohdalla, kelkkaurien risteys 200 m tieltä itään", koordinaatti="67°18'00.0\"N 026°39'36.0\"E",
        vaarat="Vilkas tie, -24 °C", kulkureitti="Vt 4 levähdyspaikalta kelkkauraa pitkin", loukkaantuneet="1, tajuissaan, jalkavamma",
        apu="Ensihoito ja kelkka. Partio paikalla, lämpöpeitto annettu.", takaisinluku_ok=True,
        valitetty=ALKU + timedelta(hours=7, minutes=16), valitystapa="radio", valitetty_kenelle="LAPPI (johtoasema)",
        valitys_kanava="K1 3.643 USB", vastaanottaja_toisti_ok=True, kuitattu=ALKU + timedelta(hours=7, minutes=18),
        poikkeamat="", huom="Harjoitusilmoitus, ei todellinen.",
    )
    Hatailmoitus.objects.create(
        harjoitus=h, asema=ivalo, vastaanotettu=ALKU + timedelta(hours=26, minutes=40), vastaanottotapa="meshtastic",
        vastaanotto_kanava="LongFast", ilmoittaja="Hiihtäjäryhmä (puhelin 040 …)",
        tapahtuma="Hiihtäjä eksynyt ryhmästä, ei vastaa puhelimeen (harjoitus).", sijainti="Akujärven pohjoispää, latu-uran varsi",
        loukkaantuneet="ei tiedossa", apu="Etsintäapu", takaisinluku_ok=True,
        valitetty=ALKU + timedelta(hours=26, minutes=58), valitystapa="radio", valitetty_kenelle="LAPPI",
        valitys_kanava="K3 5.3725", vastaanottaja_toisti_ok=False,
        poikkeamat="Sijainti välitettiin ensin väärin (eteläpää). Korjattiin seuraavassa kutsussa. Toistoa ei pyydetty.",
    )

    # Asemapäiväkirja
    tapahtumat = [
        ("LAPPI", 3, "A2 Inverted V 160 m", "lumi", "Lunta kertynyt harukseen, lanka roikkuu.", "Lumet pudotettu, harus kiristetty.", 20, "kunnossa"),
        ("KEMI", 8, "Aggregaatti", "huolto", "Polttoaine loppui 14:10Z.", "Tankattu, käynnistetty, öljy tarkistettu.", 15, "kunnossa"),
        ("SODA", 5, "A1 ajoneuvopiiska", "vika", "Laturin häiriö 40 m:llä moottorin käydessä.", "Ferriitit puuttuvat, odottaa.", None, "avoin"),
        ("IVALO", 4, "R1 KX3", "vika", "Sisäinen akku tyhjeni pakkasessa.", "Vaihdettu ulkoiseen akkuun.", 10, "kunnossa"),
        ("KILPI", 12, "A1 moxon", "tarkastus", "Kova tuuli, tarkistettu kiinnitys.", "Lisäharus asennettu.", 35, "kunnossa"),
        ("KILPI", 20, "A2 GP 80/60", "lumi", "Vastapainot jäätyneet lumen alle.", "Kaivettu esiin, SWR mitattu 1.8.", 25, "kunnossa"),
        ("KITTI", 2, "Masto", "muutos", "Siirretty 30 m ylemmäs tuulensuojaan.", "Uusi koordinaatti päivitetty korttiin.", 40, "kunnossa"),
    ]
    nimella = {a.tunnus: a for a in asemat}
    for tunnus, tunti, kohde, luokka, kuvaus, toimenpide, kesto, tila in tapahtumat:
        Asematapahtuma.objects.create(
            harjoitus=h, asema=nimella[tunnus], aika=ALKU + timedelta(hours=tunti, minutes=rnd.randint(0, 50)),
            kohde=kohde, luokka=luokka, kuvaus=kuvaus, toimenpide=toimenpide, kesto_min=kesto,
            tekijat=OPERAATTORIT[tunnus][0], tila=tila,
        )

    # Operaattoripäiväkirja: kolme henkilöä kahdelta asemalta
    kuvio = [("ajo", 2), ("rakennus", 1.5), ("ruokailu", .5), ("paivystys", 4), ("lepo", 1), ("ruokailu", .5),
             ("paivystys", 4), ("uni", 5), ("paivystys", 3), ("ruokailu", .5), ("paivystys", 5), ("lepo", 1),
             ("paivystys", 3), ("rakennus", 1.5), ("ajo", 2)]
    for tunnus in ("LAPPI", "KILPI"):
        for i, nimi in enumerate(OPERAATTORIT[tunnus]):
            hetki = ALKU - timedelta(hours=2) + timedelta(hours=i * 2)
            for j, (toiminta, kesto) in enumerate(kuvio):
                if tunnus == "KILPI" and i == 0 and toiminta == "uni":
                    kesto = 2  # huonosti nukkunut, näkyy yhteenvedossa
                loppu = hetki + timedelta(hours=kesto)
                Operaattorimerkinta.objects.create(
                    harjoitus=h, nimi=nimi, asema=nimella[tunnus], alku=hetki, loppu=loppu, toiminta=toiminta,
                    vireys=max(1, 5 - j // 4 - (1 if tunnus == "KILPI" else 0)) if toiminta in ("paivystys", "ajo") else None,
                    huom={"ruokailu": "Retkiateria", "uni": "Teltassa, kylmä"}.get(toiminta, ""),
                )
                hetki = loppu


def _suunnitelma(h, asemat):
    """Viestiperusteiden suunnitelma samoista kanavista kuin esimerkkitaulukossa."""
    from suunnittelu.models import Viestiikkuna, Viestisuunnitelma

    s = Viestisuunnitelma.objects.create(harjoitus=h, nimi="Viestiperusteet v2 (luonnos)", alku=ALKU, loppu=LOPPU,
                                         kausi="kevat", sfi=140, etaisyydet="100, 300, 500")
    nimella = {a.tunnus: a for a in asemat}
    lappi, soda = nimella["LAPPI"], nimella["SODA"]
    paiva = [
        # (alku h, loppu h, MHz, kanava, laji, alilaji, käyttö, johtoasema, osallistujat)
        (6, 16, "3.643", "K1", "SSB", "USB", "Pääpuheyhteys, verkko LAPPI", lappi, []),
        (6, 18, "3.578", "K2", "VARA HF", "", "Datayhteys, viestit ja tiedostot", lappi, []),
        (10, 14, "7.074", "K4", "FT8", "", "Yhteysvälien testaus", None, []),
        (12, 13, "5.3725", "K3", "SSB", "USB", "Varataajuuden testaus, pitkät välit", soda,
         [nimella["IVALO"], nimella["KILPI"], nimella["KITTI"]]),
        (16, 24, "1.960", "K5", "SSB", "LSB", "Yöyhteys, maa-aalto", lappi, []),
        (0, 6, "1.960", "K5", "SSB", "LSB", "Yöyhteys, maa-aalto", lappi, []),
        (6, 18, "145.500", "K6", "FM", "", "Paikallinen VHF asemalla", None, []),
    ]
    paiva_alku = ALKU.replace(hour=0)
    for n in range(2):
        for a, l, f, kanava, laji, ali, kaytto, johto, osallistujat in paiva:
            alku = paiva_alku + timedelta(days=n, hours=a)
            loppu = paiva_alku + timedelta(days=n, hours=l)
            if loppu <= ALKU or alku >= LOPPU:
                continue
            i = Viestiikkuna.objects.create(suunnitelma=s, alku=max(alku, ALKU), loppu=min(loppu, LOPPU),
                                            taajuus_mhz=Decimal(f), kanava=kanava, lahetelaji=laji, alilaji=ali,
                                            kaytto=kaytto, johtoasema=johto)
            i.asemat.set(osallistujat)


def _kanava(tunti, rnd):
    """Valitsee kanavan kellonajan mukaan kuten yhteysaikataulussa."""
    yo = tunti >= 16 or tunti < 6
    if yo:
        return KANAVAT[4] if rnd.random() < 0.85 else KANAVAT[2]
    vaihtoehdot = [KANAVAT[0]] * 5 + [KANAVAT[1]] * 3 + [KANAVAT[2]] * 1
    if 10 <= tunti < 14:
        vaihtoehdot += [KANAVAT[3]] * 3
    return rnd.choice(vaihtoehdot)


def _todennakoisyys(km, f, tunti, a, b):
    """Karkea arvio: 80/60 m NVIS hyvä alle 350 km päivällä, 40 m parempi pitkillä väleillä, 160 m yöllä."""
    if f < 2:
        p = 0.75 if km < 250 else 0.45
    elif f < 6:
        p = 0.85 if km < 250 else (0.65 if km < 400 else 0.35)
    else:
        p = 0.4 if km < 200 else 0.75
    if a.tunnus == "KITTI" or b.tunnus == "KITTI":
        p -= 0.15  # reppuasema, pieni teho
    if (a.tunnus == "KILPI" or b.tunnus == "KILPI") and tunti >= 18:
        p -= 0.25  # revontulet
    return max(0.05, min(0.95, p))


def _kuvake():
    """Harjoituksen kuvake: tyylitelty masto ja radioaallot."""
    from PIL import Image, ImageDraw

    koko = 256
    kuva = Image.new("RGBA", (koko, koko), (0, 0, 0, 0))
    d = ImageDraw.Draw(kuva)
    d.rounded_rectangle([8, 8, koko - 8, koko - 8], radius=48, fill=(23, 64, 112))
    d.polygon([(128, 70), (100, 212), (156, 212)], outline=(255, 255, 255), width=8)
    d.line([(114, 140), (142, 140)], fill=(255, 255, 255), width=6)
    d.ellipse([116, 58, 140, 82], fill=(255, 196, 0))
    for r in (40, 64):
        d.arc([128 - r, 70 - r, 128 + r, 70 + r], 200, 250, fill=(255, 255, 255), width=8)
        d.arc([128 - r, 70 - r, 128 + r, 70 + r], 290, 340, fill=(255, 255, 255), width=8)
    puskuri = io.BytesIO()
    kuva.save(puskuri, "PNG")
    return puskuri.getvalue()


def _esimerkkikuva(tunnus, aihe, i):
    """Yksinkertainen piirretty esimerkkikuva: talvimaisema, masto ja antennilanka."""
    from PIL import Image, ImageDraw

    rnd = random.Random(f"{tunnus}{i}")
    w, k = 960, 640
    kuva = Image.new("RGB", (w, k), (176, 200, 222))
    d = ImageDraw.Draw(kuva)
    for y in range(k // 2):
        s = int(150 + 60 * y / (k / 2))
        d.line([(0, y), (w, y)], fill=(s - 40, s - 15, s + 20))
    d.polygon([(0, 380), (220, 250), (480, 340), (720, 230), (960, 330), (960, 640), (0, 640)], fill=(236, 241, 246))
    for _ in range(18):
        x = rnd.randint(0, w)
        y = rnd.randint(360, 460)
        d.polygon([(x, y - 70), (x - 22, y), (x + 22, y)], fill=(38, 74, 52))
    mx = 480 + (i * 160 - 80)
    d.line([(mx, 520), (mx, 170)], fill=(70, 70, 70), width=8)
    d.line([(mx, 180), (mx - 300, 420)], fill=(40, 40, 40), width=3)
    d.line([(mx, 180), (mx + 300, 420)], fill=(40, 40, 40), width=3)
    d.rectangle([mx + 60, 470, mx + 180, 540], fill=(110, 84, 60))
    d.rectangle([20, 20, 600, 80], fill=(255, 255, 255))
    d.text((34, 32), f"{tunnus}: {aihe}", fill=(20, 20, 20))
    d.text((34, 54), "Esimerkkikuva", fill=(90, 90, 90))
    puskuri = io.BytesIO()
    kuva.save(puskuri, "JPEG", quality=80)
    return puskuri.getvalue()
