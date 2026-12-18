from django import forms
from django.utils import timezone

from harjoitukset.models import Asema

from . import kaistat
from .models import Yhteys

DT = forms.DateTimeInput(attrs={"type": "datetime-local", "step": "1"}, format="%Y-%m-%dT%H:%M:%S")


ETENEMINEN = [
    ("", "– ei tiedossa –"),
    ("GWAVE", "Maa-aalto (lyhyet matkat)"),
    ("F2", "Ionosfääri (F2), myös NVIS"),
    ("ES", "Satunnainen E-kerros"),
    ("LOS", "Näköyhteys"),
    ("TR", "Troposfääri"),
    ("RPT", "Toistimen kautta"),
]


class YhteysLomake(forms.ModelForm):
    """Lokikirjaus. Perustiedot ensin, harvemmin tarvittavat lisätiedot erikseen."""

    PERUS = ["aika_alku", "vasta_kutsu", "taajuus_mhz", "lahetelaji", "tulos", "rst_lahetetty", "rst_vastaanotettu", "teho_w",
             "kaytetty_radio", "kaytetty_antenni", "kommentti"]
    LISA = ["aika_loppu", "alilaji", "eteneminen", "operaattori", "vasta_lokaattori", "viesti_tunniste", "viesti_pituus",
            "kuitattu", "huomiot"]

    class Meta:
        model = Yhteys
        fields = [
            "asema", "aika_alku", "aika_loppu", "vasta_kutsu", "taajuus_mhz", "lahetelaji", "alilaji",
            "rst_lahetetty", "rst_vastaanotettu", "teho_w", "tulos", "eteneminen", "operaattori",
            "kaytetty_radio", "kaytetty_antenni", "vasta_lokaattori", "viesti_tunniste", "viesti_pituus", "kuitattu",
            "kommentti", "huomiot",
        ]
        labels = {
            "aika_alku": "Aika (UTC)",
            "aika_loppu": "Päättyi (UTC)",
            "vasta_kutsu": "Vasta-asema (kutsu)",
            "taajuus_mhz": "Taajuus (MHz)",
            "lahetelaji": "Lähetelaji",
            "alilaji": "Alilaji",
            "rst_lahetetty": "Raportti annettu",
            "rst_vastaanotettu": "Raportti saatu",
            "teho_w": "Teho (W)",
            "tulos": "Tulos",
            "eteneminen": "Eteneminen",
            "operaattori": "Operaattori",
            "kaytetty_radio": "Radio",
            "kaytetty_antenni": "Antenni",
            "vasta_lokaattori": "Vasta-aseman lokaattori",
            "viesti_tunniste": "Viestin tunniste",
            "viesti_pituus": "Viestin pituus",
            "kuitattu": "Viesti kuitattu",
            "kommentti": "Kommentti",
            "huomiot": "Huomiot",
        }
        widgets = {
            "aika_alku": DT,
            "aika_loppu": DT,
            "tulos": forms.RadioSelect(attrs={"class": "tulosvalinta"}),
            "huomiot": forms.Textarea(attrs={"rows": 2}),
            "vasta_kutsu": forms.TextInput(attrs={"autofocus": True, "autocomplete": "off", "list": "kutsut",
                                                  "autocapitalize": "characters", "spellcheck": "false"}),
            "lahetelaji": forms.TextInput(attrs={"list": "lahetelajit", "autocapitalize": "characters"}),
            "taajuus_mhz": forms.NumberInput(attrs={"step": "0.000001", "inputmode": "decimal", "placeholder": "esim. 3.643"}),
            "rst_lahetetty": forms.TextInput(attrs={"inputmode": "numeric", "placeholder": "59", "size": 4}),
            "rst_vastaanotettu": forms.TextInput(attrs={"inputmode": "numeric", "placeholder": "59", "size": 4}),
            "teho_w": forms.NumberInput(attrs={"inputmode": "decimal"}),
            "eteneminen": forms.Select(choices=ETENEMINEN),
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
        # Radiot ja antennit asemakorteilta
        from harjoitukset.models import Antenni, Radio

        yksi = len(sallitut) == 1
        radiot = Radio.objects.filter(asema_id__in=sallitut).select_related("asema")
        antennit = Antenni.objects.filter(asema_id__in=sallitut).select_related("asema")
        self.fields["kaytetty_radio"].queryset = radiot
        self.fields["kaytetty_antenni"].queryset = antennit
        self.fields["kaytetty_radio"].label_from_instance = lambda r: str(r) if yksi else f"{r.asema.tunnus}: {r}"
        self.fields["kaytetty_antenni"].label_from_instance = lambda a: str(a) if yksi else f"{a.asema.tunnus}: {a}"
        self.fields["kaytetty_radio"].empty_label = "– ei valittu –"
        self.fields["kaytetty_antenni"].empty_label = "– ei valittu –"
        # Vanhat vapaatekstiarvot säilyvät pudotusvalikossa
        nykyinen = (self.instance.eteneminen or "") if self.instance.pk else ""
        if nykyinen and nykyinen not in dict(ETENEMINEN):
            self.fields["eteneminen"].widget.choices = ETENEMINEN + [(nykyinen, nykyinen)]
        if not self.instance.pk and not self.is_bound:
            self.initial.setdefault("aika_alku", timezone.now().replace(microsecond=0))
            if yksi:
                self.initial.setdefault("asema", sallitut[0])
                self.initial.update({k: v for k, v in viimeksi_kaytetyt(sallitut[0]).items() if k not in self.initial})

    def perus_kentat(self):
        return [self[k] for k in self.PERUS]

    def lisa_kentat(self):
        return [self[k] for k in self.LISA]

    def clean_vasta_kutsu(self):
        return self.cleaned_data["vasta_kutsu"].strip().upper()

    def clean(self):
        data = super().clean()
        alku, loppu = data.get("aika_alku"), data.get("aika_loppu")
        if alku and loppu and loppu < alku:
            self.add_error("aika_loppu", "Loppuaika on ennen alkuaikaa.")
        asema = data.get("asema")
        for kentta in ("kaytetty_radio", "kaytetty_antenni"):
            laite = data.get(kentta)
            if laite and asema and laite.asema_id != asema.pk:
                self.add_error(kentta, "Laite ei kuulu valitulle asemalle.")
        if self.harjoitus.lukittu:
            raise forms.ValidationError("Harjoitus on lukittu, kirjauksia ei voi enää muuttaa.")
        return data


def viimeksi_kaytetyt(asema_id):
    """Oletusarvot aseman edellisestä kirjauksesta: taajuus, lähetelaji, teho, radio ja antenni."""
    edellinen = Yhteys.objects.filter(asema_id=asema_id).order_by("-luotu").first()
    if not edellinen:
        return {}
    return {
        "taajuus_mhz": edellinen.taajuus_mhz,
        "lahetelaji": edellinen.lahetelaji,
        "teho_w": edellinen.teho_w,
        "kaytetty_radio": edellinen.kaytetty_radio_id,
        "kaytetty_antenni": edellinen.kaytetty_antenni_id,
        "operaattori": edellinen.operaattori,
    }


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
