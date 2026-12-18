from django import forms
from django.contrib.auth import get_user_model
from django.db import models
from django.utils import timezone

from harjoitukset import koordinaatit
from harjoitukset.models import Asema

from .models import Energiakirjaus

DT = forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M")


def lomakeluokka(laji):
    """Rakentaa ModelFormin lomakelajin kentistä."""

    def kentta(f, **kwargs):
        if isinstance(f, models.DateTimeField):
            return forms.DateTimeField(widget=DT, required=not f.blank, label=f.verbose_name[:1].upper() + f.verbose_name[1:],
                                       help_text=f.help_text)
        if isinstance(f, models.TextField):
            kwargs["widget"] = forms.Textarea(attrs={"rows": 2})
        lomakekentta = f.formfield(**kwargs)
        if lomakekentta is not None and lomakekentta.label:
            lomakekentta.label = lomakekentta.label[:1].upper() + lomakekentta.label[1:]
        return lomakekentta

    meta = type("Meta", (), {"model": laji.malli, "fields": laji.kentat, "formfield_callback": staticmethod(kentta)})
    return type(f"{laji.malli.__name__}Lomake", (Pohja,), {"Meta": meta, "formfield_callback": kentta, "laji": laji})


class Pohja(forms.ModelForm):
    laji = None

    def __init__(self, *args, kayttaja, harjoitus, lukittu_asema=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.harjoitus = harjoitus
        self.kayttaja = kayttaja
        if "asema" in self.fields:
            asemat = Asema.objects.filter(harjoitus=harjoitus)
            if self.laji.asema_pakollinen:
                sallitut = [a.pk for a in asemat if a.voi_kirjata(kayttaja)]
                asemat = asemat.filter(pk__in=sallitut)
            self.fields["asema"].queryset = asemat
            self.fields["asema"].required = self.laji.asema_pakollinen
            if lukittu_asema is not None and asemat.filter(pk=lukittu_asema.pk).exists():
                if not self.instance.pk:
                    self.initial["asema"] = lukittu_asema.pk
                if self.laji.asema_pakollinen:
                    self.fields["asema"].widget = forms.HiddenInput()
            elif asemat.count() == 1 and not self.instance.pk:
                self.initial["asema"] = asemat.first().pk
        if "kayttaja" in self.fields:
            self.fields["kayttaja"].queryset = get_user_model().objects.filter(is_active=True).order_by("username")
            self.fields["kayttaja"].required = False
            if not self.instance.pk:
                self.initial["kayttaja"] = kayttaja.pk
            if not harjoitus.voi_muokata(kayttaja):
                # Tavallinen käyttäjä kirjaa vain omia merkintöjään tai nimellä tunnuksettomalle
                self.fields["kayttaja"].queryset = self.fields["kayttaja"].queryset.filter(pk=kayttaja.pk)
        if not self.instance.pk and not self.is_bound:
            nyt = timezone.now().replace(second=0, microsecond=0)
            self.initial.setdefault(self.laji.aikakentta, nyt)
            if self.laji.tunnus == "energia" and self.initial.get("asema"):
                edellinen = Energiakirjaus.objects.filter(asema_id=self.initial["asema"]).order_by("-aika").first()
                if edellinen:
                    self.initial.update({"lahde": edellinen.lahde, "laite": edellinen.laite, "latauslahde": edellinen.latauslahde})
        if "numero" in self.fields:
            self.fields["numero"].help_text = "Jätä tyhjäksi, niin numero (H1, H2…) annetaan automaattisesti."

    def riippuvuudet(self):
        """Energialomakkeella kentät näytetään lähteen mukaan: {kenttä: [lähteet]}."""
        if self.laji.tunnus != "energia":
            return {}
        tulos = {}
        for lahde, kentat in Energiakirjaus.KENTAT_LAHTEITTAIN.items():
            for k in kentat:
                tulos.setdefault(k, []).append(lahde)
        return tulos

    def clean_koordinaatti(self):
        teksti = (self.cleaned_data.get("koordinaatti") or "").strip()
        if teksti:
            try:
                koordinaatit.jasenna(teksti)
            except koordinaatit.KoordinaattiVirhe as e:
                raise forms.ValidationError(str(e)) from e
        return teksti

    def clean(self):
        data = super().clean()
        if "kayttaja" in self.fields and not data.get("kayttaja") and not data.get("nimi"):
            self.add_error("nimi", "Valitse henkilö tai kirjoita nimi.")
        alku, loppu = data.get("alku"), data.get("loppu")
        if alku and loppu and loppu < alku:
            self.add_error("loppu", "Loppu on ennen alkua.")
        if self.laji.tunnus == "hata":
            if data.get("valitetty") and data.get("vastaanotettu") and data["valitetty"] < data["vastaanotettu"]:
                self.add_error("valitetty", "Välitysaika on ennen vastaanottoa.")
            if data.get("valitetty") and not data.get("valitetty_kenelle"):
                self.add_error("valitetty_kenelle", "Kirjaa, kenelle ilmoitus välitettiin.")
        if self.harjoitus.lukittu and not self.kayttaja.is_staff:
            raise forms.ValidationError("Harjoitus on lukittu.")
        return data

    def save(self, commit=True):
        obj = super().save(commit=False)
        obj.harjoitus = self.harjoitus
        if not obj.kirjaaja_id:
            obj.kirjaaja = self.kayttaja
        if commit:
            obj.save()
        return obj
