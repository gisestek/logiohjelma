"""Harjoitukset ja viestiasemat.

Kenttien nimet vastaavat dokumenttipohjien avaimia (docs/pohjat), esim.
`asema.tunnus` -> Asema.tunnus ja `sijainti.mgrs` -> Sijainti.mgrs.
Asemakortin muut osat (radio, antenni, syotto, sahko, akku, kuva, suunnitelma,
havainto) lisätään vaiheessa 2 omiksi tauluikseen, jotka viittaavat Asemaan.
"""
from django.conf import settings
from django.db import models
from django.urls import reverse

from . import koordinaatit


class Harjoitus(models.Model):
    nimi = models.CharField(max_length=200)
    tunnus = models.SlugField(max_length=50, unique=True, help_text="Lyhyt tunniste, esim. viesti-2027-1")
    alku = models.DateTimeField("alkaa (UTC)", null=True, blank=True)
    loppu = models.DateTimeField("päättyy (UTC)", null=True, blank=True)
    kuvaus = models.TextField(blank=True)
    tavoitteet = models.TextField(blank=True)
    edellinen = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.SET_NULL, related_name="seuraavat",
        help_text="Edellinen harjoitus, jonka jatkotoimet tarkistetaan tässä harjoituksessa.",
    )
    johto = models.ManyToManyField(
        settings.AUTH_USER_MODEL, blank=True, related_name="johdettavat_harjoitukset",
        help_text="Käyttäjät, jotka saavat muokata kaikkia harjoituksen tietoja.",
    )
    lukittu = models.BooleanField(default=False, help_text="Lukittuun harjoitukseen ei voi enää kirjata.")
    lisatiedot = models.JSONField(default=dict, blank=True)
    luotu = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "harjoitus"
        verbose_name_plural = "harjoitukset"
        ordering = ["-alku", "-luotu"]

    def __str__(self):
        return self.nimi

    def get_absolute_url(self):
        return reverse("harjoitukset:harjoitus", args=[self.tunnus])

    def voi_muokata(self, kayttaja):
        if kayttaja.is_superuser or kayttaja.is_staff:
            return True
        return self.johto.filter(pk=kayttaja.pk).exists()


class Asema(models.Model):
    class Tyyppi(models.TextChoices):
        KIINTEA = "kiintea", "kiinteä"
        SIIRRETTAVA = "siirrettava", "siirrettävä"
        AJONEUVO = "ajoneuvo", "ajoneuvo"
        REPPU = "reppu", "reppu"

    harjoitus = models.ForeignKey(Harjoitus, on_delete=models.CASCADE, related_name="asemat")
    tunnus = models.CharField("aseman tunnus / nimi", max_length=50)
    kutsut = models.CharField(
        max_length=200, blank=True,
        help_text="Aseman kutsut pilkuilla eroteltuna. Ensimmäinen on pääkutsu. Lokikirjaukset yhdistetään asemaan näiden avulla.",
    )
    tyyppi = models.CharField(max_length=20, choices=Tyyppi.choices, blank=True)
    vastaava = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="vastuuasemat"
    )
    operaattorit = models.ManyToManyField(settings.AUTH_USER_MODEL, blank=True, related_name="asemat")
    alku = models.DateTimeField("toiminnassa alkaen (UTC)", null=True, blank=True)
    loppu = models.DateTimeField("toiminnassa asti (UTC)", null=True, blank=True)
    kortin_taytto = models.CharField("kortin täyttäjä ja pvm", max_length=200, blank=True)
    lisatiedot = models.JSONField(default=dict, blank=True)

    class Meta:
        verbose_name = "asema"
        verbose_name_plural = "asemat"
        ordering = ["tunnus"]
        constraints = [models.UniqueConstraint(fields=["harjoitus", "tunnus"], name="asema_uniikki_tunnus")]

    def __str__(self):
        return self.tunnus

    def get_absolute_url(self):
        return reverse("harjoitukset:asema", args=[self.harjoitus.tunnus, self.pk])

    @property
    def kutsulista(self):
        return [k.strip().upper() for k in self.kutsut.replace(";", ",").split(",") if k.strip()]

    @property
    def paakutsu(self):
        lista = self.kutsulista
        return lista[0] if lista else self.tunnus.upper()

    @property
    def piste(self):
        sijainti = getattr(self, "sijainti", None)
        return sijainti.piste if sijainti else None

    def voi_kirjata(self, kayttaja):
        if self.harjoitus.voi_muokata(kayttaja):
            return True
        if self.vastaava_id == kayttaja.pk:
            return True
        return self.operaattorit.filter(pk=kayttaja.pk).exists()


class Sijainti(models.Model):
    """Aseman sijainti. Tallennetaan WGS84:nä, muut muodot lasketaan."""

    asema = models.OneToOneField(Asema, on_delete=models.CASCADE, related_name="sijainti")
    lat = models.FloatField("leveysaste (WGS84)")
    lon = models.FloatField("pituusaste (WGS84)")
    syotetty = models.CharField("syötetty koordinaatti", max_length=100, blank=True)
    korkeus_m = models.FloatField("korkeus merenpinnasta (m)", null=True, blank=True)
    kuvaus = models.TextField("paikan kuvaus / osoite / ajo-ohje", blank=True)
    maasto = models.TextField("maasto ja esteet", blank=True)
    kulku = models.TextField("kulkuyhteys ja pysäköinti", blank=True)
    lupa = models.TextField("lupa / maanomistajan yhteystieto", blank=True)
    lahde = models.CharField("paikannuksen lähde", max_length=100, blank=True)

    class Meta:
        verbose_name = "sijainti"
        verbose_name_plural = "sijainnit"

    def __str__(self):
        return f"{self.asema}: {self.mgrs}"

    @property
    def piste(self):
        return koordinaatit.Piste(self.lat, self.lon)

    @property
    def mgrs(self):
        return self.piste.mgrs

    @property
    def wgs84(self):
        return self.piste.wgs84

    @property
    def tm35fin(self):
        return self.piste.tm35fin

    @property
    def lokaattori(self):
        return self.piste.lokaattori
