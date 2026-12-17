from django.test import SimpleTestCase

from harjoitukset import koordinaatit as k


class KoordinaattiTestit(SimpleTestCase):
    def test_muodot_samaan_pisteeseen(self):
        syotteet = [
            "35V LG 85700 72126",
            "35VLG8570072126",
            "60.17, 24.94",
            "60,17 24,94",
            "60°10.2'N 24°56.4'E",
            "60°10'12\"N 24°56'24\"E",
            "N60°10.200' E024°56.400'",
            "60°10'12.0\"N 024°56'24.0\"E",
            "N 6672127, E 385700",
            "6672127 385700",
        ]
        for s in syotteet:
            with self.subTest(s=s):
                p = k.jasenna(s)
                self.assertAlmostEqual(p.lat, 60.17, places=3)
                self.assertAlmostEqual(p.lon, 24.94, places=3)

    def test_muunnokset(self):
        p = k.Piste(60.17, 24.94)
        self.assertEqual(p.mgrs, "35V LG 85700 72126")
        self.assertEqual(p.dms, "60°10'12.0\"N 024°56'24.0\"E")
        self.assertEqual(p.lokaattori, "KP20le")
        self.assertEqual(p.tm35fin, "N 6672127, E 385700")

    def test_lokaattori_keskipiste(self):
        p = k.jasenna("KP20le")
        self.assertEqual(k.lokaattoriksi(p.lat, p.lon), "KP20le")

    def test_virheellinen(self):
        with self.assertRaises(k.KoordinaattiVirhe):
            k.jasenna("ei koordinaatti")
        with self.assertRaises(k.KoordinaattiVirhe):
            k.jasenna("95, 24")

    def test_etaisyys_ja_suunta(self):
        hki, oulu = k.Piste(60.17, 24.94), k.Piste(65.01, 25.47)
        self.assertAlmostEqual(k.etaisyys_km(hki, oulu), 539, delta=2)
        self.assertAlmostEqual(k.suunta_astetta(hki, oulu), 2.7, delta=1)
