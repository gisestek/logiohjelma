from decimal import Decimal

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django_otp.oath import totp
from django_otp.plugins.otp_totp.models import TOTPDevice

from loki.models import Tuonti, Yhteys

from .apu import aika, perusta
from .test_loki import ESIMERKKI_ADIF


@override_settings(OTP_PAKOLLINEN=False)
class NakymaTestit(TestCase):
    def setUp(self):
        self.h, self.a, self.b, self.johtaja, self.op_a, self.op_b = perusta()

    def kirjaudu(self, tunnus="opa"):
        r = self.client.post("/tili/kirjaudu/", {"tunnus": tunnus, "salasana": "salasana-123456"})
        self.assertEqual(r.status_code, 302)

    def test_kirjautuminen_vaaditaan(self):
        r = self.client.get("/h/testi/loki/")
        self.assertRedirects(r, "/tili/kirjaudu/?next=/h/testi/loki/", fetch_redirect_response=False)
        self.assertEqual(self.client.get("/terveys/").status_code, 200)

    def test_csp_otsake(self):
        r = self.client.get("/tili/kirjaudu/")
        self.assertIn("default-src 'self'", r["Content-Security-Policy"])

    def test_lukitus(self):
        for _ in range(5):
            self.client.post("/tili/kirjaudu/", {"tunnus": "opa", "salasana": "vaara"})
        r = self.client.post("/tili/kirjaudu/", {"tunnus": "opa", "salasana": "salasana-123456"})
        self.assertEqual(r.status_code, 429)

    def test_kirjaus_ja_oikeudet(self):
        self.kirjaudu("opa")
        r = self.client.get("/h/testi/kirjaa/")
        self.assertContains(r, "ALFA")
        self.assertNotContains(r, '<option value="%d"' % self.b.pk)
        r = self.client.post("/h/testi/kirjaa/", {
            "asema": self.a.pk, "aika_alku": "2027-03-14T08:00:00", "vasta_kutsu": "oh8bbb",
            "taajuus_mhz": "3.6", "lahetelaji": "SSB", "tulos": "ei",
        })
        self.assertEqual(r.status_code, 302, getattr(r, "context", None) and r.context["lomake"].errors)
        y = Yhteys.objects.get()
        self.assertEqual(y.vasta_asema, self.b)
        self.assertEqual(y.muutokset.count(), 1)
        # Toisen aseman operaattori ei voi muokata
        self.client.post("/tili/ulos/")
        self.kirjaudu("opb")
        self.assertEqual(self.client.get(f"/yhteys/{y.pk}/").status_code, 403)
        # Loki- ja karttanäkymät
        self.assertContains(self.client.get("/h/testi/loki/?tila=epaonnistui"), "OH8BBB")
        data = self.client.get("/h/testi/kartta.json").json()
        self.assertEqual(data["yhteydet"][0]["tila"], "epaonnistui")
        self.assertEqual(self.client.get("/h/testi/kartta/").status_code, 200)
        self.assertEqual(self.client.get("/h/testi/matriisi/").status_code, 200)
        r = self.client.get("/h/testi/vienti.adi")
        self.assertIn(b"<QSO_COMPLETE:1>N", r.content)

    def test_tuonti(self):
        self.kirjaudu("opa")
        r = self.client.post("/h/testi/tuonti/", {
            "asema": self.a.pk, "tiedosto": SimpleUploadedFile("loki.adi", ESIMERKKI_ADIF),
        })
        t = Tuonti.objects.get()
        self.assertRedirects(r, f"/h/testi/tuonti/{t.pk}/", fetch_redirect_response=False)
        self.assertEqual(Yhteys.objects.count(), 0)
        self.client.post(f"/h/testi/tuonti/{t.pk}/", {})
        self.assertEqual(Yhteys.objects.count(), 2)
        self.assertEqual(Yhteys.objects.filter(tulos="ei").count(), 1)
        # Sama tiedosto uudelleen: kaksoiskappaleet ohitetaan
        self.client.post("/h/testi/tuonti/", {"asema": self.a.pk, "tiedosto": SimpleUploadedFile("loki.adi", ESIMERKKI_ADIF)})
        t2 = Tuonti.objects.latest("pk")
        self.client.post(f"/h/testi/tuonti/{t2.pk}/", {})
        self.assertEqual(Yhteys.objects.count(), 2)

    def test_asema_koordinaatilla(self):
        self.kirjaudu("johtaja")
        r = self.client.post("/harjoitukset/testi/asemat/uusi/", {
            "tunnus": "CHARLIE", "kutsut": "oh6ccc", "koordinaatti": "35W MN 12345 67890",
        })
        self.assertEqual(r.status_code, 302)
        r = self.client.get("/harjoitukset/koordinaatti/?q=KP20le")
        self.assertEqual(r.json()["lokaattori"], "KP20le")


class OtpTestit(TestCase):
    def setUp(self):
        self.h, self.a, self.b, self.johtaja, self.op_a, self.op_b = perusta()

    def test_pakollinen_kayttoonotto_ja_kirjautuminen(self):
        self.client.post("/tili/kirjaudu/", {"tunnus": "opa", "salasana": "salasana-123456"})
        r = self.client.get("/h/testi/loki/")
        self.assertRedirects(r, "/tili/kaksivaiheinen/", fetch_redirect_response=False)
        self.client.get("/tili/kaksivaiheinen/")
        laite = TOTPDevice.objects.get(user=self.op_a)
        koodi = "%06d" % totp(laite.bin_key)
        self.client.post("/tili/kaksivaiheinen/", {"koodi": koodi})
        laite.refresh_from_db()
        self.assertTrue(laite.confirmed)
        self.assertEqual(self.client.get("/h/testi/loki/").status_code, 200)
        # Uusi kirjautuminen vaatii koodin
        self.client.post("/tili/ulos/")
        r = self.client.post("/tili/kirjaudu/", {"tunnus": "opa", "salasana": "salasana-123456"})
        self.assertRedirects(r, "/tili/vahvista/", fetch_redirect_response=False)
        self.assertEqual(self.client.get("/h/testi/loki/").status_code, 302)
        laite.refresh_from_db()
        laite.last_t = -1
        laite.save()
        r = self.client.post("/tili/vahvista/", {"koodi": "%06d" % totp(laite.bin_key)})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(self.client.get("/h/testi/loki/").status_code, 200)


@override_settings(OTP_PAKOLLINEN=False)
class KarttatiedostoTestit(TestCase):
    def test_range(self):
        import tempfile
        from pathlib import Path

        perusta()
        with tempfile.TemporaryDirectory() as d:
            Path(d, "kartta.pmtiles").write_bytes(bytes(range(256)) * 4)
            with self.settings(KARTTA_DIR=Path(d)):
                self.client.post("/tili/kirjaudu/", {"tunnus": "opa", "salasana": "salasana-123456"})
                r = self.client.get("/karttatiilet/kartta.pmtiles", HTTP_RANGE="bytes=10-19")
                self.assertEqual(r.status_code, 206)
                self.assertEqual(b"".join(r.streaming_content), bytes(range(10, 20)))
                self.assertEqual(r["Content-Range"], "bytes 10-19/1024")
                self.assertEqual(self.client.get("/karttatiilet/../settings.py").status_code, 404)
