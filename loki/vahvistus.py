"""Kirjausten yhdistäminen asemiin ja yhteyksien vahvistus (molempien asemien kirjaukset paritetaan)."""
from datetime import timedelta

from django.conf import settings
from django.db import transaction

from . import kaistat
from .models import Yhteys


def peruskutsu(kutsu):
    """'OH2ABC/P' -> 'OH2ABC', 'OH/SM5XYZ/M' -> 'SM5XYZ'."""
    osat = [o for o in (kutsu or "").upper().split("/") if o]
    if not osat:
        return ""
    return max(osat, key=len)


def kutsuhakemisto(harjoitus):
    hakemisto = {}
    for asema in harjoitus.asemat.all():
        for kutsu in asema.kutsulista + [asema.tunnus.upper()]:
            hakemisto.setdefault(kutsu, asema)
            hakemisto.setdefault(peruskutsu(kutsu), asema)
    return hakemisto


def etsi_asema(hakemisto, kutsu):
    kutsu = (kutsu or "").upper().strip()
    return hakemisto.get(kutsu) or hakemisto.get(peruskutsu(kutsu))


def _pura_pari(yhteys):
    if yhteys.pari_id:
        Yhteys.objects.filter(pk=yhteys.pari_id).update(pari=None)
        Yhteys.objects.filter(pk=yhteys.pk).update(pari=None)
        yhteys.pari = None


def paritus(yhteys):
    """Etsii vasta-aseman kirjauksen samasta yhteydestä ja parittaa ne. Palauttaa parin tai None."""
    if not yhteys.vasta_asema_id:
        return None
    ikkuna = timedelta(minutes=settings.VAHVISTUS_AIKAIKKUNA_MIN)
    ehdokkaat = Yhteys.objects.filter(
        harjoitus_id=yhteys.harjoitus_id,
        asema_id=yhteys.vasta_asema_id,
        vasta_asema_id=yhteys.asema_id,
        pari__isnull=True,
        aika_alku__gte=yhteys.aika_alku - ikkuna,
        aika_alku__lte=yhteys.aika_alku + ikkuna,
    ).exclude(pk=yhteys.pk)
    if yhteys.kaista:
        ehdokkaat = ehdokkaat.filter(kaista=yhteys.kaista)
    ryhma = kaistat.lajiryhma(yhteys.lahetelaji)
    sopivat = [e for e in ehdokkaat if kaistat.lajiryhma(e.lahetelaji) == ryhma and not _onko_parina(e)]
    if not sopivat:
        return None
    pari = min(sopivat, key=lambda e: abs((e.aika_alku - yhteys.aika_alku).total_seconds()))
    Yhteys.objects.filter(pk=yhteys.pk).update(pari=pari)
    Yhteys.objects.filter(pk=pari.pk).update(pari=yhteys)
    yhteys.pari = pari
    return pari


def _onko_parina(yhteys):
    # OneToOne-kenttä on vain toisessa suunnassa; tarkistetaan myös, osoittaako joku tähän.
    return Yhteys.objects.filter(pari=yhteys).exists()


@transaction.atomic
def kasittele(yhteys):
    """Kutsutaan aina kun kirjaus luodaan tai sitä muokataan."""
    hakemisto = kutsuhakemisto(yhteys.harjoitus)
    vasta = etsi_asema(hakemisto, yhteys.vasta_kutsu)
    if vasta and vasta.pk == yhteys.asema_id:
        vasta = None
    if yhteys.vasta_asema_id != (vasta.pk if vasta else None):
        Yhteys.objects.filter(pk=yhteys.pk).update(vasta_asema=vasta)
        yhteys.vasta_asema = vasta
    _pura_pari(yhteys)
    Yhteys.objects.filter(pari=yhteys).update(pari=None)
    return paritus(yhteys)


@transaction.atomic
def yhdista_asemiin(harjoitus):
    """Päivittää koko harjoituksen asemaviittaukset ja paritukset (esim. kun asemien kutsuja muutetaan)."""
    hakemisto = kutsuhakemisto(harjoitus)
    for yhteys in harjoitus.yhteydet.all():
        vasta = etsi_asema(hakemisto, yhteys.vasta_kutsu)
        if vasta and vasta.pk == yhteys.asema_id:
            vasta = None
        uusi = vasta.pk if vasta else None
        if yhteys.vasta_asema_id != uusi:
            Yhteys.objects.filter(pk=yhteys.pk).update(vasta_asema=uusi, pari=None)
            Yhteys.objects.filter(pari=yhteys).update(pari=None)
    # Puretaan parit, jotka eivät enää täsmää, ja paritetaan uudelleen
    for yhteys in harjoitus.yhteydet.filter(pari__isnull=False).select_related("pari"):
        p = yhteys.pari
        if p.asema_id != yhteys.vasta_asema_id or p.vasta_asema_id != yhteys.asema_id:
            Yhteys.objects.filter(pk__in=[yhteys.pk, p.pk]).update(pari=None)
    for yhteys in harjoitus.yhteydet.filter(pari__isnull=True, vasta_asema__isnull=False).order_by("aika_alku"):
        yhteys.refresh_from_db()
        if yhteys.pari_id is None and not _onko_parina(yhteys):
            paritus(yhteys)
