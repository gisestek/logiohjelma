"""Luo esimerkkiharjoituksen kokeilua varten: python manage.py esimerkkidata"""
import random
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from django.core.management.base import BaseCommand

from harjoitukset.models import Antenni, Asema, Harjoitus, Radio, Sijainti
from loki import vahvistus
from loki.models import Yhteys

ASEMAT = [
    ("ALFA", "OH2XAA", 60.45, 24.95),
    ("BRAVO", "OH3XBB", 61.50, 23.76),
    ("CHARLIE", "OH6XCC", 62.79, 22.84),
    ("DELTA", "OH7XDD", 62.60, 29.76),
    ("ECHO", "OH8XEE", 65.01, 25.47),
    ("FOXTROT", "OH9XFF", 67.40, 26.59),
]
TAAJUUDET = [(Decimal("3.643"), "SSB"), (Decimal("5.3725"), "SSB"), (Decimal("7.074"), "FT8"), (Decimal("3.578"), "VARA HF")]


class Command(BaseCommand):
    help = "Luo esimerkkiharjoituksen asemineen ja kirjauksineen."

    def handle(self, *args, **opts):
        rnd = random.Random(1)
        h, _ = Harjoitus.objects.get_or_create(
            tunnus="esimerkki",
            defaults=dict(
                nimi="Esimerkkiharjoitus",
                alku=datetime(2027, 3, 14, 6, tzinfo=timezone.utc),
                loppu=datetime(2027, 3, 14, 18, tzinfo=timezone.utc),
                kuvaus="Keksitty data palvelun kokeilua varten.",
            ),
        )
        h.yhteydet.all().delete()
        asemat = []
        for tunnus, kutsu, lat, lon in ASEMAT:
            a, _ = Asema.objects.get_or_create(harjoitus=h, tunnus=tunnus, defaults={"kutsut": kutsu, "tyyppi": "siirrettava"})
            Sijainti.objects.update_or_create(asema=a, defaults={"lat": lat, "lon": lon})
            if not a.radiot.exists():
                r = Radio.objects.create(
                    asema=a, malli=rnd.choice(["Icom IC-7300", "Yaesu FT-891", "Elecraft KX3"]), alueet="HF",
                    lahetelajit=rnd.choice(["SSB, CW, FT8, VARA HF", "SSB, CW", "SSB, FT8"]), teho_max_w=100,
                )
                Antenni.objects.create(asema=a, tyyppi=rnd.choice(["NVIS-dipoli", "EFHW", "Inverted V"]), korkeus_m=8, radio=r)
            asemat.append(a)
        alku = h.alku
        for n in range(80):
            a, b = rnd.sample(asemat, 2)
            hetki = alku + timedelta(minutes=rnd.randint(0, 11 * 60))
            f, laji = rnd.choice(TAAJUUDET)
            etaisyys = abs(a.sijainti.lat - b.sijainti.lat) + abs(a.sijainti.lon - b.sijainti.lon) / 2
            onnistuu = rnd.random() > min(0.8, etaisyys / 8)
            tulos = "onnistui" if onnistuu else rnd.choice(["ei", "ei", "osittain"])
            Yhteys.objects.create(
                harjoitus=h, asema=a, vasta_kutsu=b.paakutsu, aika_alku=hetki, taajuus_mhz=f, lahetelaji=laji,
                tulos=tulos, rst_lahetetty="59" if laji == "SSB" else "", teho_w=Decimal(rnd.choice([10, 50, 100])),
                kommentti="" if onnistuu else "Ei kuulunut",
            )
            if onnistuu and rnd.random() < 0.6:
                Yhteys.objects.create(
                    harjoitus=h, asema=b, vasta_kutsu=a.paakutsu, aika_alku=hetki + timedelta(minutes=1),
                    taajuus_mhz=f, lahetelaji=laji, tulos="onnistui", teho_w=Decimal(50),
                )
        vahvistus.yhdista_asemiin(h)
        self.stdout.write(self.style.SUCCESS(f"Luotu: {h} ({h.yhteydet.count()} kirjausta). Polku /h/{h.tunnus}/kartta/"))
