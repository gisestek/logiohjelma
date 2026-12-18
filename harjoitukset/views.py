import mimetypes

from django.utils import timezone
from django.conf import settings
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Count, Max, Q
from django.http import FileResponse, Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from . import excel, koordinaatit
from .forms import (
    AkkuRivit,
    AntenniRivit,
    AsemaLomake,
    HarjoitusLomake,
    HavaintoLomake,
    KortinPerustiedot,
    KuvaLomake,
    KuvanTiedot,
    RadioRivit,
    SahkoLomake,
    SuunnitelmaLomake,
    SyottoRivit,
    TarkistuslistaRivit,
    ViestiperusteLomake,
    VuoroLomake,
    VuoronvaihtoLomake,
)
from .models import (
    Asema,
    Harjoitus,
    Havainto,
    Kuva,
    Sahko,
    Suunnitelma,
    Tarkistuskohta,
    Viestiperusteet,
    Vuoro,
    Vuoronvaihto,
)
from .valinta import AKTIIVINEN_AVAIN, ISTUNTO_AVAIN


def lista(request):
    """Harjoituksen valinta kirjautumisen jälkeen."""
    harjoitukset = Harjoitus.objects.annotate(
        asemia=Count("asemat", distinct=True), yhteyksia=Count("yhteydet", distinct=True)
    )
    return render(request, "harjoitukset/lista.html", {"harjoitukset": harjoitukset})


@require_POST
def poistu(request):
    request.session.pop(ISTUNTO_AVAIN, None)
    request.session.pop(AKTIIVINEN_AVAIN, None)
    messages.info(request, "Poistuit harjoituksesta. Valitse harjoitus.")
    return redirect("harjoitukset:lista")


def harjoitus(request, tunnus):
    h = get_object_or_404(Harjoitus, tunnus=tunnus)
    asemat = (
        h.asemat.select_related("sijainti", "vastaava")
        .prefetch_related("operaattorit")
        .annotate(
            kirjauksia=Count("yhteydet", distinct=True),
            onnistuneita=Count("yhteydet", filter=Q(yhteydet__tulos="onnistui"), distinct=True),
            kuvia=Count("kuvat", distinct=True),
        )
    )
    edelliset = []
    if h.edellinen_id and h.voi_muokata(request.user):
        nykyiset = {a.tunnus.lower() for a in asemat}
        edelliset = [a for a in h.edellinen.asemat.all() if a.tunnus.lower() not in nykyiset]
    return render(
        request,
        "harjoitukset/harjoitus.html",
        {
            "harjoitus": h,
            "asemat": asemat,
            "voi_muokata": h.voi_muokata(request.user),
            "edelliset": edelliset,
            "omat_asemat": [a for a in asemat if a.voi_kirjata(request.user)],
        },
    )


def harjoitus_muokkaa(request, tunnus=None):
    h = get_object_or_404(Harjoitus, tunnus=tunnus) if tunnus else None
    if h is None and not request.user.is_staff:
        raise PermissionDenied
    if h is not None and not h.voi_muokata(request.user):
        raise PermissionDenied
    lomake = HarjoitusLomake(request.POST or None, request.FILES or None, instance=h)
    if request.method == "POST" and lomake.is_valid():
        h = lomake.save()
        messages.success(request, "Harjoitus tallennettu.")
        return redirect(h)
    return render(request, "harjoitukset/harjoitus_lomake.html", {"lomake": lomake, "harjoitus": h})


# --- Asemat ja asemakortti ---------------------------------------------------------

def _asema(tunnus, pk):
    return get_object_or_404(
        Asema.objects.select_related("harjoitus", "sijainti", "vastaava"), pk=pk, harjoitus__tunnus=tunnus
    )


def _kortin_tiedot(a):
    return {
        "asema": a,
        "radiot": a.radiot.all(),
        "antennit": a.antennit.select_related("radio"),
        "syotot": a.syotot.all(),
        "akut": a.akut.all(),
        "sahko": Sahko.objects.filter(asema=a).first(),
        "suunnitelma": Suunnitelma.objects.filter(asema=a).first(),
        "havainto": Havainto.objects.filter(asema=a).first(),
        "kuvat": a.kuvat.all(),
        "vuorot": a.vuorot.select_related("paivystaja"),
        "nykyinen_vuoro": a.vuorot.filter(loppu__isnull=True).select_related("paivystaja").first(),
        "vaihdot": a.vuoronvaihdot.select_related("luovutettu_vuoro__paivystaja", "uusi_vuoro__paivystaja", "kirjaaja")[:20],
    }


def asema(request, tunnus, pk):
    a = _asema(tunnus, pk)
    voi_muokata = a.voi_kirjata(request.user)
    konteksti = _kortin_tiedot(a)
    konteksti.update(
        {
            "harjoitus": a.harjoitus,
            "voi_muokata": voi_muokata,
            "kuvalomake": KuvaLomake() if voi_muokata else None,
            "vaihtolomake": _vaihtolomake(a) if voi_muokata else None,
            "viimeisimmat": a.yhteydet.select_related("asema", "vasta_asema", "pari")[:20],
        }
    )
    return render(request, "harjoitukset/asema.html", konteksti)


def asemakortit_tulosta(request, tunnus):
    """Kaikki asemakortit yhdellä sivulla tulostettavaksi tai PDF:ksi (selaimen Tulosta → Tallenna PDF:nä)."""
    h = get_object_or_404(Harjoitus, tunnus=tunnus)
    asemat = h.asemat.select_related("sijainti", "vastaava").prefetch_related("operaattorit")
    return render(
        request, "harjoitukset/kortit_tulosta.html", {"harjoitus": h, "kortit": [_kortin_tiedot(a) for a in asemat]}
    )


def harjoitus_vienti(request, tunnus):
    """Koko harjoitus Excel-työkirjana. Vain harjoituksen johto."""
    from .vienti import harjoitus_tyokirja

    h = get_object_or_404(Harjoitus, tunnus=tunnus)
    if not h.voi_muokata(request.user):
        raise PermissionDenied
    leima = timezone.now().strftime("%Y%m%d-%H%M")
    vastaus = HttpResponse(
        harjoitus_tyokirja(h), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    vastaus["Content-Disposition"] = f'attachment; filename="{h.tunnus}-harjoitus-{leima}.xlsx"'
    return vastaus


def asema_muokkaa(request, tunnus, pk=None):
    h = get_object_or_404(Harjoitus, tunnus=tunnus)
    a = get_object_or_404(Asema, pk=pk, harjoitus=h) if pk else None
    if a is None and not h.voi_muokata(request.user):
        raise PermissionDenied
    if a is not None and not a.voi_kirjata(request.user):
        raise PermissionDenied
    lomake = AsemaLomake(request.POST or None, instance=a, harjoitus=h)
    if request.method == "POST" and lomake.is_valid():
        a = lomake.save()
        from loki.vahvistus import yhdista_asemiin

        yhdista_asemiin(h)
        messages.success(request, "Asema tallennettu.")
        return redirect(a)
    return render(request, "harjoitukset/asema_lomake.html", {"lomake": lomake, "harjoitus": h, "asema": a})


def kortti_muokkaa(request, tunnus, pk):
    """Asemakortin laitteet, sähkö, suunnitelma ja havainnot yhdellä sivulla."""
    a = _asema(tunnus, pk)
    if not a.voi_kirjata(request.user):
        raise PermissionDenied
    data = request.POST if request.method == "POST" else None
    sahko = Sahko.objects.filter(asema=a).first() or Sahko(asema=a)
    suunnitelma = Suunnitelma.objects.filter(asema=a).first() or Suunnitelma(asema=a)
    havainto = Havainto.objects.filter(asema=a).first() or Havainto(asema=a)
    osat = {
        "perus": KortinPerustiedot(data, instance=a, prefix="perus"),
        "sahko": SahkoLomake(data, instance=sahko, prefix="sahko"),
        "suunnitelma": SuunnitelmaLomake(data, instance=suunnitelma, prefix="suunnitelma"),
        "havainto": HavaintoLomake(data, instance=havainto, prefix="havainto"),
    }
    rivit = {
        "radiot": RadioRivit(data, instance=a, prefix="radio"),
        "antennit": AntenniRivit(data, instance=a, prefix="antenni", form_kwargs={"asema": a}),
        "syotot": SyottoRivit(data, instance=a, prefix="syotto"),
        "akut": AkkuRivit(data, instance=a, prefix="akku"),
    }
    if data is not None:
        if all(f.is_valid() for f in osat.values()) and all(f.is_valid() for f in rivit.values()):
            with transaction.atomic():
                for f in osat.values():
                    obj = f.save(commit=False)
                    if obj is not a:
                        obj.asema = a
                    obj.save()
                for f in rivit.values():
                    f.save()
            messages.success(request, "Asemakortti tallennettu.")
            if "jatka" in request.POST:
                return redirect("harjoitukset:kortti", tunnus=tunnus, pk=a.pk)
            return redirect(a)
        messages.error(request, "Tarkista punaisella merkityt kentät.")
    from .models import Antenni

    return render(
        request,
        "harjoitukset/kortti_lomake.html",
        {
            "asema": a,
            "harjoitus": a.harjoitus,
            "antennikentat": Antenni.KENTAT_LAJEITTAIN,
            "antennioletukset": Antenni.OLETUKSET,
            **osat,
            **rivit,
        },
    )


@require_POST
def kuva_lisaa(request, tunnus, pk):
    a = _asema(tunnus, pk)
    if not a.voi_kirjata(request.user):
        raise PermissionDenied
    lomake = KuvaLomake(request.POST, request.FILES)
    if lomake.is_valid():
        for tiedosto in lomake.cleaned_data["kuvat"]:
            k = Kuva(
                asema=a,
                tiedosto=tiedosto,
                kuvaus=lomake.cleaned_data["kuvaus"],
                suunta=lomake.cleaned_data["suunta"],
                ladannut=request.user,
            )
            k.save()
            try:
                k.tee_pienoiskuva()
                k.save(update_fields=["pienoiskuva"])
            except Exception:  # kuva näytetään silloin alkuperäisenä
                pass
        messages.success(request, f"Lisätty {len(lomake.cleaned_data['kuvat'])} kuvaa.")
    else:
        for virheet in lomake.errors.values():
            for v in virheet:
                messages.error(request, v)
    return redirect(f"{a.get_absolute_url()}#kuvat")


def kuva_muokkaa(request, tunnus, pk, kuva_pk):
    a = _asema(tunnus, pk)
    k = get_object_or_404(Kuva, pk=kuva_pk, asema=a)
    if not a.voi_kirjata(request.user):
        raise PermissionDenied
    if request.method == "POST":
        if "poista" in request.POST:
            k.delete()
            messages.success(request, "Kuva poistettu.")
            return redirect(f"{a.get_absolute_url()}#kuvat")
        lomake = KuvanTiedot(request.POST, instance=k)
        if lomake.is_valid():
            lomake.save()
            return redirect(f"{a.get_absolute_url()}#kuvat")
    else:
        lomake = KuvanTiedot(instance=k)
    return render(request, "harjoitukset/kuva.html", {"asema": a, "harjoitus": a.harjoitus, "kuva": k, "lomake": lomake})


@require_POST
def kopioi_asema(request, tunnus, lahde_pk):
    """Kopioi aseman kortin edellisestä harjoituksesta pohjaksi (ilman lokia)."""
    h = get_object_or_404(Harjoitus, tunnus=tunnus)
    if not h.voi_muokata(request.user) or not h.edellinen_id:
        raise PermissionDenied
    lahde = get_object_or_404(Asema, pk=lahde_pk, harjoitus_id=h.edellinen_id)
    if h.asemat.filter(tunnus__iexact=lahde.tunnus).exists():
        messages.error(request, "Harjoituksessa on jo asema tällä tunnuksella.")
        return redirect(h)
    with transaction.atomic():
        operaattorit = list(lahde.operaattorit.all())
        radiot = {r.pk: r for r in lahde.radiot.all()}
        uusi = Asema.objects.get(pk=lahde.pk)
        uusi.pk = None
        uusi.harjoitus = h
        uusi.alku = uusi.loppu = None
        uusi.kortin_taytto = ""
        uusi.save()
        uusi.operaattorit.set(operaattorit)
        for osa in ("sijainti", "sahko", "suunnitelma"):
            obj = getattr(lahde, osa, None) if hasattr(lahde, osa) else None
            if obj is not None:
                obj.pk = None
                obj.id = None
                obj.asema = uusi
                obj.save()
        uudet_radiot = {}
        for vanha_pk, r in radiot.items():
            r.pk = None
            r.asema = uusi
            r.save()
            uudet_radiot[vanha_pk] = r
        for rivi in list(lahde.antennit.all()):
            rivi.pk = None
            rivi.asema = uusi
            rivi.radio = uudet_radiot.get(rivi.radio_id)
            rivi.save()
        for joukko in (lahde.syotot.all(), lahde.akut.all()):
            for rivi in list(joukko):
                rivi.pk = None
                rivi.asema = uusi
                if hasattr(rivi, "alku_pct"):
                    rivi.alku_pct = rivi.loppu_pct = rivi.kayttoaika_h = None
                rivi.save()
    messages.success(
        request,
        f"Asema {uusi} kopioitu edellisestä harjoituksesta. Tarkista tiedot. Havainnot ja kuvat jäivät edelliseen harjoitukseen.",
    )
    return redirect(uusi)


# --- Päivystysvuorot ja vuoronvaihto --------------------------------------------------

def _vaihtolomake(asema, data=None):
    from django.utils import timezone

    return VuoronvaihtoLomake(
        data,
        kohdat=Tarkistuskohta.harjoitukselle(asema.harjoitus),
        initial={"aika": timezone.now().replace(second=0, microsecond=0)},
    )


@require_POST
def vuoronvaihto(request, tunnus, pk):
    """Vuoronvaihto: päättää käynnissä olevan vuoron, aloittaa uuden ja tallentaa tarkistuslistan."""
    a = _asema(tunnus, pk)
    if not a.voi_kirjata(request.user):
        raise PermissionDenied
    lomake = _vaihtolomake(a, request.POST)
    if not lomake.is_valid():
        for virheet in lomake.errors.values():
            for v in virheet:
                messages.error(request, v)
        return redirect(f"{a.get_absolute_url()}#vuorot")
    d = lomake.cleaned_data
    with transaction.atomic():
        vanha = a.vuorot.filter(loppu__isnull=True).order_by("-alku").first()
        if vanha:
            vanha.loppu = d["aika"]
            vanha.save(update_fields=["loppu"])
        uusi = Vuoro.objects.create(
            asema=a, paivystaja=d["paivystaja"], paivystaja_nimi=d["paivystaja_nimi"], alku=d["aika"]
        )
        kohdat = [
            {"teksti": k.teksti, "ok": bool(d.get(f"kohta_{k.pk}")), "huom": d.get(f"huom_{k.pk}", "")}
            for k in lomake.kohdat
        ]
        vaihto = Vuoronvaihto.objects.create(
            asema=a, aika=d["aika"], luovutettu_vuoro=vanha, uusi_vuoro=uusi, kohdat=kohdat,
            siirtyvat_tiedot=d["siirtyvat_tiedot"], kirjaaja=request.user,
        )
    puuttuu = len(vaihto.tarkistamatta)
    teksti = f"{'Vuoro vaihdettu' if vanha else 'Vuoro aloitettu'}: {uusi.nimi} päivystää {d['aika']:%H:%M}Z alkaen."
    if puuttuu:
        messages.warning(request, f"{teksti} Tarkistuslistasta jäi {puuttuu} kohtaa kuittaamatta.")
    else:
        messages.success(request, teksti)
    seuraava = request.POST.get("seuraava", "")
    if seuraava.startswith("/") and not seuraava.startswith("//"):
        return redirect(seuraava)
    return redirect(f"{a.get_absolute_url()}#vuorot")


def vuoro_muokkaa(request, tunnus, pk, vuoro_pk=None):
    a = _asema(tunnus, pk)
    if not a.voi_kirjata(request.user):
        raise PermissionDenied
    v = get_object_or_404(Vuoro, pk=vuoro_pk, asema=a) if vuoro_pk else None
    if request.method == "POST" and v and "poista" in request.POST:
        v.delete()
        messages.success(request, "Vuoro poistettu.")
        return redirect(f"{a.get_absolute_url()}#vuorot")
    lomake = VuoroLomake(request.POST or None, instance=v)
    if request.method == "POST" and lomake.is_valid():
        v = lomake.save(commit=False)
        v.asema = a
        v.save()
        messages.success(request, "Vuoro tallennettu.")
        return redirect(f"{a.get_absolute_url()}#vuorot")
    return render(request, "harjoitukset/vuoro.html", {"asema": a, "harjoitus": a.harjoitus, "lomake": lomake, "vuoro": v})


def tarkistuslista(request, tunnus):
    """Harjoituksen johto muokkaa vuoronvaihdon tarkistuslistaa."""
    h = get_object_or_404(Harjoitus, tunnus=tunnus)
    if not h.voi_muokata(request.user):
        raise PermissionDenied
    Tarkistuskohta.harjoitukselle(h)
    rivit = TarkistuslistaRivit(request.POST or None, instance=h, prefix="kohta")
    if request.method == "POST" and rivit.is_valid():
        rivit.save()
        messages.success(request, "Tarkistuslista tallennettu.")
        return redirect("harjoitukset:tarkistuslista", tunnus=h.tunnus)
    return render(request, "harjoitukset/tarkistuslista.html", {"harjoitus": h, "rivit": rivit})


# --- Viestiperusteet --------------------------------------------------------------

def viestiperusteet(request, tunnus, versio=None):
    h = get_object_or_404(Harjoitus, tunnus=tunnus)
    versiot = h.viestiperusteet.select_related("ladannut")
    nykyinen = get_object_or_404(versiot, versio=versio) if versio else versiot.first()
    voi_muokata = h.voi_muokata(request.user)
    lomake = ViestiperusteLomake(request.POST or None, request.FILES or None) if voi_muokata else None
    if request.method == "POST":
        if not voi_muokata:
            raise PermissionDenied
        if lomake.is_valid():
            tiedosto = lomake.cleaned_data["tiedosto"]
            try:
                sisalto = excel.lue(tiedosto)
            except excel.ExcelVirhe as e:
                messages.error(request, str(e))
            else:
                tiedosto.seek(0)
                with transaction.atomic():
                    seuraava = (h.viestiperusteet.aggregate(m=Max("versio"))["m"] or 0) + 1
                    vp = Viestiperusteet(
                        harjoitus=h,
                        versio=seuraava,
                        alkuperainen_nimi=tiedosto.name[:255],
                        muutokset=lomake.cleaned_data["muutokset"],
                        sisalto=sisalto,
                        ladannut=request.user,
                    )
                    vp.tiedosto.save(tiedosto.name, tiedosto, save=False)
                    vp.save()
                messages.success(request, f"Viestiperusteet versio {seuraava} ladattu.")
                return redirect("harjoitukset:viestiperusteet", tunnus=h.tunnus)
    return render(
        request,
        "harjoitukset/viestiperusteet.html",
        {"harjoitus": h, "nykyinen": nykyinen, "versiot": versiot, "lomake": lomake, "uusin": versiot.first()},
    )


def viestiperusteet_lataa(request, tunnus, versio):
    vp = get_object_or_404(Viestiperusteet, harjoitus__tunnus=tunnus, versio=versio)
    return FileResponse(vp.tiedosto.open("rb"), as_attachment=True, filename=f"{tunnus}-viestiperusteet-v{versio}.xlsx")


# --- Muut ----------------------------------------------------------------------------

def media(request, polku):
    """Ladatut tiedostot (kuvat, kuvakkeet, taulukot) vain kirjautuneille."""
    juuri = settings.MEDIA_ROOT.resolve()
    tiedosto = (juuri / polku).resolve()
    if not str(tiedosto).startswith(str(juuri)) or not tiedosto.is_file():
        raise Http404
    vastaus = FileResponse(open(tiedosto, "rb"), content_type=mimetypes.guess_type(tiedosto.name)[0])
    vastaus["Cache-Control"] = "private, max-age=86400"
    return vastaus


def koordinaatti(request):
    """Muuntaa syötetyn koordinaatin kaikkiin muotoihin (lomakkeen esikatselu)."""
    try:
        p = koordinaatit.jasenna(request.GET.get("q", ""))
    except koordinaatit.KoordinaattiVirhe as e:
        return JsonResponse({"virhe": str(e)}, status=400)
    return JsonResponse(
        {"lat": p.lat, "lon": p.lon, "dms": p.dms, "wgs84": p.wgs84, "mgrs": p.mgrs, "tm35fin": p.tm35fin, "lokaattori": p.lokaattori}
    )
