import io
import json
import shutil
import tempfile
from datetime import timedelta

from django.test import TestCase, override_settings
from openpyxl import load_workbook

from harjoitukset.models import Viestiperusteet
from suunnittelu import eteneminen
from suunnittelu.models import Viestiikkuna, Viestisuunnitelma

from .apu import perusta

MEDIA = tempfile.mkdtemp()


@override_settings(OTP_PAKOLLINEN=False, MEDIA_ROOT=MEDIA)
class SuunnitteluTestit(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def setUp(self):
        self.h, self.a, self.b, self.johtaja, self.op_a, self.op_b = perusta()
        self.client.post("/tili/kirjaudu/", {"tunnus": "johtaja", "salasana": "salasana-123456"})
        self.client.post("/suunnittelu/testi/", {"nimi": "Testisuunnitelma"})
        self.s = Viestisuunnitelma.objects.get()
        self.url = f"/suunnittelu/testi/{self.s.pk}/"

    def ikkuna(self, polku="ikkuna/", **kentat):
        runko = {"alku": "2027-03-14T08:00:00Z", "loppu": "2027-03-14T10:00:00Z", "taajuus": 3.643, "laji": "SSB",
                 "alilaji": "LSB", "kaytto": "Pääpuhe", "johtoasema": self.a.pk, "asemat": [self.b.pk], **kentat}
        return self.client.post(self.url + polku, json.dumps(runko), content_type="application/json")

    def test_etenemismalli(self):
        f = eteneminen.fof2_arvio("talvi", 120)
        self.assertEqual(len(f), 24)
        self.assertGreater(max(f), min(f) * 1.5)  # päivä selvästi yötä korkeampi
        self.assertAlmostEqual(eteneminen.muf(5.0, 0), 5.0)
        self.assertGreater(eteneminen.muf(5.0, 600), 7)
        self.assertEqual(eteneminen.kausi_kuukaudesta(3), "kevat")

    def test_vain_johto(self):
        self.client.logout()
        self.client.post("/tili/kirjaudu/", {"tunnus": "opa", "salasana": "salasana-123456"})
        self.assertEqual(self.client.get("/suunnittelu/testi/").status_code, 403)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.assertEqual(self.ikkuna().status_code, 403)

    def test_suunnitelma_ja_editori(self):
        self.assertEqual(self.s.nimi, "Testisuunnitelma")
        self.assertEqual(self.s.kausi, "kevat")
        self.assertEqual(len(self.s.fof2), 24)
        r = self.client.get(self.url)
        self.assertContains(r, 'id="kaavio"')
        self.assertContains(r, "suunnitelma-data")
        self.assertContains(r, "ALFA")

    def test_ikkuna_luonti_muokkaus_poisto(self):
        r = self.ikkuna()
        self.assertEqual(r.status_code, 200, r.content)
        d = r.json()["ikkuna"]
        self.assertEqual(d["johtoasema"], self.a.pk)
        self.assertEqual(d["asemat"], [self.b.pk])
        i = Viestiikkuna.objects.get()
        self.assertEqual(i.osallistujat_teksti(), "BRAVO")
        self.assertGreater(i.tarkasteluvali(), 300)  # Helsinki–Oulu
        r = self.ikkuna(f"ikkuna/{i.pk}/", taajuus=5.3725, asemat=[])
        self.assertEqual(r.status_code, 200)
        i.refresh_from_db()
        self.assertEqual(float(i.taajuus_mhz), 5.3725)
        self.assertEqual(i.osallistujat_teksti(), "kaikki")
        # loppu ennen alkua hylätään
        self.assertEqual(self.ikkuna(loppu="2027-03-14T07:00:00Z").status_code, 400)
        r = self.client.post(self.url + f"ikkuna/{i.pk}/", json.dumps({"poista": True}), content_type="application/json")
        self.assertEqual(r.json(), {"poistettu": i.pk})
        self.assertFalse(Viestiikkuna.objects.exists())

    def test_varoitus_ja_taulukko(self):
        self.ikkuna(taajuus=25.0, kaytto="Liian korkea")
        self.ikkuna(taajuus=145.5, laji="FM", kaytto="VHF", johtoasema="", asemat=[])
        i = Viestiikkuna.objects.get(kaytto="Liian korkea")
        self.assertTrue(self.s.tarkista(i))
        self.assertFalse(self.s.tarkista(Viestiikkuna.objects.get(kaytto="VHF")))  # VHF:ää ei arvioida
        r = self.client.get(self.url + "taulukko/")
        self.assertContains(r, "varoitus")
        self.assertContains(r, "K1")
        self.assertContains(r, "K2")

    def test_excel_ja_julkaisu(self):
        self.ikkuna()
        r = self.client.get(self.url + "vienti.xlsx")
        self.assertEqual(r.status_code, 200)
        kirja = load_workbook(io.BytesIO(r.content))
        for nimi in ("Yleistä", "Taajuudet", "Yhteysaikataulu", "Etenemisarvio"):
            self.assertIn(nimi, kirja.sheetnames)
        r = self.client.post(self.url + "julkaise/", {"muutokset": "Eka"})
        self.assertEqual(r.status_code, 302)
        vp = Viestiperusteet.objects.get()
        self.assertEqual(vp.versio, 1)
        self.assertIn("3.643", json.dumps(vp.sisalto, default=str))

    def test_toista_paivat(self):
        self.s.loppu = self.s.alku + timedelta(days=3)
        self.s.save()
        self.ikkuna(alku=self.s.alku.isoformat(), loppu=(self.s.alku + timedelta(hours=2)).isoformat())
        self.client.post(self.url + "toista/")
        self.assertEqual(self.s.ikkunat.count(), 3)
        self.assertEqual(self.s.ikkunat.filter(johtoasema=self.a).count(), 3)
        self.client.post(self.url + "toista/")  # ei tuplia
        self.assertEqual(self.s.ikkunat.count(), 3)
