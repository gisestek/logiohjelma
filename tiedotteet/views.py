from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from harjoitukset.models import Harjoitus

from .forms import TiedoteLomake
from .models import Kuittaus, Tiedote


def lista(request, tunnus):
    h = get_object_or_404(Harjoitus, tunnus=tunnus)
    voi_lahettaa = h.voi_muokata(request.user)
    lomake = TiedoteLomake(request.POST or None, harjoitus=h) if voi_lahettaa else None
    if request.method == "POST":
        if not voi_lahettaa:
            raise PermissionDenied
        if lomake.is_valid():
            t = lomake.save(commit=False)
            t.harjoitus = h
            t.lahettaja = request.user
            t.save()
            lomake.save_m2m()
            Kuittaus.objects.get_or_create(tiedote=t, kayttaja=request.user)
            messages.success(request, f"Tiedote lähetetty: {t.vastaanottajat_teksti}.")
            return redirect("tiedotteet:lista", tunnus=h.tunnus)
    tiedotteet = Tiedote.kayttajalle(request.user, h).select_related("lahettaja").prefetch_related("asemat", "kuittaukset__kayttaja")
    kuitatut = set(Kuittaus.objects.filter(kayttaja=request.user, tiedote__harjoitus=h).values_list("tiedote_id", flat=True))
    rivit = []
    for t in tiedotteet:
        rivi = {"tiedote": t, "kuitattu": t.pk in kuitatut}
        if voi_lahettaa:
            vastaanottajat = list(t.vastaanottajat())
            lukeneet = {k.kayttaja_id: k for k in t.kuittaukset.all()}
            rivi["lukeneet"] = [k for k in vastaanottajat if k.pk in lukeneet]
            rivi["lukematta"] = [k for k in vastaanottajat if k.pk not in lukeneet]
            rivi["vastaanottajia"] = len(vastaanottajat)
        rivit.append(rivi)
    return render(request, "tiedotteet/lista.html", {"harjoitus": h, "rivit": rivit, "lomake": lomake})


@require_POST
def kuittaa(request, tunnus, pk):
    h = get_object_or_404(Harjoitus, tunnus=tunnus)
    t = get_object_or_404(Tiedote.kayttajalle(request.user, h), pk=pk)
    Kuittaus.objects.get_or_create(tiedote=t, kayttaja=request.user)
    seuraava = request.POST.get("seuraava", "")
    if seuraava.startswith("/") and not seuraava.startswith("//"):
        return redirect(seuraava)
    return redirect("tiedotteet:lista", tunnus=h.tunnus)


def lukemattomat(request, tunnus):
    """Selaimen taustakysely (minuutin välein): lukemattomien tiedotteiden määrä ja uusin kiireellinen."""
    h = get_object_or_404(Harjoitus, tunnus=tunnus)
    qs = Tiedote.lukemattomat(request.user, h)
    kiire = qs.filter(kiireellinen=True).first()
    return JsonResponse(
        {
            "lkm": qs.count(),
            "kiireellinen": {"id": kiire.pk, "otsikko": kiire.otsikko} if kiire else None,
        }
    )
