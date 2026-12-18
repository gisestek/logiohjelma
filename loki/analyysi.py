"""Yhteysvälien analyysi: asema × asema -taulukko ja välikohtainen yhteenveto.

Käytetään sekä Yhteysvälit-sivulla että Excel-viennissä.
"""
from collections import defaultdict

from harjoitukset import koordinaatit

from .models import Yhteys

TILAJARJESTYS = ["vahvistettu", "yksipuolinen", "osittain", "epaonnistui"]


def km(a, b):
    if a.piste and b.piste:
        return round(koordinaatit.etaisyys_km(a.piste, b.piste))
    return None


def suunta(a, b):
    if a.piste and b.piste:
        return round(koordinaatit.suunta_astetta(a.piste, b.piste))
    return None


def yhteysvalit(h):
    """Palauttaa (asemat, rivit, yhteenveto)."""
    _km, _suunta = km, suunta
    asemat = list(h.asemat.select_related("sijainti").prefetch_related("radiot"))
    solut = defaultdict(lambda: defaultdict(list))
    valit = defaultdict(list)
    for y in h.yhteydet.select_related("asema", "vasta_asema", "pari").filter(vasta_asema__isnull=False).order_by("aika_alku"):
        solut[(y.asema_id, y.vasta_asema_id)][y.kaista].append(y.tila)
        valit[frozenset((y.asema_id, y.vasta_asema_id))].append(y)

    rivit = []
    for a in asemat:
        rivi = []
        for b in asemat:
            if a.pk == b.pk:
                rivi.append(None)
                continue
            kaistoittain = {}
            for avain in ((a.pk, b.pk), (b.pk, a.pk)):
                for kaista, tilat in solut.get(avain, {}).items():
                    kaistoittain.setdefault(kaista, []).extend(tilat)
            rivi.append(
                {
                    "km": _km(a, b),
                    "kaistat": sorted(
                        ({"kaista": k, "tila": min(t, key=TILAJARJESTYS.index), "lkm": len(t)} for k, t in kaistoittain.items()),
                        key=lambda s: s["kaista"],
                    ),
                }
            )
        rivit.append((a, rivi))

    yhteenveto = []
    for i, a in enumerate(asemat):
        for b in asemat[i + 1:]:
            kirjaukset = valit.get(frozenset((a.pk, b.pk)), [])
            mahdolliset = sorted(a.lahetelajit & b.lahetelajit)
            kokeillut = defaultdict(list)
            for y in kirjaukset:
                kokeillut[(y.kaista, y.lahetelaji)].append(y)
            kokeilut = []
            for (kaista, laji), ys in sorted(kokeillut.items()):
                tilat = [y.tila for y in ys]
                onnistuneet = [y for y in ys if y.tulos == Yhteys.Tulos.ONNISTUI]
                rst = sorted({y.rst_vastaanotettu or y.rst_lahetetty for y in onnistuneet} - {""})
                kokeilut.append(
                    {
                        "kaista": kaista,
                        "laji": laji,
                        "tila": min(tilat, key=TILAJARJESTYS.index),
                        "lkm": len(ys),
                        "onnistuneita": len(onnistuneet),
                        "rst": ", ".join(rst[-3:]),
                        "viimeisin": onnistuneet[-1].aika_alku if onnistuneet else None,
                        "eteneminen": ", ".join(sorted({y.eteneminen for y in ys} - {""})),
                    }
                )
            kokeillut_lajit = {k["laji"] for k in kokeilut}
            yhteenveto.append(
                {
                    "a": a,
                    "b": b,
                    "km": _km(a, b),
                    "suunta_ab": _suunta(a, b),
                    "suunta_ba": _suunta(b, a),
                    "mahdolliset": mahdolliset,
                    "kokeilematta": [l for l in mahdolliset if l not in kokeillut_lajit],
                    "kokeilut": kokeilut,
                    "paras": min((k["tila"] for k in kokeilut), key=TILAJARJESTYS.index) if kokeilut else "",
                }
            )
    yhteenveto.sort(key=lambda v: (v["km"] is None, -(v["km"] or 0)))
    return asemat, rivit, yhteenveto
