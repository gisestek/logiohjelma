from collections import Counter, defaultdict

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from harjoitukset.models import Harjoitus
from harjoitukset.valinta import aktiivinen

from .forms import lomakeluokka
from .models import Energiakirjaus, Operaattorimerkinta
from .rekisteri import ENERGIA_PAPERI, LAJIT, arvo


def _laji(nimi):
    if nimi not in LAJIT:
        raise Http404
    return LAJIT[nimi]


def _oma_asema(request, h):
    a = aktiivinen(request)
    return a if a and a.harjoitus_id == h.pk else None


def _voi_muokata(kayttaja, h, obj):
    if h.voi_muokata(kayttaja):
        return True
    if getattr(obj, "kirjaaja_id", None) == kayttaja.pk:
        return True
    if isinstance(obj, Operaattorimerkinta):
        return obj.kayttaja_id == kayttaja.pk
    asema = getattr(obj, "asema", None)
    return bool(asema and asema.voi_kirjata(kayttaja))


def hakemisto(request, tunnus):
    h = get_object_or_404(Harjoitus, tunnus=tunnus)
    oma = _oma_asema(request, h)
    lajit = []
    for laji in LAJIT.values():
        qs = laji.malli.objects.filter(harjoitus=h)
        if oma and laji.tunnus != "operaattori":
            qs = qs.filter(asema=oma)
        lajit.append({"laji": laji, "lkm": qs.count()})
    return render(request, "lomakkeet/hakemisto.html", {
        "harjoitus": h, "lajit": lajit, "oma_asema": oma, "asemat": h.asemat.all(),
        "energialahteet": Energiakirjaus.Lahde.choices,
    })


def lista(request, tunnus, laji):
    h = get_object_or_404(Harjoitus, tunnus=tunnus)
    laji = _laji(laji)
    oma = _oma_asema(request, h)
    qs = laji.malli.objects.filter(harjoitus=h).select_related(*(["asema"] if hasattr(laji.malli, "asema") else []))
    if laji.tunnus == "operaattori":
        qs = qs.select_related("kayttaja")
    asema_id = request.GET.get("asema", "")
    if oma and laji.tunnus != "operaattori":
        qs = qs.filter(asema=oma)
    elif asema_id.isdigit():
        qs = qs.filter(asema_id=int(asema_id))
    rivit = [{"obj": o, "arvot": [arvo(o, s) for s in laji.sarakkeet], "voi_muokata": _voi_muokata(request.user, h, o)}
             for o in qs[:500]]
    yhteenveto = YHTEENVEDOT.get(laji.tunnus, lambda q: None)(list(qs))
    return render(request, "lomakkeet/lista.html", {
        "harjoitus": h, "laji": laji, "rivit": rivit, "otsikot": [s[0] for s in laji.sarakkeet], "oma_asema": oma,
        "asemat": h.asemat.all(), "valittu_asema": asema_id, "yhteenveto": yhteenveto,
    })


def muokkaa(request, tunnus, laji, pk=None):
    h = get_object_or_404(Harjoitus, tunnus=tunnus)
    laji = _laji(laji)
    obj = get_object_or_404(laji.malli, pk=pk, harjoitus=h) if pk else None
    if obj is not None and not _voi_muokata(request.user, h, obj):
        raise PermissionDenied
    Lomake = lomakeluokka(laji)
    lomake = Lomake(request.POST or None, instance=obj, kayttaja=request.user, harjoitus=h,
                    lukittu_asema=_oma_asema(request, h))
    if laji.asema_pakollinen and not lomake.fields["asema"].queryset.exists():
        messages.error(request, "Sinua ei ole liitetty yhdenkään aseman operaattoriksi.")
        return redirect("lomakkeet:hakemisto", tunnus=h.tunnus)
    if request.method == "GET" and not obj:
        for k in ("lahde", "asema"):
            if request.GET.get(k) and k in lomake.fields:
                lomake.initial[k] = request.GET[k]
    if request.method == "POST" and lomake.is_valid():
        uusi = lomake.save()
        numero = getattr(uusi, "numero", "")
        messages.success(request, f"Hätäilmoitus {numero} tallennettu." if numero else "Tallennettu.")
        if "uusi" in request.POST:
            return redirect("lomakkeet:uusi", tunnus=h.tunnus, laji=laji.tunnus)
        return redirect("lomakkeet:lista", tunnus=h.tunnus, laji=laji.tunnus)
    return render(request, "lomakkeet/lomake.html", {
        "harjoitus": h, "laji": laji, "lomake": lomake, "obj": obj, "riippuvuudet": lomake.riippuvuudet(),
    })


@require_POST
def poista(request, tunnus, laji, pk):
    h = get_object_or_404(Harjoitus, tunnus=tunnus)
    laji = _laji(laji)
    obj = get_object_or_404(laji.malli, pk=pk, harjoitus=h)
    if not _voi_muokata(request.user, h, obj):
        raise PermissionDenied
    obj.delete()
    messages.success(request, "Merkintä poistettu.")
    return redirect("lomakkeet:lista", tunnus=h.tunnus, laji=laji.tunnus)


def tulosta(request, tunnus):
    """Tyhjät A5-vihkon sivut. ?lomake=…(useita) &asema=pk &sivuja=N &lahde=… (energia)."""
    h = get_object_or_404(Harjoitus, tunnus=tunnus)
    valitut = [l for l in request.GET.getlist("lomake") if l in LAJIT] or list(LAJIT)
    try:
        sivuja = max(1, min(int(request.GET.get("sivuja", 1)), 40))
    except ValueError:
        sivuja = 1
    asema = None
    if request.GET.get("asema", "").isdigit():
        asema = h.asemat.filter(pk=int(request.GET["asema"])).first()
    lahteet = [l for l in request.GET.getlist("lahde") if l in ENERGIA_PAPERI] or ["aggregaatti", "energiapankki", "ajoneuvo"]
    sivut = []
    for tunnus_ in valitut:
        laji = LAJIT[tunnus_]
        if tunnus_ == "energia":
            for lahde in lahteet:
                sarakkeet = ENERGIA_PAPERI[lahde]
                for _ in range(sivuja):
                    sivut.append({"laji": laji, "lahde": dict(Energiakirjaus.Lahde.choices)[lahde], "sarakkeet": sarakkeet,
                                  "rivit": range(14)})
        else:
            for _ in range(sivuja):
                sivut.append({"laji": laji, "sarakkeet": laji.paperi, "rivit": range(laji.paperirivit)})
    return render(request, "lomakkeet/tulosta.html", {
        "harjoitus": h, "sivut": sivut, "asema": asema, "kansi": request.GET.get("kansi") == "1",
        "valitut": [LAJIT[v] for v in valitut], "lyhenteet": Operaattorimerkinta.LYHENTEET,
        "toiminnat": Operaattorimerkinta.Toiminta.choices,
    })


# --- Yhteenvedot ----------------------------------------------------------------------

def _energia(merkinnat):
    ryhmat = defaultdict(list)
    for m in merkinnat:
        ryhmat[(m.asema.tunnus, m.get_lahde_display(), m.laite)].append(m)
    tulos = []
    for (asema, lahde, laite), ms in sorted(ryhmat.items()):
        ms.sort(key=lambda m: m.aika)
        tankattu = sum(m.tankattu_l or 0 for m in ms)
        tunnit = [m.kayntitunnit for m in ms if m.kayntitunnit is not None]
        km = [m.matkamittari_km for m in ms if m.matkamittari_km is not None]
        varaus = [m.varaus_pct for m in ms if m.varaus_pct is not None]
        kayty = (max(tunnit) - min(tunnit)) if len(tunnit) > 1 else None
        ajettu = (max(km) - min(km)) if len(km) > 1 else None
        tulos.append({
            "asema": asema, "lahde": lahde, "laite": laite, "lkm": len(ms), "tankattu": tankattu,
            "kayty_h": kayty, "l_h": round(tankattu / kayty, 2) if kayty and tankattu else None,
            "ajettu_km": ajettu, "l_100km": round(tankattu / ajettu * 100, 1) if ajettu and tankattu else None,
            "varaus_min": min(varaus) if varaus else None, "varaus_viim": varaus[-1] if varaus else None,
            "jakso": f"{ms[0].aika:%d.%m. %H:%M} – {ms[-1].aika:%d.%m. %H:%M}",
        })
    return {"tyyppi": "energia", "rivit": tulos}


def _operaattori(merkinnat):
    henkilot = defaultdict(list)
    for m in merkinnat:
        henkilot[m.henkilo].append(m)
    nyt = timezone.now()
    tulos = []
    for nimi, ms in sorted(henkilot.items()):
        ms.sort(key=lambda m: m.alku)
        tunnit = Counter()
        for m in ms:
            tunnit[m.toiminta] += (m.kesto_h or 0)
        unet = [m for m in ms if m.toiminta == "uni"]
        # Pisin valveillaolo: aika unijaksojen välillä (ensimmäisestä merkinnästä viimeiseen)
        rajat = [ms[0].alku] + [x for u in unet for x in (u.alku, u.loppu or u.alku)] + [max(m.loppu or m.alku for m in ms)]
        valveilla = [(rajat[i + 1] - rajat[i]).total_seconds() / 3600 for i in range(0, len(rajat) - 1, 2)]
        ruoat = [m for m in ms if m.toiminta == "ruokailu"]
        vireys = [m.vireys for m in ms if m.vireys]
        tulos.append({
            "nimi": nimi,
            "tunnit": [(lyhyt, round(tunnit[k], 1)) for k, lyhyt in Operaattorimerkinta.Toiminta.choices if tunnit[k]],
            "uni_h": round(tunnit["uni"], 1), "valveilla_max_h": round(max(valveilla), 1) if valveilla else None,
            "ruokailuja": len(ruoat), "viimeisin_ruoka": ruoat[-1].alku if ruoat else None,
            "vireys_ka": round(sum(vireys) / len(vireys), 1) if vireys else None, "vireys_viim": vireys[-1] if vireys else None,
            "ruoasta_h": round((nyt - ruoat[-1].alku).total_seconds() / 3600, 1) if ruoat else None,
        })
    return {"tyyppi": "operaattori", "rivit": tulos}


def _hata(merkinnat):
    viiveet = [m.viive_min for m in merkinnat if m.viive_min is not None]
    return {
        "tyyppi": "hata", "lkm": len(merkinnat), "valitetty": len(viiveet),
        "kuitattu": sum(1 for m in merkinnat if m.tila == "kuitattu"),
        "puutteellisia": sum(1 for m in merkinnat if m.tarkistuspuutteet),
        "viive_ka": round(sum(viiveet) / len(viiveet)) if viiveet else None, "viive_max": max(viiveet) if viiveet else None,
        "poikkeamia": sum(1 for m in merkinnat if m.poikkeamat),
    }


def _kuuluvuus(merkinnat):
    ryhmat = defaultdict(Counter)
    for m in merkinnat:
        ryhmat[(m.vasta_asema.upper(), m.get_valine_display(), m.get_radio_display())][m.tulos or "?"] += 1
    return {"tyyppi": "kuuluvuus", "rivit": [
        {"vasta": v, "valine": va, "radio": r, **c, "yht": sum(c.values())} for (v, va, r), c in sorted(ryhmat.items())
    ]}


YHTEENVEDOT = {"energia": _energia, "operaattori": _operaattori, "hata": _hata, "kuuluvuus": _kuuluvuus}
