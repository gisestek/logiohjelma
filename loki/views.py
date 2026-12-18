import mimetypes
from datetime import datetime, timedelta
from decimal import Decimal
import os
import re

from django.conf import settings
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.http import FileResponse, Http404, HttpResponse, JsonResponse, QueryDict, StreamingHttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from harjoitukset import koordinaatit
from harjoitukset.models import Harjoitus

from . import adif, analyysi, kaistat, vahvistus
from .forms import SuodatusLomake, TuontiLomake, YhteysLomake, viimeksi_kaytetyt
from .models import Tuonti, Yhteys, YhteysMuutos

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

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


def _oma_asema(request, harjoitus):
    """Operointitilan aktiivinen asema, jos se kuuluu tähän harjoitukseen."""
    from harjoitukset.valinta import aktiivinen

    a = aktiivinen(request)
    return a if a and a.harjoitus_id == harjoitus.pk else None


def _suodata(request, harjoitus, oma_asema=None, data=None):
    data = request.GET if data is None else data
    lomake = SuodatusLomake(data or None, harjoitus=harjoitus)
    yhteydet = _yhteydet(harjoitus)
    if oma_asema is not None:
        # Operointitilassa vain oman aseman lähtevät kirjaukset
        lomake.fields.pop("asema")
        yhteydet = yhteydet.filter(asema=oma_asema)
    if lomake.is_valid():
        d = lomake.cleaned_data
        if d.get("asema"):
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
    oma = _oma_asema(request, h)
    lomake, yhteydet = _suodata(request, h, oma)
    sivu = Paginator(yhteydet, 100).get_page(request.GET.get("sivu"))
    kysely = request.GET.copy()
    kysely.pop("sivu", None)
    return render(
        request,
        "loki/loki.html",
        {
            "harjoitus": h, "lomake": lomake, "sivu": sivu, "kysely": kysely.urlencode(), "tilan_nimi": TILAN_NIMI,
            "oma_asema": oma, "voi_poistaa": oma is None and h.voi_muokata(request.user),
        },
    )


@require_POST
def massapoisto(request, tunnus):
    """Johto poistaa valitut tai kaikki suodatetut kirjaukset, esim. väärään harjoitukseen tuodun lokin."""
    h = _harjoitus(tunnus)
    if not h.voi_muokata(request.user):
        raise PermissionDenied
    if "kaikki" in request.POST:
        _, yhteydet = _suodata(request, h, data=QueryDict(request.POST.get("kysely", "")))
    else:
        yhteydet = h.yhteydet.filter(pk__in=[int(p) for p in request.POST.getlist("valittu") if p.isdigit()])
    maara = _poista_kirjaukset(request, h, yhteydet)
    messages.success(request, f"Poistettiin {maara} kirjausta.")
    kysely = request.POST.get("kysely", "")
    return redirect(reverse("loki:loki", args=[h.tunnus]) + (f"?{kysely}" if kysely else ""))


def _poista_kirjaukset(request, h, yhteydet):
    """Poistaa kirjaukset, kirjaa poistot muutoshistoriaan ja vahvistaa jäljelle jääneet parit uudelleen."""
    with transaction.atomic():
        poistettavat = list(yhteydet.select_related("asema"))
        poistettavat_id = {y.pk for y in poistettavat}
        parit = set()
        for y in poistettavat:
            YhteysMuutos.kirjaa(y, request.user, "poisto")
            if y.pari_id and y.pari_id not in poistettavat_id:
                parit.add(y.pari_id)
        Yhteys.objects.filter(pk__in=poistettavat_id).delete()
        for pari in Yhteys.objects.filter(pk__in=parit):
            vahvistus.kasittele(pari)
    return len(poistettavat)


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
        # Uusi lomake: asema, taajuus, laji, teho, radio ja antenni edellisestä kirjauksesta
        return redirect(f"{request.path}?asema={y.asema_id}")
    if request.method == "GET" and request.GET.get("asema", "").isdigit():
        asema_id = int(request.GET["asema"])
        if lomake.fields["asema"].queryset.filter(pk=asema_id).exists():
            lomake.initial["asema"] = asema_id
            lomake.initial.update(viimeksi_kaytetyt(asema_id))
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
        return redirect(request.path)
    konteksti = _lomakekonteksti(h, lomake)
    konteksti.update(
        {
            "asema": a,
            "viimeisimmat": _yhteydet(h).filter(asema=a)[:15],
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
                    tuonti=t,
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


@require_POST
def tuonti_kumoa(request, tunnus, pk):
    """Poistaa kaikki yhden tuonnin kirjaukset. Tuoja itse tai harjoituksen johto."""
    h = _harjoitus(tunnus)
    t = get_object_or_404(Tuonti, pk=pk, harjoitus=h, tila=Tuonti.Tila.TALLENNETTU)
    if not (h.voi_muokata(request.user) or (t.kayttaja_id == request.user.pk and t.asema.voi_kirjata(request.user))):
        raise PermissionDenied
    if h.lukittu and not request.user.is_staff:
        raise PermissionDenied
    maara = _poista_kirjaukset(request, h, t.yhteydet.all())
    t.tila = Tuonti.Tila.KUMOTTU
    t.save(update_fields=["tila"])
    messages.success(request, f"Tuonti {t.tiedostonimi} kumottu: {maara} kirjausta poistettiin.")
    return redirect("loki:tuonti", tunnus=h.tunnus)


def vienti(request, tunnus, muoto):
    h = _harjoitus(tunnus)
    _, yhteydet = _suodata(request, h, _oma_asema(request, h))
    yhteydet = yhteydet.order_by("aika_alku")
    leima = timezone.now().strftime("%Y%m%d-%H%M")
    if muoto == "adi":
        vastaus = HttpResponse(adif.vie_adif(yhteydet), content_type="text/plain; charset=utf-8")
    elif muoto == "csv":
        vastaus = HttpResponse(adif.vie_csv(yhteydet), content_type="text/csv; charset=utf-8")
    elif muoto == "xlsx":
        from harjoitukset.vienti import loki_tyokirja

        vastaus = HttpResponse(loki_tyokirja(yhteydet), content_type=XLSX)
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




def matriisi(request, tunnus):
    """Yhteysvälit: asema × asema -taulukko ja välikohtainen yhteenveto."""
    h = _harjoitus(tunnus)
    asemat, rivit, yhteenveto = analyysi.yhteysvalit(h)
    return render(
        request,
        "loki/matriisi.html",
        {"harjoitus": h, "asemat": asemat, "rivit": rivit, "yhteenveto": yhteenveto, "tilan_nimi": TILAN_NIMI,
         "voi_vieda": h.voi_muokata(request.user)},
    )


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
