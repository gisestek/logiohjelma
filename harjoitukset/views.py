from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render

from . import koordinaatit
from .forms import AsemaLomake, HarjoitusLomake
from .models import Asema, Harjoitus


def lista(request):
    harjoitukset = Harjoitus.objects.annotate(
        asemia=Count("asemat", distinct=True), yhteyksia=Count("yhteydet", distinct=True)
    )
    return render(request, "harjoitukset/lista.html", {"harjoitukset": harjoitukset})


def harjoitus(request, tunnus):
    h = get_object_or_404(Harjoitus, tunnus=tunnus)
    asemat = (
        h.asemat.select_related("sijainti", "vastaava")
        .prefetch_related("operaattorit")
        .annotate(
            kirjauksia=Count("yhteydet", distinct=True),
            onnistuneita=Count("yhteydet", filter=Q(yhteydet__tulos="onnistui"), distinct=True),
        )
    )
    return render(
        request,
        "harjoitukset/harjoitus.html",
        {"harjoitus": h, "asemat": asemat, "voi_muokata": h.voi_muokata(request.user)},
    )


def harjoitus_muokkaa(request, tunnus=None):
    h = get_object_or_404(Harjoitus, tunnus=tunnus) if tunnus else None
    if h is None and not request.user.is_staff:
        raise PermissionDenied
    if h is not None and not h.voi_muokata(request.user):
        raise PermissionDenied
    lomake = HarjoitusLomake(request.POST or None, instance=h)
    if request.method == "POST" and lomake.is_valid():
        h = lomake.save()
        messages.success(request, "Harjoitus tallennettu.")
        return redirect(h)
    return render(request, "harjoitukset/harjoitus_lomake.html", {"lomake": lomake, "harjoitus": h})


def asema(request, tunnus, pk):
    a = get_object_or_404(Asema.objects.select_related("harjoitus", "sijainti", "vastaava"), pk=pk, harjoitus__tunnus=tunnus)
    return render(
        request,
        "harjoitukset/asema.html",
        {
            "asema": a,
            "harjoitus": a.harjoitus,
            "voi_muokata": a.voi_kirjata(request.user),
            "viimeisimmat": a.yhteydet.select_related("vasta_asema")[:20],
        },
    )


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


def koordinaatti(request):
    """Muuntaa syötetyn koordinaatin kaikkiin muotoihin (lomakkeen esikatselu)."""
    try:
        p = koordinaatit.jasenna(request.GET.get("q", ""))
    except koordinaatit.KoordinaattiVirhe as e:
        return JsonResponse({"virhe": str(e)}, status=400)
    return JsonResponse(
        {"lat": p.lat, "lon": p.lon, "wgs84": p.wgs84, "mgrs": p.mgrs, "tm35fin": p.tm35fin, "lokaattori": p.lokaattori}
    )
