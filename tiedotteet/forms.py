from django import forms

from .models import Tiedote


class TiedoteLomake(forms.ModelForm):
    class Meta:
        model = Tiedote
        fields = ["otsikko", "teksti", "kiireellinen", "asemat"]
        widgets = {"teksti": forms.Textarea(attrs={"rows": 4}), "asemat": forms.CheckboxSelectMultiple}
        labels = {"asemat": "Vastaanottajat (asemat)"}

    def __init__(self, *args, harjoitus, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["asemat"].queryset = harjoitus.asemat.all()
