import io
import json
from datetime import timedelta

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.core.files.base import ContentFile
from django.db import transaction
from django.db.models import Count, Max
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.views.decorators.http import require_POST
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

from harjoitukset import excel
from harjoitukset.models import Harjoitus, Viestiperusteet
from loki.kaistat import YLEISET_LAHETELAJIT

from . import eteneminen
from .forms import IkkunaLomake, SuunnitelmaLomake
from .models import Viestiikkuna, Viestisuunnitelma

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _harjoitus(request, tunnus):
    h = get_object_or_404(Harjoitus, tunnus=tunnus)
    if not h.voi_muokata(request.user):
        raise PermissionDenied
    return h


def _suunnitelma(request, tunnus, pk):
    h = _harjoitus(request, tunnus)
    return h, get_object_or_404(Viestisuunnitelma, pk=pk, harjoitus=h)


def lista(request, tunnus):
    h = _harjoitus(request, tunnus)
    if request.method == "POST":
        alku = h.alku or timezone.now().replace(minute=0, second=0, microsecond=0)
        loppu = h.loppu if h.loppu and h.loppu > alku else alku + timedelta(days=1)
        if (loppu - alku).days > 14:
            loppu = alku + timedelta(days=14)
        s = Viestisuunnitelma.objects.create(
            harjoitus=h, nimi=request.POST.get("nimi", "").strip()[:100] or "Viestiperusteet", alku=alku, loppu=loppu,
            kausi=eteneminen.kausi_kuukaudesta(alku.month), muokkaaja=request.user,
        )
        return redirect(s)
    return render(request, "suunnittelu/lista.html", {
        "harjoitus": h, "suunnitelmat": h.viestisuunnitelmat.annotate(ikkunoita=Count("ikkunat")),
    })


def editori(request, tunnus, pk):
    h, s = _suunnitelma(request, tunnus, pk)
    lomake = SuunnitelmaLomake(instance=s)
    asemat = list(h.asemat.select_related("sijainti"))
    data = {
        "alku": s.alku.strftime("%Y-%m-%dT%H:%M:%SZ"), "loppu": s.loppu.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "fof2": s.fof2, "etaisyydet": s.etaisyyslista,
        "ikkunat": [_ikkuna_json(s, i) for i in _ikkunat(s)],
        "asemat": [{"id": a.pk, "tunnus": a.tunnus, "kutsu": a.paakutsu} for a in asemat],
        "lajit": [l for l in YLEISET_LAHETELAJIT if l != "MUU"],
    }
    return render(request, "suunnittelu/editori.html", {
        "harjoitus": h, "s": s, "lomake": lomake, "data": data, "asemat": asemat, "taulu": _taulu(s),
    })


@require_POST
def asetukset(request, tunnus, pk):
    h, s = _suunnitelma(request, tunnus, pk)
    lomake = SuunnitelmaLomake(request.POST, instance=s)
    if lomake.is_valid():
        s = lomake.save(commit=False)
        if "laske" in request.POST:
            s.fof2 = eteneminen.fof2_arvio(s.kausi, s.sfi)
            s.fof2_lahde = f"karkea malli ({s.get_kausi_display()}, SFI {s.sfi})"
        s.muokkaaja = request.user
        s.save()
        messages.success(request, "Asetukset tallennettu.")
    else:
        messages.error(request, "Asetuksia ei tallennettu: " + "; ".join(
            f"{k}: {' '.join(v)}" for k, v in lomake.errors.items()))
    return redirect(s)


def _ikkunat(s):
    return s.ikkunat.select_related("johtoasema__sijainti").prefetch_related("asemat__sijainti")


def _ikkuna_json(s, i):
    d = i.json()
    d["varoitukset"] = s.tarkista(i)
    d["vali_km"] = i.tarkasteluvali()
    return d


@require_POST
def ikkuna(request, tunnus, pk, ikkuna_pk=None):
    """JSON: luo tai päivitä ikkuna. Rungossa kentät kuten Viestiikkuna.json()."""
    h, s = _suunnitelma(request, tunnus, pk)
    obj = get_object_or_404(Viestiikkuna, pk=ikkuna_pk, suunnitelma=s) if ikkuna_pk else None
    try:
        d = json.loads(request.body or b"{}")
    except ValueError:
        return JsonResponse({"virhe": "Virheellinen pyyntö."}, status=400)
    if d.get("poista") and obj:
        obj.delete()
        _merkitse(s, request)
        return JsonResponse({"poistettu": ikkuna_pk})
    tiedot = {
        "alku": d.get("alku"), "loppu": d.get("loppu"), "taajuus_mhz": d.get("taajuus"), "kanava": d.get("kanava", ""),
        "lahetelaji": d.get("laji") or "SSB", "alilaji": d.get("alilaji", ""), "kaytto": d.get("kaytto", ""),
        "johtoasema": d.get("johtoasema") or "", "asemat": d.get("asemat") or [],
        "etaisyys_km": d.get("etaisyys") if d.get("etaisyys") not in (None, "") else "", "huom": d.get("huom", ""),
    }
    for k in ("alku", "loppu"):
        arvo = parse_datetime(tiedot[k] or "")
        tiedot[k] = arvo.strftime("%Y-%m-%d %H:%M:%S") if arvo else ""
    lomake = IkkunaLomake(tiedot, instance=obj, suunnitelma=s)
    if not lomake.is_valid():
        return JsonResponse({"virhe": "; ".join(f"{k}: {' '.join(v)}" for k, v in lomake.errors.items())}, status=400)
    with transaction.atomic():
        i = lomake.save()
        _merkitse(s, request)
    i = _ikkunat(s).get(pk=i.pk)
    return JsonResponse({"ikkuna": _ikkuna_json(s, i)})


def _merkitse(s, request):
    s.muokkaaja = request.user
    s.save(update_fields=["muokattu", "muokkaaja"])


def taulukko(request, tunnus, pk):
    h, s = _suunnitelma(request, tunnus, pk)
    return render(request, "suunnittelu/_taulu.html", {"taulu": _taulu(s), "harjoitus": h, "s": s})


@require_POST
def kopioi_ikkuna_paivat(request, tunnus, pk):
    """Kopioi ensimmäisen vuorokauden ikkunat suunnitelman muille vuorokausille (toistuva aikataulu)."""
    h, s = _suunnitelma(request, tunnus, pk)
    ensimmainen = s.alku + timedelta(days=1)
    pohja = list(_ikkunat(s).filter(alku__lt=ensimmainen))
    luotu = 0
    paiva = 1
    while s.alku + timedelta(days=paiva) < s.loppu:
        siirto = timedelta(days=paiva)
        for i in pohja:
            if i.alku + siirto >= s.loppu:
                continue
            if s.ikkunat.filter(alku=i.alku + siirto, taajuus_mhz=i.taajuus_mhz).exists():
                continue
            uusi = Viestiikkuna.objects.create(
                suunnitelma=s, alku=i.alku + siirto, loppu=min(i.loppu + siirto, s.loppu), taajuus_mhz=i.taajuus_mhz,
                kanava=i.kanava, lahetelaji=i.lahetelaji, alilaji=i.alilaji, kaytto=i.kaytto, johtoasema=i.johtoasema,
                etaisyys_km=i.etaisyys_km, huom=i.huom,
            )
            uusi.asemat.set(i.asemat.all())
            luotu += 1
        paiva += 1
    messages.success(request, f"Kopioitiin {luotu} ikkunaa seuraaville vuorokausille.")
    return redirect(s)


# --- Taulukko, Excel ja julkaisu -------------------------------------------------------------

def _kanavat(ikkunat):
    """(taajuus, laji) → kanava. Annetut nimet säilyvät, muut numeroidaan K1, K2… ensiesiintymän mukaan."""
    kanavat, kaytetyt = {}, set()
    for i in ikkunat:
        avain = (i.taajuus_mhz, i.lahetelaji)
        if i.kanava and avain not in kanavat:
            kanavat[avain] = i.kanava
            kaytetyt.add(i.kanava)
    n = 1
    for i in ikkunat:
        avain = (i.taajuus_mhz, i.lahetelaji)
        if avain not in kanavat:
            while f"K{n}" in kaytetyt:
                n += 1
            kanavat[avain] = f"K{n}"
            kaytetyt.add(f"K{n}")
    return kanavat


def _taajuusteksti(f):
    return f"{f.normalize():f}" if f is not None else ""


def _taulu(s):
    ikkunat = list(_ikkunat(s))
    kanavat = _kanavat(ikkunat)
    aikataulu = []
    for i in ikkunat:
        aikataulu.append({
            "ikkuna": i, "kanava": kanavat[(i.taajuus_mhz, i.lahetelaji)], "taajuus": _taajuusteksti(i.taajuus_mhz),
            "osallistujat": i.osallistujat_teksti(), "varoitukset": s.tarkista(i), "vali": i.tarkasteluvali(),
        })
    taajuudet = {}
    for r in aikataulu:
        i = r["ikkuna"]
        t = taajuudet.setdefault(r["kanava"], {"kanava": r["kanava"], "taajuus": r["taajuus"], "laji": i.lahetelaji,
                                               "alilaji": i.alilaji, "kaytot": [], "ajat": []})
        if i.kaytto and i.kaytto not in t["kaytot"]:
            t["kaytot"].append(i.kaytto)
        t["ajat"].append(f"{i.alku:%d.%m. %H:%M}–{i.loppu:%H:%M}")
    etenemis = []
    valit = s.etaisyyslista
    for tunti in range(24):
        f = s.fof2[tunti]
        etenemis.append({"tunti": tunti, "fof2": f, "fot": [round(eteneminen.fot(f, d), 1) for d in valit],
                         "muf": [round(eteneminen.muf(f, d), 1) for d in valit]})
    return {"aikataulu": aikataulu, "taajuudet": sorted(taajuudet.values(), key=lambda t: _kanavajarjestys(t["kanava"])),
            "eteneminen": etenemis, "valit": valit,
            "varoituksia": sum(1 for r in aikataulu if r["varoitukset"])}


def _kanavajarjestys(nimi):
    numero = "".join(c for c in nimi if c.isdigit())
    return (nimi.rstrip("0123456789"), int(numero) if numero else 0, nimi)


OTSIKKO = PatternFill("solid", fgColor="DCE3EC")
VAROITUS = PatternFill("solid", fgColor="FDE2E2")


def _lehti(kirja, nimi, otsikko, sarakkeet, rivit, varoitusrivit=()):
    ws = kirja.create_sheet(nimi)
    ws.append([otsikko])
    ws.append(["Laadittu viestiperusteiden suunnittelutyökalulla. Ajat UTC."])
    ws.append([])
    ws.append(sarakkeet)
    leveys = max(1, len(sarakkeet))
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=leveys)
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=leveys)
    ws["A1"].font = Font(bold=True, size=13)
    for solu in ws[4]:
        solu.font = Font(bold=True)
        solu.fill = OTSIKKO
    for n, rivi in enumerate(rivit):
        ws.append(rivi)
        if n in varoitusrivit:
            for solu in ws[ws.max_row]:
                solu.fill = VAROITUS
    for i, s in enumerate(sarakkeet, start=1):
        pisin = max([len(str(s))] + [len(str(r[i - 1])) for r in rivit if i - 1 < len(r)])
        ws.column_dimensions[ws.cell(4, i).column_letter].width = min(max(8, pisin + 2), 60)
        for solu in ws[ws.cell(4, i).column_letter][4:]:
            solu.alignment = Alignment(wrap_text=True, vertical="top")
    return ws


def tyokirja(s):
    taulu = _taulu(s)
    kirja = Workbook()
    kirja.remove(kirja.active)
    h = s.harjoitus
    _lehti(kirja, "Yleistä", f"VIESTIPERUSTEET – {h.nimi.upper()}", ["Kohta", "Sisältö"], [
        ["Harjoitus", h.nimi], ["Suunnitelma", s.nimi],
        ["Aika", f"{s.alku:%Y-%m-%d %H:%M} – {s.loppu:%Y-%m-%d %H:%M} UTC"],
        ["Etenemisarvio", f"{s.fof2_lahde}. Vuodenaika {s.get_kausi_display()}, SFI {s.sfi}."],
        ["Huomiot", s.huom], ["Laadittu", timezone.now().strftime("%Y-%m-%d %H:%M UTC")],
    ])
    _lehti(kirja, "Taajuudet", "TAAJUUDET JA KANAVAT",
           ["Kanava", "Taajuus MHz", "Lähetelaji", "Alilaji", "Käyttö", "Aikaikkunat (UTC)"],
           [[t["kanava"], t["taajuus"], t["laji"], t["alilaji"], "; ".join(t["kaytot"]), ", ".join(t["ajat"])]
            for t in taulu["taajuudet"]])
    rivit, varoitukset = [], set()
    for n, r in enumerate(taulu["aikataulu"]):
        i = r["ikkuna"]
        rivit.append([f"{i.alku:%d.%m. %H:%M}", f"{i.loppu:%d.%m. %H:%M}", r["kanava"], r["taajuus"], i.lahetelaji,
                      i.johtoasema.tunnus if i.johtoasema else "", r["osallistujat"], i.kaytto, i.huom,
                      " ".join(r["varoitukset"])])
        if r["varoitukset"]:
            varoitukset.add(n)
    _lehti(kirja, "Yhteysaikataulu", "YHTEYSAIKATAULU",
           ["Alku (UTC)", "Loppu (UTC)", "Kanava", "Taajuus MHz", "Lähetelaji", "Johtoasema", "Osallistujat", "Käyttö",
            "Huomiot", "Etenemishuomio"], rivit, varoitukset)
    _lehti(kirja, "Etenemisarvio", "ETENEMISARVIO (KARKEA, EI ENNUSTE)",
           ["UTC", "foF2 MHz (NVIS-yläraja)"] + [f"FOT {d} km" for d in taulu["valit"]] + [f"MUF {d} km" for d in taulu["valit"]],
           [[f"{e['tunti']:02d}", e["fof2"]] + e["fot"] + e["muf"] for e in taulu["eteneminen"]])
    puskuri = io.BytesIO()
    kirja.save(puskuri)
    return puskuri.getvalue()


def vienti(request, tunnus, pk):
    h, s = _suunnitelma(request, tunnus, pk)
    vastaus = HttpResponse(tyokirja(s), content_type=XLSX)
    vastaus["Content-Disposition"] = f'attachment; filename="{h.tunnus}-viestiperusteet-luonnos.xlsx"'
    return vastaus


@require_POST
def julkaise(request, tunnus, pk):
    """Tallentaa suunnitelman uudeksi viestiperusteiden versioksi, jonka kaikki osallistujat näkevät."""
    h, s = _suunnitelma(request, tunnus, pk)
    if not s.ikkunat.exists():
        messages.error(request, "Suunnitelmassa ei ole yhtään viestintäikkunaa.")
        return redirect(s)
    data = tyokirja(s)
    with transaction.atomic():
        seuraava = (h.viestiperusteet.aggregate(m=Max("versio"))["m"] or 0) + 1
        nimi = f"{h.tunnus}-viestiperusteet-v{seuraava}.xlsx"
        vp = Viestiperusteet(
            harjoitus=h, versio=seuraava, alkuperainen_nimi=nimi,
            muutokset=(request.POST.get("muutokset", "").strip() or f"Julkaistu suunnitelmasta {s.nimi}.")[:2000],
            sisalto=excel.lue(io.BytesIO(data)), ladannut=request.user,
        )
        vp.tiedosto.save(nimi, ContentFile(data), save=False)
        vp.save()
    messages.success(request, f"Julkaistu viestiperusteiden versioksi {seuraava}.")
    return redirect("harjoitukset:viestiperusteet", tunnus=h.tunnus)


@require_POST
def poista(request, tunnus, pk):
    h, s = _suunnitelma(request, tunnus, pk)
    s.delete()
    messages.success(request, "Suunnitelma poistettu.")
    return redirect("suunnittelu:lista", tunnus=h.tunnus)
