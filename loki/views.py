import mimetypes
from datetime import datetime, timedelta
from decimal import Decimal
import os
import re
from collections import defaultdict

from django.conf import settings
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.http import FileResponse, Http404, HttpResponse, JsonResponse, StreamingHttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from harjoitukset import koordinaatit
from harjoitukset.models import Harjoitus

from . import adif, kaistat, vahvistus
from .forms import SuodatusLomake, TuontiLomake, YhteysLomake
from .models import Tuonti, Yhteys, YhteysMuutos

TILAT = {
    "epaonnistui": Q(tulos=Yhteys.Tulos.EI),
    "osittain": Q(tulos=Yhteys.Tulos.OSITTAIN)
    | (Q(tulos=Yhteys.Tulos.ONNISTUI, pari__isnull=False) & ~Q(pari__tulos=Yhteys.Tulos.ONNISTUI)),
    "vahvistettu": Q(tulos=Yhteys.Tulos.ONNISTUI, pari__tulos=Yhteys.Tulos.ONNISTUI),
    "yksipuolinen": Q(tulos=Yhteys.Tulos.ONNISTUI, pari__isnull=True),
}
TILAN_NIMI = {
    "vahvistettu": "vahvistettu",
    "yksipuolinen": "yksipuolinen",
    "osittain": "osittain",
    "epaonnistui": "epäonnistunut",
}


def _harjoitus(tunnus):
    return get_object_or_404(Harjoitus, tunnus=tunnus)


def _yhteydet(harjoitus):
    return harjoitus.yhteydet.select_related(
        "asema", "asema__sijainti", "vasta_asema", "vasta_asema__sijainti", "pari", "kirjaaja"
    )


def _suodata(request, harjoitus):
    lomake = SuodatusLomake(request.GET or None, harjoitus=harjoitus)
    yhteydet = _yhteydet(harjoitus)
    if lomake.is_valid():
        d = lomake.cleaned_data
        if d["asema"]:
            yhteydet = yhteydet.filter(Q(asema=d["asema"]) | Q(vasta_asema=d["asema"]))
        if d["kaista"]:
            yhteydet = yhteydet.filter(kaista=d["kaista"])
        if d["lahetelaji"]:
            yhteydet = yhteydet.filter(lahetelaji=d["lahetelaji"])
        if d["tila"]:
            yhteydet = yhteydet.filter(TILAT[d["tila"]])
        if d["kutsu"]:
            k = d["kutsu"].upper()
            yhteydet = yhteydet.filter(Q(vasta_kutsu__contains=k) | Q(oma_kutsu__contains=k))
    return lomake, yhteydet


def etusivu(request):
    """Ohjaa valittuun harjoitukseen. Valinta säilyy, kunnes käyttäjä poistuu harjoituksesta asetuksista."""
    from harjoitukset.valinta import aktiivinen, valittu

    if aktiivinen(request):
        return redirect("loki:operointi")
    h = valittu(request)
    if h:
        return redirect("loki:loki", tunnus=h.tunnus)
    return redirect("harjoitukset:lista")


def loki(request, tunnus):
    h = _harjoitus(tunnus)
    from harjoitukset.valinta import aktiivinen

    a = aktiivinen(request)
    if a and a.harjoitus_id == h.pk and not request.GET:
        # Operointitilassa näytetään oletuksena oman aseman loki
        return redirect(f"{request.path}?asema={a.pk}")
    lomake, yhteydet = _suodata(request, h)
    sivu = Paginator(yhteydet, 100).get_page(request.GET.get("sivu"))
    kysely = request.GET.copy()
    kysely.pop("sivu", None)
    return render(
        request,
        "loki/loki.html",
        {"harjoitus": h, "lomake": lomake, "sivu": sivu, "kysely": kysely.urlencode(), "tilan_nimi": TILAN_NIMI},
    )


def _tallenna(request, lomake, toiminto):
    with transaction.atomic():
        yhteys = lomake.save(commit=False)
        if not yhteys.kirjaaja_id:
            yhteys.kirjaaja = request.user
        yhteys.save()
        vahvistus.kasittele(yhteys)
        YhteysMuutos.kirjaa(yhteys, request.user, toiminto)
    return yhteys


def kirjaa(request, tunnus):
    from harjoitukset.valinta import aktiivinen

    if aktiivinen(request):
        return redirect("loki:operointi")
    h = _harjoitus(tunnus)
    lomake = YhteysLomake(request.POST or None, kayttaja=request.user, harjoitus=h)
    if not lomake.fields["asema"].queryset.exists():
        messages.error(request, "Sinua ei ole liitetty yhdenkään tämän harjoituksen aseman operaattoriksi.")
        return redirect("loki:loki", tunnus=h.tunnus)
    if request.method == "POST" and lomake.is_valid():
        y = _tallenna(request, lomake, "luonti")
        tila = "Vahvistettu vasta-aseman kirjauksella." if y.pari_id else ""
        messages.success(request, f"Kirjattu: {y.vasta_kutsu} {y.kaista} {y.lahetelaji}, {y.get_tulos_display()}. {tila}")
        # Uusi tyhjä lomake, jossa asema, taajuus ja lähetelaji säilyvät nopeaa kirjausta varten
        return redirect(
            f"{request.path}?asema={y.asema_id}&taajuus={y.taajuus_mhz or ''}&laji={y.lahetelaji}&teho={y.teho_w or ''}"
        )
    if request.method == "GET":
        for kentta, param in (("asema", "asema"), ("taajuus_mhz", "taajuus"), ("lahetelaji", "laji"), ("teho_w", "teho")):
            if request.GET.get(param):
                lomake.initial[kentta] = request.GET[param]
    return render(request, "loki/kirjaa.html", _lomakekonteksti(h, lomake))


# --- Operointitila --------------------------------------------------------------------

@require_POST
def operointi_aloita(request, asema_pk):
    from harjoitukset.models import Asema
    from harjoitukset.valinta import AKTIIVINEN_AVAIN, ISTUNTO_AVAIN

    a = get_object_or_404(Asema.objects.select_related("harjoitus"), pk=asema_pk)
    if not a.voi_kirjata(request.user):
        raise PermissionDenied
    request.session[ISTUNTO_AVAIN] = a.harjoitus.tunnus
    request.session[AKTIIVINEN_AVAIN] = a.pk
    return redirect("loki:operointi")


@require_POST
def operointi_lopeta(request):
    from harjoitukset.valinta import AKTIIVINEN_AVAIN, aktiivinen

    a = aktiivinen(request)
    request.session.pop(AKTIIVINEN_AVAIN, None)
    if a:
        return redirect(a.harjoitus)
    return redirect("harjoitukset:lista")


def operointi(request):
    """Operointitila: kirjaus, päivystäjä ja vuoronvaihto, tiedotteet ja oman aseman viimeisimmät kirjaukset."""
    from harjoitukset.valinta import aktiivinen
    from harjoitukset.views import _vaihtolomake
    from tiedotteet.models import Tiedote

    a = aktiivinen(request)
    if a is None:
        messages.info(request, "Valitse asema, jolla operoit.")
        return redirect("harjoitukset:lista")
    h = a.harjoitus
    lomake = YhteysLomake(request.POST or None, kayttaja=request.user, harjoitus=h, lukittu_asema=a)
    if request.method == "POST" and lomake.is_valid():
        y = _tallenna(request, lomake, "luonti")
        tila = " Vahvistettu vasta-aseman kirjauksella." if y.pari_id else ""
        messages.success(request, f"Kirjattu: {y.vasta_kutsu} {y.kaista} {y.lahetelaji}, {y.get_tulos_display()}.{tila}")
        return redirect(f"{request.path}?taajuus={y.taajuus_mhz or ''}&laji={y.lahetelaji}&teho={y.teho_w or ''}")
    if request.method == "GET":
        for kentta, param in (("taajuus_mhz", "taajuus"), ("lahetelaji", "laji"), ("teho_w", "teho")):
            if request.GET.get(param):
                lomake.initial[kentta] = request.GET[param]
    konteksti = _lomakekonteksti(h, lomake)
    konteksti.update(
        {
            "asema": a,
            "viimeisimmat": _yhteydet(h).filter(Q(asema=a) | Q(vasta_asema=a))[:15],
            "nykyinen_vuoro": a.vuorot.filter(loppu__isnull=True).select_related("paivystaja").first(),
            "viimeisin_vaihto": a.vuoronvaihdot.first(),
            "vaihtolomake": _vaihtolomake(a),
            "lukemattomat": Tiedote.lukemattomat(request.user, h)[:10],
        }
    )
    return render(request, "loki/operointi.html", konteksti)


def _lomakekonteksti(h, lomake, yhteys=None):
    kutsut = sorted({k for a in h.asemat.all() for k in a.kutsulista})
    return {
        "harjoitus": h,
        "lomake": lomake,
        "yhteys": yhteys,
        "kutsut": kutsut,
        "lahetelajit": kaistat.YLEISET_LAHETELAJIT,
        "viimeisimmat": _yhteydet(h)[:15],
        "tilan_nimi": TILAN_NIMI,
    }


def _tarkista_oikeus(request, yhteys):
    if not yhteys.asema.voi_kirjata(request.user):
        raise PermissionDenied
    if yhteys.harjoitus.lukittu and not request.user.is_staff:
        raise PermissionDenied


def muokkaa(request, pk):
    y = get_object_or_404(Yhteys.objects.select_related("harjoitus", "asema"), pk=pk)
    _tarkista_oikeus(request, y)
    lomake = YhteysLomake(request.POST or None, instance=y, kayttaja=request.user, harjoitus=y.harjoitus)
    if request.method == "POST" and lomake.is_valid():
        _tallenna(request, lomake, "muokkaus")
        messages.success(request, "Kirjaus päivitetty.")
        return redirect("loki:loki", tunnus=y.harjoitus.tunnus)
    konteksti = _lomakekonteksti(y.harjoitus, lomake, y)
    konteksti["muutokset"] = y.muutokset.select_related("kayttaja")[:20]
    return render(request, "loki/kirjaa.html", konteksti)


@require_POST
def poista(request, pk):
    y = get_object_or_404(Yhteys.objects.select_related("harjoitus", "asema"), pk=pk)
    _tarkista_oikeus(request, y)
    tunnus = y.harjoitus.tunnus
    with transaction.atomic():
        YhteysMuutos.kirjaa(y, request.user, "poisto")
        pari = y.pari
        y.delete()
        if pari:
            pari.refresh_from_db()
            vahvistus.kasittele(pari)
    messages.success(request, "Kirjaus poistettu.")
    return redirect("loki:loki", tunnus=tunnus)


# --- Tuonti ja vienti ------------------------------------------------------------

def _onko_kaksoiskappale(asema, kentat):
    if not kentat.get("aika_alku"):
        return False

    qs = Yhteys.objects.filter(
        asema=asema,
        vasta_kutsu=kentat["vasta_kutsu"],
        aika_alku__gte=kentat["aika_alku"] - timedelta(minutes=1),
        aika_alku__lte=kentat["aika_alku"] + timedelta(minutes=1),
        lahetelaji=kentat["lahetelaji"],
    )
    if kentat.get("taajuus_mhz") is not None:
        qs = qs.filter(kaista=kaistat.kaista(kentat["taajuus_mhz"]))
    return qs.exists()


def _sarjallista(kentat):
    tulos = {}
    for k, v in kentat.items():
        if hasattr(v, "isoformat"):
            v = v.isoformat()
        elif v is not None and not isinstance(v, (str, int, bool, dict)):
            v = str(v)
        tulos[k] = v
    return tulos


def tuonti(request, tunnus):
    h = _harjoitus(tunnus)
    lomake = TuontiLomake(request.POST or None, request.FILES or None, kayttaja=request.user, harjoitus=h)
    if not lomake.fields["asema"].queryset.exists():
        raise PermissionDenied
    if request.method == "POST" and lomake.is_valid():
        asema = lomake.cleaned_data["asema"]
        tiedosto = lomake.cleaned_data["tiedosto"]
        data = tiedosto.read()
        try:
            if tiedosto.name.lower().endswith(".csv"):
                muoto = "csv"
                try:
                    teksti = data.decode("utf-8")
                except UnicodeDecodeError:
                    teksti = data.decode("cp1252")
                tietueet = adif.jasenna_csv(teksti)
            else:
                muoto = "adif"
                tietueet = adif.jasenna_adi(data)
        except (adif.AdifVirhe, ValueError) as e:
            messages.error(request, f"Tiedostoa ei voitu lukea: {e}")
            return render(request, "loki/tuonti.html", {"harjoitus": h, "lomake": lomake})
        if not tietueet:
            messages.error(request, "Tiedostosta ei löytynyt yhtään kirjausta.")
            return render(request, "loki/tuonti.html", {"harjoitus": h, "lomake": lomake})

        hakemisto = vahvistus.kutsuhakemisto(h)
        rivit = []
        for t in tietueet:
            kentat, virheet = adif.tietue_kirjaukseksi(t)
            vasta = vahvistus.etsi_asema(hakemisto, kentat.get("vasta_kutsu"))
            rivit.append(
                {
                    "kentat": _sarjallista(kentat),
                    "virheet": virheet,
                    "kaksoiskappale": not virheet and _onko_kaksoiskappale(asema, kentat),
                    "vasta_asema": vasta.tunnus if vasta else "",
                }
            )
        t = Tuonti.objects.create(
            harjoitus=h, asema=asema, kayttaja=request.user, tiedostonimi=tiedosto.name[:255], muoto=muoto, rivit=rivit
        )
        return redirect("loki:tuonti_esikatselu", tunnus=h.tunnus, pk=t.pk)
    return render(
        request,
        "loki/tuonti.html",
        {"harjoitus": h, "lomake": lomake, "tuonnit": h.tuonnit.select_related("asema", "kayttaja")[:10]},
    )


def _palauta(kentat):
    tulos = dict(kentat)
    for k in ("aika_alku", "aika_loppu"):
        if tulos.get(k):
            tulos[k] = datetime.fromisoformat(tulos[k])
    for k in ("taajuus_mhz", "taajuus_rx_mhz", "teho_w"):
        if tulos.get(k) is not None:
            tulos[k] = Decimal(tulos[k])
    return tulos


def tuonti_esikatselu(request, tunnus, pk):
    h = _harjoitus(tunnus)
    t = get_object_or_404(Tuonti.objects.select_related("asema"), pk=pk, harjoitus=h)
    if not t.asema.voi_kirjata(request.user):
        raise PermissionDenied
    if request.method == "POST" and t.tila == Tuonti.Tila.ESIKATSELU:
        if "peru" in request.POST:
            t.tila = Tuonti.Tila.PERUTTU
            t.save()
            messages.info(request, "Tuonti peruttu.")
            return redirect("loki:tuonti", tunnus=h.tunnus)
        ohita_kaksoiskappaleet = request.POST.get("kaksoiskappaleet") != "tuo"
        uudet = []
        with transaction.atomic():
            for rivi in t.rivit:
                if rivi["virheet"] and not rivi["kentat"].get("aika_alku"):
                    continue
                if rivi["virheet"] and (not rivi["kentat"].get("vasta_kutsu") or not rivi["kentat"].get("lahetelaji")):
                    continue
                if rivi["kaksoiskappale"] and ohita_kaksoiskappaleet:
                    continue
                y = Yhteys(
                    asema=t.asema,
                    harjoitus=h,
                    kirjaaja=request.user,
                    lahde=Yhteys.Lahde.ADIF if t.muoto == "adif" else Yhteys.Lahde.CSV,
                    **_palauta(rivi["kentat"]),
                )
                y.save()
                YhteysMuutos.kirjaa(y, request.user, "tuonti")
                uudet.append(y)
            vahvistus.yhdista_asemiin(h)
            t.tila = Tuonti.Tila.TALLENNETTU
            t.tallennettu_lkm = len(uudet)
            t.save()
        vahvistettuja = Yhteys.objects.filter(pk__in=[y.pk for y in uudet], pari__isnull=False).count()
        messages.success(request, f"Tuotiin {len(uudet)} kirjausta, joista {vahvistettuja} vahvistui vasta-aseman lokilla.")
        return redirect(f"{reverse('loki:loki', args=[h.tunnus])}?asema={t.asema_id}")
    yhteenveto = {
        "yhteensa": len(t.rivit),
        "virheellisia": sum(1 for r in t.rivit if r["virheet"]),
        "kaksoiskappaleita": sum(1 for r in t.rivit if r["kaksoiskappale"]),
        "omiin_asemiin": sum(1 for r in t.rivit if r["vasta_asema"]),
    }
    return render(request, "loki/tuonti_esikatselu.html", {"harjoitus": h, "tuonti": t, "yhteenveto": yhteenveto})


def vienti(request, tunnus, muoto):
    h = _harjoitus(tunnus)
    _, yhteydet = _suodata(request, h)
    yhteydet = yhteydet.order_by("aika_alku")
    leima = timezone.now().strftime("%Y%m%d-%H%M")
    if muoto == "adi":
        vastaus = HttpResponse(adif.vie_adif(yhteydet), content_type="text/plain; charset=utf-8")
    elif muoto == "csv":
        vastaus = HttpResponse(adif.vie_csv(yhteydet), content_type="text/csv; charset=utf-8")
    else:
        raise Http404
    vastaus["Content-Disposition"] = f'attachment; filename="{h.tunnus}-{leima}.{muoto}"'
    return vastaus


# --- Kartta ja matriisi -----------------------------------------------------------

def kartta(request, tunnus):
    h = _harjoitus(tunnus)
    tiilet = (settings.KARTTA_DIR / "kartta.pmtiles").exists()
    fontit = (settings.KARTTA_DIR / "fonts").is_dir()
    return render(request, "loki/kartta.html", {"harjoitus": h, "tiilet": tiilet, "fontit": fontit})


def kartta_data(request, tunnus):
    """Asemat ja kirjaukset kartalle. Aggregointi ja suodatus tehdään selaimessa."""
    h = _harjoitus(tunnus)
    asemat = []
    for a in h.asemat.select_related("sijainti"):
        p = a.piste
        asemat.append(
            {
                "id": a.pk,
                "tunnus": a.tunnus,
                "kutsu": a.paakutsu,
                "lat": p.lat if p else None,
                "lon": p.lon if p else None,
                "dms": p.dms if p else "",
                "mgrs": p.mgrs if p else "",
                "lokaattori": p.lokaattori if p else "",
                "url": a.get_absolute_url(),
            }
        )
    yhteydet = []
    ulkoiset = {}
    for y in _yhteydet(h).order_by("aika_alku"):
        loppu_id = y.vasta_asema_id
        if loppu_id is None:
            piste = None
            if y.vasta_lokaattori and koordinaatit.onko_lokaattori(y.vasta_lokaattori):
                piste = koordinaatit.lokaattori_pisteeksi(y.vasta_lokaattori)
            if piste is None:
                continue
            avain = f"u:{y.vasta_kutsu}"
            ulkoiset.setdefault(avain, {"id": avain, "tunnus": y.vasta_kutsu, "kutsu": y.vasta_kutsu,
                                        "lat": piste.lat, "lon": piste.lon, "lokaattori": y.vasta_lokaattori,
                                        "ulkoinen": True})
            loppu_id = avain
        yhteydet.append(
            {
                "id": y.pk,
                "a": y.asema_id,
                "b": loppu_id,
                "pari": y.pari_id,
                "aika": y.aika_alku.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "kaista": y.kaista,
                "laji": y.lahetelaji,
                "taajuus": str(y.taajuus_mhz.normalize()) if y.taajuus_mhz is not None else "",
                "tila": y.tila,
                "rst": f"{y.rst_lahetetty}/{y.rst_vastaanotettu}".strip("/"),
                "eteneminen": y.eteneminen,
                "kommentti": y.kommentti,
                "kutsu_a": y.oma_kutsu,
                "kutsu_b": y.vasta_kutsu,
                "km": y.etaisyys_km,
            }
        )
    return JsonResponse({"asemat": asemat + list(ulkoiset.values()), "yhteydet": yhteydet})


TILAJARJESTYS = ["vahvistettu", "yksipuolinen", "osittain", "epaonnistui"]


def matriisi(request, tunnus):
    """Yhteysvälit: asema × asema -taulukko ja välikohtainen yhteenveto."""
    h = _harjoitus(tunnus)
    asemat = list(h.asemat.select_related("sijainti").prefetch_related("radiot"))
    solut = defaultdict(lambda: defaultdict(list))
    valit = defaultdict(list)
    for y in _yhteydet(h).filter(vasta_asema__isnull=False).order_by("aika_alku"):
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
    return render(
        request,
        "loki/matriisi.html",
        {"harjoitus": h, "asemat": asemat, "rivit": rivit, "yhteenveto": yhteenveto, "tilan_nimi": TILAN_NIMI},
    )


def _km(a, b):
    if a.piste and b.piste:
        return round(koordinaatit.etaisyys_km(a.piste, b.piste))
    return None


def _suunta(a, b):
    if a.piste and b.piste:
        return round(koordinaatit.suunta_astetta(a.piste, b.piste))
    return None


# --- Karttatiedostot (PMTiles, fontit) Range-tuella ------------------------------------

_RANGE_RE = re.compile(r"bytes=(\d*)-(\d*)")


def karttatiedosto(request, nimi):
    juuri = settings.KARTTA_DIR.resolve()
    polku = (juuri / nimi).resolve()
    if not str(polku).startswith(str(juuri) + os.sep) or not polku.is_file():
        raise Http404
    koko = polku.stat().st_size
    tyyppi = mimetypes.guess_type(polku.name)[0] or "application/octet-stream"
    alue = request.headers.get("Range")
    if alue:
        m = _RANGE_RE.fullmatch(alue.strip())
        if not m or (not m.group(1) and not m.group(2)):
            return HttpResponse(status=416)
        if m.group(1):
            alku = int(m.group(1))
            loppu = int(m.group(2)) if m.group(2) else koko - 1
        else:
            alku = max(0, koko - int(m.group(2)))
            loppu = koko - 1
        loppu = min(loppu, koko - 1)
        if alku > loppu:
            return HttpResponse(status=416, headers={"Content-Range": f"bytes */{koko}"})
        pituus = loppu - alku + 1

        def lue():
            with open(polku, "rb") as f:
                f.seek(alku)
                jaljella = pituus
                while jaljella > 0:
                    pala = f.read(min(65536, jaljella))
                    if not pala:
                        break
                    jaljella -= len(pala)
                    yield pala

        vastaus = StreamingHttpResponse(lue(), status=206, content_type=tyyppi)
        vastaus["Content-Range"] = f"bytes {alku}-{loppu}/{koko}"
        vastaus["Content-Length"] = str(pituus)
    else:
        vastaus = FileResponse(open(polku, "rb"), content_type=tyyppi)
    vastaus["Accept-Ranges"] = "bytes"
    vastaus["Cache-Control"] = "private, max-age=86400"
    return vastaus
