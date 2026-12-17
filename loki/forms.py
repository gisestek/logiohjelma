from django import forms
from django.utils import timezone

from harjoitukset.models import Asema

from . import kaistat
from .models import Yhteys

DT = forms.DateTimeInput(attrs={"type": "datetime-local", "step": "1"}, format="%Y-%m-%dT%H:%M:%S")


class YhteysLomake(forms.ModelForm):
    class Meta:
        model = Yhteys
        fields = [
            "asema", "aika_alku", "aika_loppu", "vasta_kutsu", "taajuus_mhz", "lahetelaji", "alilaji",
            "rst_lahetetty", "rst_vastaanotettu", "teho_w", "tulos", "eteneminen", "operaattori",
            "radio", "antenni", "vasta_lokaattori", "viesti_tunniste", "viesti_pituus", "kuitattu",
            "kommentti", "huomiot",
        ]
        widgets = {
            "aika_alku": DT,
            "aika_loppu": DT,
            "tulos": forms.RadioSelect,
            "huomiot": forms.Textarea(attrs={"rows": 2}),
            "vasta_kutsu": forms.TextInput(attrs={"autofocus": True, "autocomplete": "off", "list": "kutsut"}),
            "lahetelaji": forms.TextInput(attrs={"list": "lahetelajit"}),
            "taajuus_mhz": forms.NumberInput(attrs={"step": "0.000001", "inputmode": "decimal"}),
        }

    def __init__(self, *args, kayttaja, harjoitus, lukittu_asema=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.harjoitus = harjoitus
        asemat = Asema.objects.filter(harjoitus=harjoitus)
        sallitut = [a.pk for a in asemat if a.voi_kirjata(kayttaja)]
        if lukittu_asema is not None and lukittu_asema.pk in sallitut:
            # Operointitilassa kirjataan aina aktiiviselle asemalle
            sallitut = [lukittu_asema.pk]
            self.fields["asema"].widget = forms.HiddenInput()
            self.initial["asema"] = lukittu_asema.pk
        self.fields["asema"].queryset = asemat.filter(pk__in=sallitut)
        self.fields["asema"].label = "Oma asema"
        self.fields["taajuus_mhz"].required = True
        if not self.instance.pk and not self.is_bound:
            self.initial.setdefault("aika_alku", timezone.now().replace(microsecond=0))
            if len(sallitut) == 1:
                self.initial.setdefault("asema", sallitut[0])

    def clean_vasta_kutsu(self):
        return self.cleaned_data["vasta_kutsu"].strip().upper()

    def clean(self):
        data = super().clean()
        alku, loppu = data.get("aika_alku"), data.get("aika_loppu")
        if alku and loppu and loppu < alku:
            self.add_error("aika_loppu", "Loppuaika on ennen alkuaikaa.")
        if self.harjoitus.lukittu:
            raise forms.ValidationError("Harjoitus on lukittu, kirjauksia ei voi enää muuttaa.")
        return data


class SuodatusLomake(forms.Form):
    asema = forms.ModelChoiceField(queryset=Asema.objects.none(), required=False, empty_label="Kaikki asemat")
    kaista = forms.ChoiceField(required=False)
    lahetelaji = forms.ChoiceField(required=False, label="Lähetelaji")
    tila = forms.ChoiceField(
        required=False,
        choices=[
            ("", "Kaikki"),
            ("vahvistettu", "Vahvistettu"),
            ("yksipuolinen", "Yksipuolinen"),
            ("osittain", "Osittain"),
            ("epaonnistui", "Epäonnistunut"),
        ],
    )
    kutsu = forms.CharField(required=False)

    def __init__(self, *args, harjoitus, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["asema"].queryset = harjoitus.asemat.all()
        yhteydet = harjoitus.yhteydet.all()
        kaistalista = sorted(set(yhteydet.values_list("kaista", flat=True)) - {""}, key=_kaistajarjestys)
        self.fields["kaista"].choices = [("", "Kaikki")] + [(k, k) for k in kaistalista]
        lajit = sorted(set(yhteydet.values_list("lahetelaji", flat=True)) - {""})
        self.fields["lahetelaji"].choices = [("", "Kaikki")] + [(l, l) for l in lajit]


def _kaistajarjestys(nimi):
    f = kaistat.kaistan_keskitaajuus(nimi)
    return float(f) if f is not None else 1e9


class TuontiLomake(forms.Form):
    asema = forms.ModelChoiceField(queryset=Asema.objects.none(), label="Oma asema, jonka loki tuodaan")
    tiedosto = forms.FileField(help_text="ADIF (.adi) tai CSV (.csv). Enintään 20 Mt.")

    def __init__(self, *args, kayttaja, harjoitus, **kwargs):
        super().__init__(*args, **kwargs)
        asemat = harjoitus.asemat.all()
        self.fields["asema"].queryset = asemat.filter(pk__in=[a.pk for a in asemat if a.voi_kirjata(kayttaja)])

    def clean_tiedosto(self):
        t = self.cleaned_data["tiedosto"]
        if t.size > 20 * 1024 * 1024:
            raise forms.ValidationError("Tiedosto on liian suuri.")
        nimi = t.name.lower()
        if not nimi.endswith((".adi", ".adif", ".csv", ".txt")):
            raise forms.ValidationError("Tuetut muodot: .adi, .adif, .csv")
        return t
