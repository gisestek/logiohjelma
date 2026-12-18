import io
import shutil
import tempfile
from pathlib import Path

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from openpyxl import Workbook
from PIL import Image

from harjoitukset.models import Kuva, Radio, Tarkistuskohta, Viestiperusteet, Vuoro, Vuoronvaihto
from tiedotteet.models import Tiedote

from .apu import perusta

TMP = tempfile.mkdtemp()


def kuvatiedosto(nimi="kuva.jpg"):
    b = io.BytesIO()
    Image.new("RGB", (800, 600), (30, 120, 200)).save(b, "JPEG")
    return SimpleUploadedFile(nimi, b.getvalue(), content_type="image/jpeg")


def excel():
    wb = Workbook()
    ws = wb.active
    ws.title = "Taajuudet"
    ws.append(["Kanava", "Taajuus MHz", "Laji"])
    ws.append(["K1", 3.643, "SSB"])
    ws.merge_cells("A4:C4")
    ws["A4"] = "Varataajuudet"
    ws2 = wb.create_sheet("Kutsut")
    ws2.append(["Asema", "Kutsu"])
    b = io.BytesIO()
    wb.save(b)
    return SimpleUploadedFile("vp.xlsx", b.getvalue())


@override_settings(OTP_PAKOLLINEN=False, MEDIA_ROOT=Path(TMP))
class LisaysTestit(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TMP, ignore_errors=True)

    def setUp(self):
        self.h, self.a, self.b, self.johtaja, self.op_a, self.op_b = perusta()

    def kirjaudu(self, tunnus):
        self.client.post("/tili/kirjaudu/", {"tunnus": tunnus, "salasana": "salasana-123456"})

    def test_harjoituksen_valinta_ja_poistuminen(self):
        self.kirjaudu("opa")
        self.assertRedirects(self.client.get("/"), "/harjoitukset/", fetch_redirect_response=False)
        self.client.get("/harjoitukset/testi/")
        self.assertRedirects(self.client.get("/"), "/h/testi/loki/", fetch_redirect_response=False)
        self.client.post("/harjoitukset/poistu/")
        self.assertRedirects(self.client.get("/"), "/harjoitukset/", fetch_redirect_response=False)

    def test_asemakortti(self):
        self.kirjaudu("opa")
        url = f"/harjoitukset/testi/asemat/{self.a.pk}/kortti/"
        self.assertEqual(self.client.get(url).status_code, 200)
        data = {
            "perus-radio_lisalaitteet": "Viritin", "perus-antenni_masto": "", "perus-antenni_pystytys": "", "perus-syotto_varaosat": "",
            "sahko-lahde": "akku", "sahko-jannite_virta": "", "sahko-kulutus": "", "sahko-liittimet": "PowerPole",
            "sahko-sulakkeet": "", "sahko-maadoitus": "", "sahko-aggregaatti": "",
            "suunnitelma-taajuudet": "3.643", "suunnitelma-vastaasemat": "", "suunnitelma-aikataulu": "", "suunnitelma-varayhteydet": "",
            "havainto-toimi": "NVIS", "havainto-ongelmat": "", "havainto-hairiot": "", "havainto-saa": "", "havainto-varusteet": "", "havainto-ensi_kerralla": "",
        }
        for etuliite in ("radio", "antenni", "syotto", "akku"):
            data.update({f"{etuliite}-TOTAL_FORMS": "1", f"{etuliite}-INITIAL_FORMS": "0", f"{etuliite}-MIN_NUM_FORMS": "0", f"{etuliite}-MAX_NUM_FORMS": "1000"})
        data.update({"radio-0-malli": "Icom IC-7300", "radio-0-lahetelajit": ["SSB", "CW", "FT8"], "radio-0-alueet": ["80m", "40m"], "antenni-0-laji": "dipoli"})
        r = self.client.post(url, data)
        self.assertEqual(r.status_code, 302, r.content[:3000] if r.status_code != 302 else "")
        radio = Radio.objects.get(asema=self.a)
        self.assertEqual(radio.nro, "R1")
        self.assertEqual(radio.lahetelajit, "SSB, CW, FT8")
        self.assertEqual(self.a.sahko.liittimet, "PowerPole")
        self.assertContains(self.client.get(f"/harjoitukset/testi/asemat/{self.a.pk}/"), "Icom IC-7300")

    def test_kuvat(self):
        self.kirjaudu("opa")
        r = self.client.post(
            f"/harjoitukset/testi/asemat/{self.a.pk}/kuvat/",
            {"kuvat": [kuvatiedosto("a.jpg"), kuvatiedosto("b.jpg")], "kuvaus": "Antenni"},
        )
        self.assertEqual(r.status_code, 302)
        self.assertEqual(Kuva.objects.filter(asema=self.a).count(), 2)
        k = Kuva.objects.first()
        self.assertTrue(k.pienoiskuva)
        self.assertEqual(self.client.get(k.pienoiskuva.url).status_code, 200)
        self.client.post("/tili/ulos/")
        self.assertEqual(self.client.get(k.tiedosto.url).status_code, 302)  # vain kirjautuneille

    def test_yhteysvalit(self):
        Radio.objects.create(asema=self.a, malli="X", lahetelajit="SSB, CW, VARA HF")
        Radio.objects.create(asema=self.b, malli="Y", lahetelajit="ssb, VARA HF")
        self.kirjaudu("opa")
        r = self.client.get("/h/testi/matriisi/")
        self.assertContains(r, "539 km")
        self.assertContains(r, "SSB, VARA HF")

    def test_viestiperusteet(self):
        self.kirjaudu("opa")
        r = self.client.post("/harjoitukset/testi/viestiperusteet/", {"tiedosto": excel()})
        self.assertEqual(r.status_code, 403)
        self.client.post("/tili/ulos/")
        self.kirjaudu("johtaja")
        self.client.post("/harjoitukset/testi/viestiperusteet/", {"tiedosto": excel(), "muutokset": "eka"})
        self.client.post("/harjoitukset/testi/viestiperusteet/", {"tiedosto": excel(), "muutokset": "toka"})
        vp = Viestiperusteet.objects.get(versio=2)
        self.assertEqual([v["nimi"] for v in vp.sisalto], ["Taajuudet", "Kutsut"])
        self.assertEqual(vp.sisalto[0]["rivit"][1][1]["t"], "3,643")
        self.assertEqual(vp.sisalto[0]["rivit"][3][0]["cs"], 3)
        r = self.client.get("/harjoitukset/testi/viestiperusteet/")
        self.assertContains(r, "Varataajuudet")
        self.assertContains(r, "Versio 2")
        self.assertEqual(self.client.get("/harjoitukset/testi/viestiperusteet/v1/lataa/").status_code, 200)

    def test_vuoronvaihto(self):
        self.kirjaudu("opa")
        url = f"/harjoitukset/testi/asemat/{self.a.pk}/vuoronvaihto/"
        self.client.post(url, {"aika": "2027-03-14T08:00", "paivystaja": self.op_a.pk})
        kohdat = list(Tarkistuskohta.objects.filter(harjoitus=self.h))
        self.assertEqual(len(kohdat), len(Tarkistuskohta.OLETUKSET))
        data = {"aika": "2027-03-14T12:00", "paivystaja_nimi": "OH8ABC", "siirtyvat_tiedot": "Akku 60 %"}
        data.update({f"kohta_{k.pk}": "on" for k in kohdat[:-1]})
        self.client.post(url, data)
        vuorot = list(Vuoro.objects.filter(asema=self.a).order_by("alku"))
        self.assertEqual(len(vuorot), 2)
        self.assertEqual(vuorot[0].kesto_h, 4.0)
        self.assertIsNone(vuorot[1].loppu)
        vaihto = Vuoronvaihto.objects.latest("aika")
        self.assertEqual(len(vaihto.tarkistamatta), 1)
        self.assertContains(self.client.get(f"/harjoitukset/testi/asemat/{self.a.pk}/"), "OH8ABC")

    def test_tiedotteet(self):
        self.kirjaudu("johtaja")
        self.client.post("/tiedotteet/testi/", {"otsikko": "Kaikille", "teksti": "Hei"})
        self.client.post("/tiedotteet/testi/", {"otsikko": "Vain Bravo", "kiireellinen": "on", "asemat": [self.b.pk]})
        self.client.post("/tili/ulos/")
        self.kirjaudu("opa")
        self.client.get("/harjoitukset/testi/")
        self.assertEqual(self.client.get("/tiedotteet/testi/lukemattomat.json").json()["lkm"], 1)
        r = self.client.get("/tiedotteet/testi/")
        self.assertContains(r, "Kaikille")
        self.assertNotContains(r, "Vain Bravo")
        self.client.post("/tili/ulos/")
        self.kirjaudu("opb")
        r = self.client.get("/harjoitukset/testi/")
        self.assertContains(r, "Vain Bravo")  # kiireellinen näkyy kaikilla sivuilla
        t = Tiedote.objects.get(otsikko="Vain Bravo")
        self.client.post(f"/tiedotteet/testi/{t.pk}/kuittaa/")
        self.assertEqual(self.client.get("/tiedotteet/testi/lukemattomat.json").json()["lkm"], 1)
        self.client.post("/tili/ulos/")
        self.kirjaudu("johtaja")
        r = self.client.get("/tiedotteet/testi/")
        self.assertContains(r, "Luettu 1/1")  # Bravon tiedote: opb kuittasi
        self.assertContains(r, "Luettu 1/3")  # kaikille: vain lähettäjä


@override_settings(OTP_PAKOLLINEN=False, MEDIA_ROOT=Path(TMP))
class OperointiTestit(TestCase):
    def setUp(self):
        self.h, self.a, self.b, self.johtaja, self.op_a, self.op_b = perusta()
        self.client.post("/tili/kirjaudu/", {"tunnus": "opa", "salasana": "salasana-123456"})

    def test_operointitila(self):
        # Toisen aseman operointi ei onnistu
        self.assertEqual(self.client.post(f"/operointi/aloita/{self.b.pk}/").status_code, 403)
        self.client.post(f"/operointi/aloita/{self.a.pk}/")
        self.assertRedirects(self.client.get("/"), "/operointi/", fetch_redirect_response=False)
        self.assertRedirects(self.client.get("/h/testi/kirjaa/"), "/operointi/", fetch_redirect_response=False)
        r = self.client.get("/operointi/")
        self.assertContains(r, "ALFA · OH2AAA")
        self.assertContains(r, "Tarkistuslista")  # näkyy myös ensimmäisen vuoron aloituksessa
        self.assertNotContains(r, ">Asemat<")
        # Kirjaus menee aina aktiiviselle asemalle, vaikka lomakkeella yritettäisiin toista
        self.client.post("/operointi/", {
            "asema": self.b.pk, "aika_alku": "2027-03-14T08:00:00", "vasta_kutsu": "OH8BBB",
            "taajuus_mhz": "3.6", "lahetelaji": "SSB", "tulos": "onnistui",
        })
        from loki.models import Yhteys

        self.assertEqual(Yhteys.objects.count(), 0)
        self.client.post("/operointi/", {
            "asema": self.a.pk, "aika_alku": "2027-03-14T08:00:00", "vasta_kutsu": "OH8BBB",
            "taajuus_mhz": "3.6", "lahetelaji": "SSB", "tulos": "onnistui",
        })
        self.assertEqual(Yhteys.objects.get().asema, self.a)
        # Operointitilan lokissa vain oman aseman lähtevät kirjaukset, ei vasta-aseman kirjauksia
        from datetime import datetime, timezone as tz

        Yhteys.objects.create(
            harjoitus=self.a.harjoitus, asema=self.b, vasta_kutsu="OH2AAA", taajuus_mhz="3.6", lahetelaji="SSB",
            aika_alku=datetime(2027, 3, 14, 8, 1, tzinfo=tz.utc), kommentti="SAAPUVA",
        )
        r = self.client.get("/h/testi/loki/")
        self.assertContains(r, "OH8BBB")
        self.assertNotContains(r, "SAAPUVA")
        self.assertNotContains(self.client.get("/operointi/"), "SAAPUVA")
        self.client.post("/operointi/lopeta/")
        self.assertRedirects(self.client.get("/"), "/h/testi/loki/", fetch_redirect_response=False)

    def test_vuoron_aloitus_tallentaa_tarkistuslistan(self):
        self.client.post(f"/harjoitukset/testi/asemat/{self.a.pk}/vuoronvaihto/", {"aika": "2027-03-14T08:00", "paivystaja": self.op_a.pk})
        self.assertEqual(len(Vuoronvaihto.objects.get().kohdat), len(Tarkistuskohta.OLETUKSET))
