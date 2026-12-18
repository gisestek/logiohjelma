from django import forms
from django.contrib.auth import get_user_model

from . import koordinaatit
from .models import Asema, Harjoitus, Sijainti

DT = forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M")


def _kayttajat():
    return get_user_model().objects.filter(is_active=True).order_by("username")


class HarjoitusLomake(forms.ModelForm):
    class Meta:
        model = Harjoitus
        fields = ["nimi", "tunnus", "kuvake", "alku", "loppu", "edellinen", "kuvaus", "tavoitteet", "johto", "lukittu"]
        widgets = {"alku": DT, "loppu": DT, "johto": forms.CheckboxSelectMultiple}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["johto"].queryset = _kayttajat()
        if self.instance.pk:
            self.fields["edellinen"].queryset = Harjoitus.objects.exclude(pk=self.instance.pk)


class AsemaLomake(forms.ModelForm):
    koordinaatti = forms.CharField(
        required=False, max_length=100,
        help_text="WGS84 asteina, minuutteina ja sekunteina (esim. 65°00'36\"N 25°28'12\"E), desimaaliasteina, MGRS, Maidenhead tai ETRS-TM35FIN.",
    )
    korkeus_m = forms.FloatField(label="Korkeus merenpinnasta (m)", required=False)
    sijainti_kuvaus = forms.CharField(label="Paikan kuvaus / ajo-ohje", required=False, widget=forms.Textarea(attrs={"rows": 2}))
    maasto = forms.CharField(label="Maasto ja esteet", required=False, widget=forms.Textarea(attrs={"rows": 2}))
    lahde = forms.CharField(label="Paikannuksen lähde", required=False, max_length=100)
    kulku = forms.CharField(label="Kulkuyhteys ja pysäköinti", required=False, widget=forms.Textarea(attrs={"rows": 2}))
    lupa = forms.CharField(label="Lupa / maanomistajan yhteystieto", required=False, widget=forms.Textarea(attrs={"rows": 2}))

    class Meta:
        model = Asema
        fields = ["tunnus", "kutsut", "tyyppi", "vastaava", "operaattorit", "operaattorit_muut", "alku", "loppu", "kortin_taytto"]
        widgets = {"alku": DT, "loppu": DT, "operaattorit": forms.CheckboxSelectMultiple}

    def __init__(self, *args, harjoitus=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.harjoitus = harjoitus or self.instance.harjoitus
        self.fields["vastaava"].queryset = _kayttajat()
        self.fields["operaattorit"].queryset = _kayttajat()
        sijainti = getattr(self.instance, "sijainti", None) if self.instance.pk else None
        if sijainti:
            self.initial.update(
                koordinaatti=sijainti.syotetty or sijainti.dms,
                korkeus_m=sijainti.korkeus_m,
                sijainti_kuvaus=sijainti.kuvaus,
                maasto=sijainti.maasto,
                lahde=sijainti.lahde,
                kulku=sijainti.kulku,
                lupa=sijainti.lupa,
            )

    def clean_tunnus(self):
        tunnus = self.cleaned_data["tunnus"].strip()
        muut = Asema.objects.filter(harjoitus=self.harjoitus, tunnus__iexact=tunnus).exclude(pk=self.instance.pk)
        if muut.exists():
            raise forms.ValidationError("Harjoituksessa on jo asema tällä tunnuksella.")
        return tunnus

    def clean_kutsut(self):
        kutsut = [k.strip().upper() for k in self.cleaned_data["kutsut"].replace(";", ",").split(",") if k.strip()]
        muut = Asema.objects.filter(harjoitus=self.harjoitus).exclude(pk=self.instance.pk)
        for asema in muut:
            yhteiset = set(kutsut) & set(asema.kutsulista)
            if yhteiset:
                raise forms.ValidationError(f"Kutsu {', '.join(sorted(yhteiset))} on jo asemalla {asema}.")
        return ", ".join(kutsut)

    def clean_koordinaatti(self):
        teksti = self.cleaned_data["koordinaatti"].strip()
        if not teksti:
            self.piste = None
            return ""
        try:
            self.piste = koordinaatit.jasenna(teksti)
        except koordinaatit.KoordinaattiVirhe as e:
            raise forms.ValidationError(str(e)) from e
        return teksti

    def save(self, commit=True):
        asema = super().save(commit=False)
        asema.harjoitus = self.harjoitus
        asema.save()
        self.save_m2m()
        if self.piste:
            Sijainti.objects.update_or_create(
                asema=asema,
                defaults=dict(
                    lat=self.piste.lat,
                    lon=self.piste.lon,
                    syotetty=self.cleaned_data["koordinaatti"],
                    korkeus_m=self.cleaned_data.get("korkeus_m"),
                    kuvaus=self.cleaned_data.get("sijainti_kuvaus", ""),
                    maasto=self.cleaned_data.get("maasto", ""),
                    lahde=self.cleaned_data.get("lahde", ""),
                    kulku=self.cleaned_data.get("kulku", ""),
                    lupa=self.cleaned_data.get("lupa", ""),
                ),
            )
        elif not self.cleaned_data["koordinaatti"]:
            Sijainti.objects.filter(asema=asema).delete()
        return asema


# --- Asemakortti ------------------------------------------------------------------

from django.forms import inlineformset_factory  # noqa: E402
from .models import Akku, Antenni, Havainto, Kuva, Radio, Sahko, Suunnitelma, Syotto  # noqa: E402


PIENI = forms.Textarea(attrs={"rows": 2})


class KortinPerustiedot(forms.ModelForm):
    class Meta:
        model = Asema
        fields = ["radio_lisalaitteet", "antenni_masto", "antenni_pystytys", "syotto_varaosat"]
        widgets = {"radio_lisalaitteet": PIENI, "antenni_masto": PIENI, "syotto_varaosat": PIENI}


class SahkoLomake(forms.ModelForm):
    class Meta:
        model = Sahko
        exclude = ["asema"]
        widgets = {"maadoitus": PIENI, "aggregaatti": PIENI}


class SuunnitelmaLomake(forms.ModelForm):
    class Meta:
        model = Suunnitelma
        exclude = ["asema"]
        widgets = {k: PIENI for k in ["taajuudet", "vastaasemat", "aikataulu", "varayhteydet"]}


class HavaintoLomake(forms.ModelForm):
    class Meta:
        model = Havainto
        exclude = ["asema"]
        widgets = {k: PIENI for k in ["toimi", "ongelmat", "hairiot", "saa", "varusteet", "ensi_kerralla"]}


RADION_ALUEET = [
    "HF yleispeitto 1.6–30 MHz", "160m", "80m", "60m", "40m", "30m", "20m", "17m", "15m", "12m", "10m",
    "6m", "4m", "2m", "70cm", "VHF muu", "UHF muu",
]


def _monivalinta(arvot, nykyinen):
    """Valintaruudut vakiolistasta. Vanhat vapaatekstiarvot säilyvät valintoina."""
    olemassa = [a.strip() for a in (nykyinen or "").replace(";", ",").split(",") if a.strip()]
    kaikki = list(arvot) + [a for a in olemassa if a.upper() not in {x.upper() for x in arvot}]
    return [(a, a) for a in kaikki]


Valintaruudut = forms.CheckboxSelectMultiple


class RadioLomake(forms.ModelForm):
    alueet = forms.MultipleChoiceField(label="Taajuusalueet", required=False, widget=Valintaruudut)
    lahetelajit = forms.MultipleChoiceField(label="Lähetelajit", required=False, widget=Valintaruudut)

    class Meta:
        model = Radio
        fields = ["nro", "malli", "tunniste", "alueet", "lahetelajit", "teho_max_w", "ohjelmisto", "huom"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from loki.kaistat import YLEISET_LAHETELAJIT

        alueet = self.instance.alueet if self.instance.pk else ""
        lajit = self.instance.lahetelajit if self.instance.pk else ""
        self.fields["alueet"].choices = _monivalinta(RADION_ALUEET, alueet)
        self.fields["lahetelajit"].choices = _monivalinta([l for l in YLEISET_LAHETELAJIT if l != "MUU"], lajit)
        if self.instance.pk:
            self.initial["alueet"] = [a.strip() for a in alueet.replace(";", ",").split(",") if a.strip()]
            valinnat = {c.upper(): c for c, _ in self.fields["lahetelajit"].choices}
            self.initial["lahetelajit"] = [
                valinnat.get(l.strip().upper(), l.strip()) for l in lajit.replace(";", ",").split(",") if l.strip()
            ]

    def clean_alueet(self):
        return ", ".join(self.cleaned_data["alueet"])

    def clean_lahetelajit(self):
        return ", ".join(self.cleaned_data["lahetelajit"])


class AntenniLomake(forms.ModelForm):
    class Meta:
        model = Antenni
        fields = [
            "nro", "laji", "tyyppi", "malli", "alue", "radio", "polarisaatio", "sateilykuvio", "korkeus_m",
            "lanka_suunta_ast", "atsimuutti_ast", "pituus_m", "kulma_ast", "vahvistus_dbi", "elementit",
            "vastapainot", "maadoitus", "swr", "huom",
        ]

    def __init__(self, *args, asema=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["radio"].queryset = Radio.objects.filter(asema=asema) if asema else Radio.objects.none()
        self.fields["lanka_suunta_ast"].widget.attrs.update(min=0, max=179)
        self.fields["atsimuutti_ast"].widget.attrs.update(min=0, max=359)

    def clean_lanka_suunta_ast(self):
        v = self.cleaned_data["lanka_suunta_ast"]
        return v % 180 if v is not None else None

    def clean_atsimuutti_ast(self):
        v = self.cleaned_data["atsimuutti_ast"]
        return v % 360 if v is not None else None


RadioRivit = inlineformset_factory(Asema, Radio, form=RadioLomake, extra=1, can_delete=True)
AntenniRivit = inlineformset_factory(Asema, Antenni, form=AntenniLomake, extra=1, can_delete=True)
SyottoRivit = inlineformset_factory(Asema, Syotto, exclude=["asema"], extra=1, can_delete=True)
AkkuRivit = inlineformset_factory(Asema, Akku, exclude=["asema"], extra=1, can_delete=True)


class Monta(forms.ClearableFileInput):
    allow_multiple_selected = True


class MontaKuvaa(forms.ImageField):
    def __init__(self, *args, **kwargs):
        kwargs.setdefault("widget", Monta(attrs={"accept": "image/*", "multiple": True}))
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        yksi = super().clean
        if isinstance(data, (list, tuple)):
            return [yksi(d, initial) for d in data]
        return [yksi(data, initial)]


class KuvaLomake(forms.Form):
    kuvat = MontaKuvaa(label="Kuvat", help_text="Voit valita useita kuvia kerralla. Puhelimella voit ottaa kuvan suoraan.")
    kuvaus = forms.CharField(label="Mitä kuvassa", max_length=255, required=False)
    suunta = forms.CharField(label="Suunta / kuvauspaikka", max_length=100, required=False)

    def clean_kuvat(self):
        kuvat = self.cleaned_data["kuvat"]
        for k in kuvat:
            if k.size > 25 * 1024 * 1024:
                raise forms.ValidationError(f"{k.name} on liian suuri (enintään 25 Mt).")
        return kuvat


class KuvanTiedot(forms.ModelForm):
    class Meta:
        model = Kuva
        fields = ["kuvaus", "suunta"]


class ViestiperusteLomake(forms.Form):
    tiedosto = forms.FileField(label="Excel-tiedosto (.xlsx)")
    muutokset = forms.CharField(label="Muutokset edelliseen versioon", required=False, widget=PIENI)

    def clean_tiedosto(self):
        t = self.cleaned_data["tiedosto"]
        if not t.name.lower().endswith((".xlsx", ".xlsm")):
            raise forms.ValidationError("Tuettu muoto on .xlsx. Tallenna vanha .xls-tiedosto Excelissä .xlsx-muotoon.")
        if t.size > 20 * 1024 * 1024:
            raise forms.ValidationError("Tiedosto on liian suuri.")
        return t


# --- Päivystysvuorot ------------------------------------------------------------------

from django.contrib.auth import get_user_model as _gum  # noqa: E402

from .models import Tarkistuskohta, Vuoro  # noqa: E402


class VuoroLomake(forms.ModelForm):
    class Meta:
        model = Vuoro
        fields = ["paivystaja", "paivystaja_nimi", "alku", "loppu", "huomiot"]
        widgets = {"alku": DT, "loppu": DT, "huomiot": PIENI}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["paivystaja"].queryset = _gum().objects.filter(is_active=True).order_by("username")

    def clean(self):
        d = super().clean()
        if not d.get("paivystaja") and not d.get("paivystaja_nimi"):
            raise forms.ValidationError("Valitse päivystäjä tai kirjoita nimi.")
        if d.get("alku") and d.get("loppu") and d["loppu"] < d["alku"]:
            self.add_error("loppu", "Loppu on ennen alkua.")
        return d


class VuoronvaihtoLomake(forms.Form):
    aika = forms.DateTimeField(label="Vaihdon aika (UTC)", widget=DT)
    paivystaja = forms.ModelChoiceField(queryset=None, required=False, label="Uusi päivystäjä")
    paivystaja_nimi = forms.CharField(max_length=100, required=False, label="tai nimi/kutsu", help_text="Jos päivystäjällä ei ole tunnusta.")
    siirtyvat_tiedot = forms.CharField(
        label="Siirtyvät tiedot", required=False, widget=forms.Textarea(attrs={"rows": 3}),
        help_text="Mitä seuraavan päivystäjän pitää tietää: avoimet asiat, sovitut yhteydet, viat.",
    )

    def __init__(self, *args, kohdat=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["paivystaja"].queryset = _gum().objects.filter(is_active=True).order_by("username")
        self.kohdat = list(kohdat)
        for k in self.kohdat:
            self.fields[f"kohta_{k.pk}"] = forms.BooleanField(required=False, label=k.teksti)
            self.fields[f"huom_{k.pk}"] = forms.CharField(required=False, max_length=255, label="huomio")

    def clean(self):
        d = super().clean()
        if not d.get("paivystaja") and not d.get("paivystaja_nimi"):
            raise forms.ValidationError("Valitse uusi päivystäjä tai kirjoita nimi.")
        return d

    def kohtarivit(self):
        return [(k, self[f"kohta_{k.pk}"], self[f"huom_{k.pk}"]) for k in self.kohdat]


TarkistuslistaRivit = inlineformset_factory(
    Harjoitus, Tarkistuskohta, fields=["teksti", "jarjestys", "aktiivinen"], extra=2, can_delete=True
)
