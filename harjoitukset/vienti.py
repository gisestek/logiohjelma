"""Excel-viennit: koko harjoitus yhteen työkirjaan ja loki omaksi tiedostokseen.

Kentät otetaan suoraan malleista, joten uudet kentät tulevat vientiin ilman muutoksia.
"""
import io
from datetime import datetime
from decimal import Decimal

from django.db import models
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from loki import adif, analyysi

from .models import (
    Akku, Antenni, Asema, Havainto, Radio, Sahko, Sijainti, Suunnitelma, Syotto, Vuoro, Vuoronvaihto,
)

OTSIKKOTAUSTA = PatternFill("solid", fgColor="DCE3EC")
POIS = {"id", "asema", "lisatiedot", "harjoitus"}


def _arvo(obj, kentta):
    if kentta.choices:
        return getattr(obj, f"get_{kentta.name}_display")()
    arvo = getattr(obj, kentta.name)
    if arvo is None:
        return ""
    if isinstance(kentta, (models.ForeignKey, models.OneToOneField)):
        return str(arvo)
    if isinstance(arvo, datetime):
        return arvo.replace(tzinfo=None)
    if isinstance(arvo, Decimal):
        return float(arvo)
    if isinstance(arvo, bool):
        return "kyllä" if arvo else "ei"
    if isinstance(arvo, (dict, list)):
        return ""
    if isinstance(kentta, models.FileField):
        return arvo.name if arvo else ""
    return arvo


def _solu(v):
    if isinstance(v, Decimal):
        return float(v)
    if isinstance(v, (str, int, float, datetime)) or v is None:
        return v
    return str(v)


def _kentat(malli, pois=()):
    return [k for k in malli._meta.concrete_fields if k.name not in POIS and k.name not in pois]


def _lehti(kirja, nimi, otsikot, rivit, leveydet=None):
    ws = kirja.create_sheet(nimi[:31])
    ws.append(otsikot)
    for solu in ws[1]:
        solu.font = Font(bold=True)
        solu.fill = OTSIKKOTAUSTA
        solu.alignment = Alignment(wrap_text=True, vertical="top")
    for rivi in rivit:
        ws.append(rivi)
    ws.freeze_panes = "A2"
    if ws.max_row > 1:
        ws.auto_filter.ref = ws.dimensions
    for i, otsikko in enumerate(otsikot, start=1):
        pisin = max([len(str(otsikko))] + [len(str(c.value or "")) for c in ws[get_column_letter(i)][1:200]])
        ws.column_dimensions[get_column_letter(i)].width = min(max(8, pisin + 2), 50)
        for c in ws[get_column_letter(i)][1:]:
            if isinstance(c.value, datetime):
                c.number_format = "yyyy-mm-dd hh:mm"
    return ws


def _mallilehti(kirja, nimi, malli, qs, pois=(), asemallinen=True):
    kentat = _kentat(malli, pois)
    otsikot = (["Asema"] if asemallinen else []) + [str(k.verbose_name) for k in kentat]
    rivit = []
    for obj in qs:
        rivi = [obj.asema.tunnus] if asemallinen else []
        rivi += [_arvo(obj, k) for k in kentat]
        rivit.append(rivi)
    return _lehti(kirja, nimi, otsikot, rivit)


def _tallenna(kirja):
    puskuri = io.BytesIO()
    kirja.save(puskuri)
    return puskuri.getvalue()


def _lokirivit(yhteydet):
    otsikot = [n for n, _ in adif.CSV_SARAKKEET] + ["radio", "antenni", "lahde"]
    rivit = []
    for y in yhteydet:
        rivi = []
        for nimi, f in adif.CSV_SARAKKEET:
            if nimi == "aika_utc":
                rivi.append(y.aika_alku.replace(tzinfo=None))
            elif nimi == "loppu_utc":
                rivi.append(y.aika_loppu.replace(tzinfo=None) if y.aika_loppu else "")
            elif nimi in ("taajuus_mhz", "teho_w"):
                arvo = getattr(y, nimi)
                rivi.append(float(arvo) if arvo is not None else "")
            else:
                rivi.append(f(y))
        rivi += [y.radio, y.antenni, y.get_lahde_display()]
        rivit.append(rivi)
    return otsikot, rivit


def loki_tyokirja(yhteydet):
    kirja = Workbook()
    kirja.remove(kirja.active)
    _lehti(kirja, "Loki", *_lokirivit(yhteydet))
    return _tallenna(kirja)


def harjoitus_tyokirja(h):
    """Koko harjoitus: asemakortit, loki, yhteysvälit, vuorot ja tiedotteet."""
    kirja = Workbook()
    yleiset = kirja.active
    yleiset.title = "Harjoitus"
    for nimi, arvo in (
        ("Harjoitus", h.nimi), ("Tunnus", h.tunnus),
        ("Alku (UTC)", h.alku.replace(tzinfo=None) if h.alku else ""),
        ("Loppu (UTC)", h.loppu.replace(tzinfo=None) if h.loppu else ""),
        ("Kuvaus", h.kuvaus), ("Tavoitteet", h.tavoitteet),
        ("Asemia", h.asemat.count()), ("Kirjauksia", h.yhteydet.count()),
    ):
        yleiset.append([nimi, arvo])
    for solu in yleiset["A"]:
        solu.font = Font(bold=True)
    yleiset.column_dimensions["A"].width = 16
    yleiset.column_dimensions["B"].width = 80

    asemat = Asema.objects.filter(harjoitus=h).select_related("vastaava").prefetch_related("operaattorit")
    kentat = _kentat(Asema)
    sijaintikentat = _kentat(Sijainti)
    otsikot = ([str(k.verbose_name) for k in kentat] + ["operaattorit", "sijainti (WGS84 DMS)", "MGRS", "lokaattori"]
               + [str(k.verbose_name) for k in sijaintikentat])
    rivit = []
    sijainnit = {s.asema_id: s for s in Sijainti.objects.filter(asema__harjoitus=h)}
    for a in asemat:
        s = sijainnit.get(a.pk)
        rivit.append(
            [_arvo(a, k) for k in kentat]
            + [", ".join(u.get_username() for u in a.operaattorit.all())]
            + ([s.dms, s.mgrs, s.lokaattori] + [_arvo(s, k) for k in sijaintikentat] if s else [""] * (3 + len(sijaintikentat)))
        )
    _lehti(kirja, "Asemat", otsikot, rivit)

    asemalla = {"asema__harjoitus": h}
    _mallilehti(kirja, "Radiot", Radio, Radio.objects.filter(**asemalla).select_related("asema"))
    _mallilehti(kirja, "Antennit", Antenni, Antenni.objects.filter(**asemalla).select_related("asema", "radio"))
    _mallilehti(kirja, "Syötöt", Syotto, Syotto.objects.filter(**asemalla).select_related("asema"))
    _mallilehti(kirja, "Akut", Akku, Akku.objects.filter(**asemalla).select_related("asema"))
    _mallilehti(kirja, "Sähkö", Sahko, Sahko.objects.filter(**asemalla).select_related("asema"))
    _mallilehti(kirja, "Suunnitelmat", Suunnitelma, Suunnitelma.objects.filter(**asemalla).select_related("asema"))
    _mallilehti(kirja, "Havainnot", Havainto, Havainto.objects.filter(**asemalla).select_related("asema"))
    _mallilehti(kirja, "Vuorot", Vuoro, Vuoro.objects.filter(**asemalla).select_related("asema", "paivystaja"))

    rivit = []
    for v in Vuoronvaihto.objects.filter(**asemalla).select_related("asema", "kirjaaja", "luovutettu_vuoro", "uusi_vuoro"):
        kohdat = "; ".join(
            f"{'OK' if k.get('ok') else 'EI'} {k.get('teksti', '')}{(' (' + k['huom'] + ')') if k.get('huom') else ''}"
            for k in v.kohdat
        )
        rivit.append([
            v.asema.tunnus, v.aika.replace(tzinfo=None),
            str(v.luovutettu_vuoro or ""), str(v.uusi_vuoro or ""), str(v.kirjaaja or ""),
            len(v.tarkistamatta), kohdat, v.siirtyvat_tiedot,
        ])
    _lehti(kirja, "Vuoronvaihdot",
           ["Asema", "Aika (UTC)", "Luovutettu vuoro", "Uusi vuoro", "Kirjaaja", "Tarkistamatta", "Tarkistuslista", "Siirtyvät tiedot"],
           rivit)

    _lehti(kirja, "Loki", *_lokirivit(
        h.yhteydet.select_related("asema", "asema__sijainti", "vasta_asema", "vasta_asema__sijainti", "pari").order_by("aika_alku")
    ))

    _, _, yhteenveto = analyysi.yhteysvalit(h)
    rivit = []
    for v in yhteenveto:
        perus = [v["a"].tunnus, v["b"].tunnus, v["km"] if v["km"] is not None else "",
                 v["suunta_ab"] if v["suunta_ab"] is not None else "", v["suunta_ba"] if v["suunta_ba"] is not None else "",
                 v["paras"] or "ei kokeiltu", ", ".join(v["mahdolliset"]), ", ".join(v["kokeilematta"])]
        if not v["kokeilut"]:
            rivit.append(perus + [""] * 7)
        for k in v["kokeilut"]:
            rivit.append(perus + [k["kaista"], k["laji"], k["tila"], k["lkm"], k["onnistuneita"], k["rst"], k["eteneminen"]])
    _lehti(kirja, "Yhteysvälit",
           ["Asema A", "Asema B", "km", "Suunta A→B", "Suunta B→A", "Paras tila", "Mahdolliset lajit", "Kokeilematta",
            "Kaista", "Laji", "Tila", "Kirjauksia", "Onnistuneita", "RST", "Eteneminen"],
           rivit)

    from lomakkeet.rekisteri import LAJIT, arvo

    for laji in LAJIT.values():
        qs = laji.malli.objects.filter(harjoitus=h).order_by(laji.aikakentta)
        rivit = [[_solu(arvo(o, s)) for s in laji.sarakkeet] for o in qs]
        nimi = str(laji.malli._meta.verbose_name_plural)
        _lehti(kirja, nimi[:1].upper() + nimi[1:], [s[0] for s in laji.sarakkeet], rivit)

    rivit = []
    for t in h.tiedotteet.select_related("lahettaja").prefetch_related("asemat", "kuittaukset__kayttaja"):
        rivit.append([
            t.luotu.replace(tzinfo=None), t.otsikko, "kyllä" if t.kiireellinen else "", str(t.lahettaja or ""),
            ", ".join(a.tunnus for a in t.asemat.all()) or "kaikki", t.teksti,
            ", ".join(str(k.kayttaja) for k in t.kuittaukset.all()),
        ])
    _lehti(kirja, "Tiedotteet", ["Lähetetty (UTC)", "Otsikko", "Kiireellinen", "Lähettäjä", "Asemat", "Teksti", "Kuitanneet"], rivit)
    return _tallenna(kirja)
