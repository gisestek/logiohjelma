import io

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from openpyxl import load_workbook

from harjoitukset.models import Antenni, Radio
from loki import vahvistus
from loki.models import Tuonti, Yhteys, YhteysMuutos
from ohjeet.models import Ohjesivu

from .apu import aika, perusta

ADI = b"""<ADIF_VER:5>3.1.4 <EOH>
<CALL:6>OH8BBB <QSO_DATE:8>20270314 <TIME_ON:4>0900 <FREQ:5>3.643 <MODE:3>SSB <EOR>
<CALL:6>OH8BBB <QSO_DATE:8>20270314 <TIME_ON:4>0910 <FREQ:5>7.055 <MODE:2>CW <EOR>
<CALL:5>K1ABC <QSO_DATE:8>20190101 <TIME_ON:4>1200 <FREQ:6>14.200 <MODE:3>SSB <EOR>
"""


def kirjaus(asema, kutsu, h, m=0, **kw):
    y = Yhteys.objects.create(
        harjoitus=asema.harjoitus, asema=asema, vasta_kutsu=kutsu, taajuus_mhz="3.643", lahetelaji="SSB",
        aika_alku=aika(h, m), **kw,
    )
    vahvistus.kasittele(y)
    return y


@override_settings(OTP_PAKOLLINEN=False)
class Vaihe4Testit(TestCase):
    def setUp(self):
        self.h, self.a, self.b, self.johtaja, self.op_a, self.op_b = perusta()

    def kirjaudu(self, tunnus):
        self.client.post("/tili/kirjaudu/", {"tunnus": tunnus, "salasana": "salasana-123456"})

    def test_kirjaus_oletukset_viimeksi_kaytetyista(self):
        self.kirjaudu("opa")
        r1 = Radio.objects.create(asema=self.a, malli="Icom IC-7300")
        an = Antenni.objects.create(asema=self.a, laji="nvis", lanka_suunta_ast=90)
        kirjaus(self.a, "OH8BBB", 8, teho_w=50, kaytetty_radio=r1, kaytetty_antenni=an)
        r = self.client.get(f"/h/testi/kirjaa/?asema={self.a.pk}")
        self.assertContains(r, f'<option value="{r1.pk}" selected>')
        self.assertContains(r, f'<option value="{an.pk}" selected>')
        self.assertContains(r, 'value="50.0"')
        self.assertContains(r, "/ohjeet/kirjaus/")
        # Tallennus kopioi laitteen nimen tekstikenttään (ADIF MY_RIG)
        self.assertEqual(Yhteys.objects.get().radio, "R1 Icom IC-7300")
        # Toisen aseman laitetta ei voi valita
        rb = Radio.objects.create(asema=self.b, malli="Yaesu")
        r = self.client.post("/h/testi/kirjaa/", {
            "asema": self.a.pk, "aika_alku": "2027-03-14T09:00:00", "vasta_kutsu": "OH8BBB",
            "taajuus_mhz": "3.6", "lahetelaji": "SSB", "tulos": "onnistui", "kaytetty_radio": rb.pk,
        })
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Yhteys.objects.count(), 1)

    def test_massapoisto_vain_johdolle(self):
        y1 = kirjaus(self.a, "OH8BBB", 8)
        kirjaus(self.a, "K1ABC", 9)
        vasta = kirjaus(self.b, "OH2AAA", 8)
        vasta.refresh_from_db()
        self.assertIsNotNone(vasta.pari_id)
        self.kirjaudu("opa")
        self.assertEqual(self.client.post("/h/testi/loki/poista/", {"valittu": [y1.pk]}).status_code, 403)
        self.client.post("/tili/ulos/")
        self.kirjaudu("johtaja")
        self.assertContains(self.client.get("/h/testi/loki/"), "Poista kaikki suodatetut (3)")
        self.client.post("/h/testi/loki/poista/", {"valittu": [y1.pk]})
        self.assertFalse(Yhteys.objects.filter(pk=y1.pk).exists())
        vasta.refresh_from_db()
        self.assertIsNone(vasta.pari_id)
        self.assertTrue(YhteysMuutos.objects.filter(toiminto="poisto", yhteys_nro=y1.pk).exists())
        # Kaikki suodatetut: vain K1ABC
        self.client.post("/h/testi/loki/poista/", {"kaikki": "1", "kysely": "kutsu=K1ABC"})
        self.assertEqual(list(Yhteys.objects.values_list("vasta_kutsu", flat=True)), ["OH2AAA"])

    def test_tuonnin_kumoaminen(self):
        self.kirjaudu("opa")
        r = self.client.post("/h/testi/tuonti/", {"asema": self.a.pk, "tiedosto": SimpleUploadedFile("vanha.adi", ADI)})
        t = Tuonti.objects.get()
        self.client.post(f"/h/testi/tuonti/{t.pk}/", {"kaksoiskappaleet": "ohita"})
        self.assertEqual(Yhteys.objects.filter(tuonti=t).count(), 3)
        kirjaus(self.a, "OH8BBB", 7)  # käsin kirjattu jää
        r = self.client.get("/h/testi/tuonti/")
        self.assertContains(r, "Kumoa tuonti")
        self.client.post(f"/h/testi/tuonti/{t.pk}/kumoa/")
        self.assertEqual(Yhteys.objects.count(), 1)
        t.refresh_from_db()
        self.assertEqual(t.tila, Tuonti.Tila.KUMOTTU)
        # Toinen käyttäjä ei voi kumota toisen tuontia
        t2 = Tuonti.objects.create(harjoitus=self.h, asema=self.a, kayttaja=self.op_a, tiedostonimi="x.adi", muoto="adif",
                                   tila=Tuonti.Tila.TALLENNETTU)
        self.client.post("/tili/ulos/")
        self.kirjaudu("opb")
        self.assertEqual(self.client.post(f"/h/testi/tuonti/{t2.pk}/kumoa/").status_code, 403)

    def test_excel_viennit_ja_tulostus(self):
        Radio.objects.create(asema=self.a, malli="Icom IC-7300", lahetelajit="SSB, CW")
        Antenni.objects.create(asema=self.a, laji="dipoli", lanka_suunta_ast=45, pituus_m=40)
        kirjaus(self.a, "OH8BBB", 8)
        kirjaus(self.b, "OH2AAA", 8)
        self.kirjaudu("opa")
        self.assertEqual(self.client.get("/harjoitukset/testi/vienti.xlsx").status_code, 403)
        r = self.client.get("/h/testi/vienti.xlsx")
        self.assertEqual(r.status_code, 200)
        wb = load_workbook(io.BytesIO(r.content))
        self.assertEqual(wb["Loki"].max_row, 3)
        r = self.client.get("/harjoitukset/testi/asemakortit/")
        self.assertContains(r, "Asemakortti: ALFA")
        self.assertContains(r, "Asemakortti: BRAVO")
        self.assertContains(r, "lanka 45°–225°")
        self.client.post("/tili/ulos/")
        self.kirjaudu("johtaja")
        r = self.client.get("/harjoitukset/testi/vienti.xlsx")
        self.assertEqual(r.status_code, 200)
        wb = load_workbook(io.BytesIO(r.content))
        for lehti in ("Harjoitus", "Asemat", "Radiot", "Antennit", "Loki", "Yhteysvälit", "Tiedotteet", "Vuoronvaihdot"):
            self.assertIn(lehti, wb.sheetnames)
        self.assertEqual(wb["Antennit"].cell(2, 1).value, "ALFA")
        valit = wb["Yhteysvälit"]
        self.assertEqual(valit.cell(2, 6).value, "vahvistettu")

    def test_ohjeet(self):
        self.assertTrue(Ohjesivu.objects.filter(tunnus="kirjaus").exists())
        self.kirjaudu("opa")
        r = self.client.get("/ohjeet/kirjaus/")
        self.assertContains(r, 'id="tulos"')
        self.assertNotContains(r, "/ohjeet/kirjaus/muokkaa/")
        self.assertEqual(self.client.get("/ohjeet/kirjaus/muokkaa/").status_code, 403)
        self.client.post("/tili/ulos/")
        self.kirjaudu("johtaja")
        r = self.client.post("/ohjeet/kirjaus/muokkaa/", {
            "tunnus": "kirjaus", "otsikko": "Kirjaus", "jarjestys": 20,
            "sisalto": "## Uusi {#uusi}\nTeksti <script>alert(1)</script> [linkki](javascript:alert(1))",
        })
        self.assertEqual(r.status_code, 302)
        r = self.client.get("/ohjeet/kirjaus/")
        self.assertContains(r, 'id="uusi"')
        self.assertNotContains(r, "<script>alert")
        self.assertNotContains(r, 'href="javascript')
