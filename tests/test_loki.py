from decimal import Decimal

from django.test import TestCase

from loki import adif, kaistat, vahvistus
from loki.models import Yhteys

from .apu import aika, perusta


def kirjaus(asema, kutsu, alku, **kw):
    kw.setdefault("taajuus_mhz", Decimal("3.6"))
    kw.setdefault("lahetelaji", "SSB")
    y = Yhteys.objects.create(asema=asema, harjoitus=asema.harjoitus, vasta_kutsu=kutsu, aika_alku=alku, **kw)
    vahvistus.kasittele(y)
    y.refresh_from_db()
    return y


class KaistaTestit(TestCase):
    def test_kaistat(self):
        self.assertEqual(kaistat.kaista(Decimal("3.6")), "80m")
        self.assertEqual(kaistat.kaista(Decimal("145.5")), "2m")
        self.assertEqual(kaistat.kaista(Decimal("4.5")), "HF muu")
        self.assertEqual(kaistat.lajiryhma("USB"), "SSB")


class VahvistusTestit(TestCase):
    def setUp(self):
        self.h, self.a, self.b, *_ = perusta()

    def test_paritus_ja_tila(self):
        y1 = kirjaus(self.a, "OH8BBB", aika(8, 0))
        self.assertEqual(y1.vasta_asema, self.b)
        self.assertEqual(y1.tila, "yksipuolinen")
        y2 = kirjaus(self.b, "oh2aaa/p", aika(8, 3), lahetelaji="LSB")
        y1.refresh_from_db()
        self.assertEqual(y2.pari, y1)
        self.assertEqual(y1.pari, y2)
        self.assertEqual(y1.tila, "vahvistettu")
        self.assertAlmostEqual(y1.etaisyys_km, 539, delta=2)

    def test_ei_paria_eri_kaistalla_tai_aikaikkunan_ulkopuolella(self):
        kirjaus(self.a, "OH8BBB", aika(8, 0))
        y2 = kirjaus(self.b, "OH2AAA", aika(8, 2), taajuus_mhz=Decimal("7.1"))
        y3 = kirjaus(self.b, "OH2AAA", aika(9, 0))
        self.assertIsNone(y2.pari)
        self.assertIsNone(y3.pari)

    def test_epaonnistunut_yritys(self):
        y1 = kirjaus(self.a, "OH8BBB", aika(8, 0), tulos="ei")
        self.assertEqual(y1.tila, "epaonnistui")
        y2 = kirjaus(self.b, "OH2AAA", aika(8, 1))
        self.assertEqual(y2.tila, "osittain")  # vasta-asema kirjasi epäonnistuneeksi

    def test_kutsun_muutos_yhdistaa_uudelleen(self):
        y = kirjaus(self.a, "OH8XYZ", aika(8))
        self.assertIsNone(y.vasta_asema)
        self.b.kutsut = "OH8BBB, OH8XYZ"
        self.b.save()
        vahvistus.yhdista_asemiin(self.h)
        y.refresh_from_db()
        self.assertEqual(y.vasta_asema, self.b)


ESIMERKKI_ADIF = b"""Testiloki
<ADIF_VER:5>3.1.5 <PROGRAMID:4>TEST <EOH>
<QSO_DATE:8>20270314 <TIME_ON:4>0800 <CALL:6>OH8BBB <FREQ:5>3.600 <MODE:3>SSB <RST_SENT:2>59 <RST_RCVD:2>57 <COMMENT:7>H\xc3\xa4iri\xc3\xb6 <EOR>
<QSO_DATE:8>20270314 <TIME_ON:6>081530 <CALL:6>OH8BBB <BAND:3>40m <MODE:2>CW <QSO_COMPLETE:1>N <MY_SIG:3>xyz <EOR>
"""


class AdifTestit(TestCase):
    def setUp(self):
        self.h, self.a, self.b, *_ = perusta()

    def test_jasennys(self):
        tietueet = adif.jasenna_adi(ESIMERKKI_ADIF)
        self.assertEqual(len(tietueet), 2)
        self.assertEqual(tietueet[0]["COMMENT"], "Häiriö")
        k, virheet = adif.tietue_kirjaukseksi(tietueet[1])
        self.assertEqual(virheet, [])
        self.assertEqual(k["tulos"], "ei")
        self.assertEqual(k["kaista"], "40m")
        self.assertEqual(k["aika_alku"], aika(8, 15).replace(second=30))
        self.assertEqual(k["adif_lisakentat"], {"MY_SIG": "xyz"})

    def test_edestakaisin(self):
        y = kirjaus(self.a, "OH8BBB", aika(8), tulos="osittain", kommentti="Häiriö", rst_lahetetty="59")
        teksti = adif.vie_adif(Yhteys.objects.filter(pk=y.pk))
        tietueet = adif.jasenna_adi(teksti.encode("utf-8"))
        self.assertEqual(len(tietueet), 1)
        k, virheet = adif.tietue_kirjaukseksi(tietueet[0])
        self.assertEqual(virheet, [])
        self.assertEqual(k["tulos"], "osittain")
        self.assertEqual(k["kommentti"], "Häiriö")
        self.assertEqual(k["vasta_kutsu"], "OH8BBB")
        self.assertEqual(k["taajuus_mhz"], Decimal("3.6"))
        self.assertEqual(tietueet[0]["MY_GRIDSQUARE"], "KP20le")

    def test_csv(self):
        teksti = "aika;kutsu;taajuus;lahetelaji;tulos\n2027-03-14T08:30Z;OH8BBB;3,6;SSB;ei\n"
        tietueet = adif.jasenna_csv(teksti)
        k, virheet = adif.tietue_kirjaukseksi(tietueet[0])
        self.assertEqual(virheet, [])
        self.assertEqual(k["tulos"], "ei")
        self.assertEqual(k["aika_alku"], aika(8, 30))
        self.assertEqual(k["taajuus_mhz"], Decimal("3.6"))
