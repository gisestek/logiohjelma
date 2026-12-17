from django.conf import settings
from django.db import models
from django.db.models import Q

from harjoitukset.models import Asema, Harjoitus


class Tiedote(models.Model):
    """Johdon viesti kaikille harjoituksen osallistujille tai valituille asemille."""

    harjoitus = models.ForeignKey(Harjoitus, on_delete=models.CASCADE, related_name="tiedotteet")
    lahettaja = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    otsikko = models.CharField(max_length=200)
    teksti = models.TextField(blank=True)
    kiireellinen = models.BooleanField(default=False, help_text="Näytetään punaisena ilmoituksena kaikilla sivuilla, kunnes kuitataan.")
    asemat = models.ManyToManyField(
        Asema, blank=True, related_name="tiedotteet", help_text="Jätä tyhjäksi, jos tiedote menee kaikille osallistujille."
    )
    luotu = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "tiedote"
        verbose_name_plural = "tiedotteet"
        ordering = ["-luotu"]

    def __str__(self):
        return self.otsikko

    @property
    def vastaanottajat_teksti(self):
        asemat = list(self.asemat.all())
        return ", ".join(a.tunnus for a in asemat) if asemat else "kaikki"

    def vastaanottajat(self):
        """Käyttäjät, joille tiedote kuuluu (lukukuittausten seurantaan)."""
        from django.contrib.auth import get_user_model

        User = get_user_model()
        asemat = list(self.asemat.all()) or list(self.harjoitus.asemat.all())
        ehto = Q(asemat__in=asemat) | Q(vastuuasemat__in=asemat)
        if not self.asemat.exists():
            ehto |= Q(johdettavat_harjoitukset=self.harjoitus)
        return User.objects.filter(ehto, is_active=True).distinct()

    @classmethod
    def kayttajalle(cls, kayttaja, harjoitus):
        qs = cls.objects.filter(harjoitus=harjoitus)
        if kayttaja.is_staff or harjoitus.voi_muokata(kayttaja):
            return qs
        return qs.filter(
            Q(asemat__isnull=True) | Q(asemat__operaattorit=kayttaja) | Q(asemat__vastaava=kayttaja)
        ).distinct()

    @classmethod
    def lukemattomat(cls, kayttaja, harjoitus):
        return cls.kayttajalle(kayttaja, harjoitus).exclude(kuittaukset__kayttaja=kayttaja)


class Kuittaus(models.Model):
    tiedote = models.ForeignKey(Tiedote, on_delete=models.CASCADE, related_name="kuittaukset")
    kayttaja = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    aika = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "lukukuittaus"
        verbose_name_plural = "lukukuittaukset"
        constraints = [models.UniqueConstraint(fields=["tiedote", "kayttaja"], name="kuittaus_kerran")]
