from django import forms

from harjoitukset.models import Asema

from .models import Viestiikkuna, Viestisuunnitelma

DT = forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M")


class SuunnitelmaLomake(forms.ModelForm):
    class Meta:
        model = Viestisuunnitelma
        fields = ["nimi", "alku", "loppu", "kausi", "sfi", "etaisyydet", "fof2_lahde", "huom"]
        widgets = {"alku": DT, "loppu": DT, "huom": forms.Textarea(attrs={"rows": 2})}
        labels = {"nimi": "Nimi"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        arvot = self.instance.fof2 if self.instance.pk and len(self.instance.fof2) == 24 else [None] * 24
        for t in range(24):
            self.fields[f"fof2_{t}"] = forms.DecimalField(
                label=f"{t:02d}", min_value=0.5, max_value=20, decimal_places=1, required=False, initial=arvot[t],
                widget=forms.NumberInput(attrs={"step": "0.1", "inputmode": "decimal"}),
            )

    def fof2_kentat(self):
        return [self[f"fof2_{t}"] for t in range(24)]

    def clean(self):
        data = super().clean()
        if data.get("alku") and data.get("loppu"):
            if data["loppu"] <= data["alku"]:
                self.add_error("loppu", "Loppu on ennen alkua.")
            elif (data["loppu"] - data["alku"]).days > 14:
                self.add_error("loppu", "Suunnitelma voi kattaa enintään 14 vuorokautta.")
        return data

    def save(self, commit=True):
        s = super().save(commit=False)
        arvot = [self.cleaned_data.get(f"fof2_{t}") for t in range(24)]
        if all(a is not None for a in arvot):
            s.fof2 = [float(a) for a in arvot]
        if commit:
            s.save()
        return s


class IkkunaLomake(forms.ModelForm):
    class Meta:
        model = Viestiikkuna
        fields = ["alku", "loppu", "taajuus_mhz", "kanava", "lahetelaji", "alilaji", "kaytto", "johtoasema", "asemat",
                  "etaisyys_km", "huom"]

    def __init__(self, *args, suunnitelma, **kwargs):
        super().__init__(*args, **kwargs)
        self.suunnitelma = suunnitelma
        asemat = Asema.objects.filter(harjoitus=suunnitelma.harjoitus)
        self.fields["johtoasema"].queryset = asemat
        self.fields["asemat"].queryset = asemat
        self.fields["asemat"].required = False

    def clean(self):
        data = super().clean()
        alku, loppu = data.get("alku"), data.get("loppu")
        if alku and loppu and loppu <= alku:
            self.add_error("loppu", "Loppu on ennen alkua.")
        f = data.get("taajuus_mhz")
        if f is not None and not (0.1 <= f <= 3000):
            self.add_error("taajuus_mhz", "Taajuus 0,1–3000 MHz.")
        return data

    def save(self, commit=True):
        ikkuna = super().save(commit=False)
        ikkuna.suunnitelma = self.suunnitelma
        if commit:
            ikkuna.save()
            self.save_m2m()
        return ikkuna
