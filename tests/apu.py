from datetime import datetime, timezone

from django.contrib.auth import get_user_model

from harjoitukset.models import Asema, Harjoitus, Sijainti


def aika(h, m=0):
    return datetime(2027, 3, 14, h, m, tzinfo=timezone.utc)


def perusta():
    User = get_user_model()
    johtaja = User.objects.create_user("johtaja", password="salasana-123456", is_staff=True)
    op_a = User.objects.create_user("opa", password="salasana-123456")
    op_b = User.objects.create_user("opb", password="salasana-123456")
    h = Harjoitus.objects.create(nimi="Testiharjoitus", tunnus="testi", alku=aika(6), loppu=aika(18))
    h.johto.add(johtaja)
    a = Asema.objects.create(harjoitus=h, tunnus="ALFA", kutsut="OH2AAA, OH2AAA/P")
    b = Asema.objects.create(harjoitus=h, tunnus="BRAVO", kutsut="OH8BBB")
    a.operaattorit.add(op_a)
    b.operaattorit.add(op_b)
    Sijainti.objects.create(asema=a, lat=60.17, lon=24.94)
    Sijainti.objects.create(asema=b, lat=65.01, lon=25.47)
    return h, a, b, johtaja, op_a, op_b
