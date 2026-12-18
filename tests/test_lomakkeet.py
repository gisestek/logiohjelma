from django.test import TestCase, override_settings

from lomakkeet.models import Energiakirjaus, Hatailmoitus, Operaattorimerkinta

from .apu import perusta


@override_settings(OTP_PAKOLLINEN=False)
class LomakeTestit(TestCase):
    def setUp(self):
        self.h, self.a, self.b, self.johtaja, self.op_a, self.op_b = perusta()
        self.client.post("/tili/kirjaudu/", {"tunnus": "opa", "salasana": "salasana-123456"})

    def test_hakemisto_ja_tulostus(self):
        r = self.client.get("/lomakkeet/testi/")
        for teksti in ("Energiankulutuksen seuranta", "Kuuluvuuskartoitus", "Hätäilmoituksen", "Asemapäiväkirja", "Operaattoripäiväkirja"):
            self.assertContains(r, teksti)
        r = self.client.get(f"/lomakkeet/testi/tulosta/?kansi=1&asema={self.a.pk}&sivuja=2")
        self.assertContains(r, "Asemavihko")
        self.assertContains(r, 'class="a5"', count=(3 + 4) * 2)  # energia 3 versiota + 4 muuta, 2 sivua kutakin
        self.assertContains(r, "ALFA")
        for laji in ("energia", "kuuluvuus", "hata", "asemapaivakirja", "operaattori"):
            self.assertEqual(self.client.get(f"/lomakkeet/testi/{laji}/").status_code, 200)
            self.assertEqual(self.client.get(f"/lomakkeet/testi/{laji}/uusi/").status_code, 200)

    def test_energia_ja_kulutus(self):
        for aika, tunnit, tankattu in (("2027-03-14T08:00", "100", ""), ("2027-03-14T12:00", "104", "4")):
            r = self.client.post("/lomakkeet/testi/energia/uusi/", {
                "asema": self.a.pk, "aika": aika, "lahde": "aggregaatti", "laite": "Honda", "kayntitunnit": tunnit,
                "tankattu_l": tankattu,
            })
            self.assertEqual(r.status_code, 302, r.content[:2000])
        self.assertEqual(Energiakirjaus.objects.count(), 2)
        r = self.client.get("/lomakkeet/testi/energia/")
        rivi = r.context["yhteenveto"]["rivit"][0]
        self.assertEqual((rivi["tankattu"], rivi["kayty_h"], rivi["l_h"]), (4, 4, 1))
        # Toisen aseman lomaketta ei voi täyttää
        r = self.client.post("/lomakkeet/testi/energia/uusi/", {"asema": self.b.pk, "aika": "2027-03-14T08:00", "lahde": "akusto"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Energiakirjaus.objects.count(), 2)

    def test_hatailmoitus_tarkistukset(self):
        perus = {"asema": self.a.pk, "vastaanotettu": "2027-03-14T08:00", "vastaanottotapa": "radio", "ilmoittaja": "OH8BBB",
                 "tapahtuma": "Kaatuminen", "sijainti": "Risteys"}
        r = self.client.post("/lomakkeet/testi/hata/uusi/", {**perus, "valitetty": "2027-03-14T08:05"})
        self.assertEqual(r.status_code, 200)  # välitetty ilman vastaanottajaa
        self.client.post("/lomakkeet/testi/hata/uusi/", {**perus, "valitetty": "2027-03-14T08:05", "valitetty_kenelle": "LAPPI",
                                                         "takaisinluku_ok": "on"})
        ilm = Hatailmoitus.objects.get()
        self.assertEqual(ilm.numero, "H1")
        self.assertEqual(ilm.viive_min, 5)
        self.assertIn("vastaanottajan toisto puuttuu", ilm.tarkistuspuutteet)
        self.assertContains(self.client.get("/lomakkeet/testi/hata/"), "puuttuu takaisinluku, toisto tai kuittaus")

    def test_operaattoripaivakirja_omat(self):
        r = self.client.post("/lomakkeet/testi/operaattori/uusi/", {
            "kayttaja": self.op_b.pk, "alku": "2027-03-14T08:00", "loppu": "2027-03-14T10:00", "toiminta": "uni",
        })
        self.assertEqual(r.status_code, 200)  # toisen tunnukselle ei voi kirjata
        self.client.post("/lomakkeet/testi/operaattori/uusi/", {
            "kayttaja": self.op_a.pk, "alku": "2027-03-14T08:00", "loppu": "2027-03-14T10:00", "toiminta": "uni",
        })
        m = Operaattorimerkinta.objects.get()
        self.assertEqual(m.kesto_h, 2.0)
        self.client.post("/tili/ulos/")
        self.client.post("/tili/kirjaudu/", {"tunnus": "opb", "salasana": "salasana-123456"})
        self.assertEqual(self.client.get(f"/lomakkeet/testi/operaattori/{m.pk}/").status_code, 403)
