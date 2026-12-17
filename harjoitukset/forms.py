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
        fields = ["nimi", "tunnus", "alku", "loppu", "edellinen", "kuvaus", "tavoitteet", "johto", "lukittu"]
        widgets = {"alku": DT, "loppu": DT, "johto": forms.CheckboxSelectMultiple}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["johto"].queryset = _kayttajat()
        if self.instance.pk:
            self.fields["edellinen"].queryset = Harjoitus.objects.exclude(pk=self.instance.pk)


class AsemaLomake(forms.ModelForm):
    koordinaatti = forms.CharField(
        required=False, max_length=100,
        help_text="MGRS, WGS84, ETRS-TM35FIN tai Maidenhead. Esim. 35V LG 85700 72126 tai 60.17, 24.94",
    )
    korkeus_m = forms.FloatField(label="Korkeus merenpinnasta (m)", required=False)
    sijainti_kuvaus = forms.CharField(label="Paikan kuvaus / ajo-ohje", required=False, widget=forms.Textarea(attrs={"rows": 2}))
    maasto = forms.CharField(label="Maasto ja esteet", required=False, widget=forms.Textarea(attrs={"rows": 2}))
    lahde = forms.CharField(label="Paikannuksen lähde", required=False, max_length=100)

    class Meta:
        model = Asema
        fields = ["tunnus", "kutsut", "tyyppi", "vastaava", "operaattorit", "alku", "loppu"]
        widgets = {"alku": DT, "loppu": DT, "operaattorit": forms.CheckboxSelectMultiple}

    def __init__(self, *args, harjoitus=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.harjoitus = harjoitus or self.instance.harjoitus
        self.fields["vastaava"].queryset = _kayttajat()
        self.fields["operaattorit"].queryset = _kayttajat()
        sijainti = getattr(self.instance, "sijainti", None) if self.instance.pk else None
        if sijainti:
            self.initial.update(
                koordinaatti=sijainti.syotetty or sijainti.mgrs,
                korkeus_m=sijainti.korkeus_m,
                sijainti_kuvaus=sijainti.kuvaus,
                maasto=sijainti.maasto,
                lahde=sijainti.lahde,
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
                ),
            )
        elif not self.cleaned_data["koordinaatti"]:
            Sijainti.objects.filter(asema=asema).delete()
        return asema
