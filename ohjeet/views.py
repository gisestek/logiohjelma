from django import forms
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render

from .models import Ohjesivu
from .muotoilu import muotoile


class OhjeLomake(forms.ModelForm):
    class Meta:
        model = Ohjesivu
        fields = ["otsikko", "tunnus", "jarjestys", "sisalto"]
        widgets = {"sisalto": forms.Textarea(attrs={"rows": 28, "class": "mono"})}


def hakemisto(request):
    return render(request, "ohjeet/hakemisto.html", {"sivut": Ohjesivu.objects.all()})


def sivu(request, tunnus):
    s = get_object_or_404(Ohjesivu, tunnus=tunnus)
    return render(
        request, "ohjeet/sivu.html", {"sivu": s, "sisalto": muotoile(s.sisalto), "sivut": Ohjesivu.objects.all()}
    )


def muokkaa(request, tunnus=None):
    if not request.user.is_staff:
        raise PermissionDenied
    s = get_object_or_404(Ohjesivu, tunnus=tunnus) if tunnus else None
    lomake = OhjeLomake(request.POST or None, instance=s)
    if request.method == "POST":
        if "poista" in request.POST and s:
            s.delete()
            messages.success(request, "Ohjesivu poistettu.")
            return redirect("ohjeet:hakemisto")
        if "esikatselu" not in request.POST and lomake.is_valid():
            s = lomake.save(commit=False)
            s.muokkaaja = request.user
            s.save()
            messages.success(request, "Ohjesivu tallennettu.")
            return redirect(s)
    esikatselu = muotoile(lomake["sisalto"].value() or "")
    return render(request, "ohjeet/muokkaa.html", {"lomake": lomake, "sivu": s, "esikatselu": esikatselu})
