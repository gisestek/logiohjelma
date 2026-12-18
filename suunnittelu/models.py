from datetime import timedelta

from django.conf import settings
from django.db import models
from django.urls import reverse

from harjoitukset import koordinaatit
from harjoitukset.models import Asema, Harjoitus

from . import eteneminen


class Viestisuunnitelma(models.Model):
    """Viestiperusteiden luonnos: aika–taajuus-ikkunat ja etenemisarvio. Julkaistaan viestiperusteiksi."""

    harjoitus = models.ForeignKey(Harjoitus, on_delete=models.CASCADE, related_name="viestisuunnitelmat")
    nimi = models.CharField(max_length=100, default="Viestiperusteet")
    alku = models.DateTimeField("alku (UTC)")
    loppu = models.DateTimeField("loppu (UTC)")
    kausi = models.CharField("vuodenaika", max_length=10, choices=eteneminen.KAUSI_VALINNAT, default="talvi")
    sfi = models.PositiveSmallIntegerField("auringon aktiivisuus (SFI)", default=120,
                                           help_text="Solar Flux Index, tyypillisesti 70–250")
    etaisyydet = models.CharField("tarkasteltavat välit km", max_length=100, default="100, 300, 500",
                                  help_text="Pilkuilla eroteltuna. Näistä piirretään MUF-käyrät.")
    fof2 = models.JSONField("foF2 tunneittain (UTC 0–23)", default=list)
    fof2_lahde = models.CharField("foF2-arvojen lähde", max_length=100, default="karkea malli")
    huom = models.TextField("huomiot", blank=True)
    luotu = models.DateTimeField(auto_now_add=True)
    muokattu = models.DateTimeField(auto_now=True)
    muokkaaja = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        verbose_name = "viestisuunnitelma"
        verbose_name_plural = "viestisuunnitelmat"
        ordering = ["-muokattu"]

    def __str__(self):
        return f"{self.harjoitus}: {self.nimi}"

    def get_absolute_url(self):
        return reverse("suunnittelu:editori", args=[self.harjoitus.tunnus, self.pk])

    def save(self, *args, **kwargs):
        if len(self.fof2 or []) != 24:
            self.fof2 = eteneminen.fof2_arvio(self.kausi, self.sfi)
        super().save(*args, **kwargs)

    @property
    def etaisyyslista(self):
        tulos = []
        for osa in self.etaisyydet.replace(";", ",").split(","):
            try:
                tulos.append(max(0, int(float(osa.strip()))))
            except ValueError:
                pass
        return sorted(set(tulos))[:5] or [100, 300]

    def fof2_hetkella(self, hetki):
        return float(self.fof2[hetki.hour])

    def tarkista(self, ikkuna):
        """Varoitukset yhdelle ikkunalle: taajuus yli FOT:n jollain tunnilla ikkunan aikana."""
        if ikkuna.taajuus_mhz is None or ikkuna.taajuus_mhz > 30:
            return []
        d = ikkuna.tarkasteluvali()
        if d is None:
            d = self.etaisyyslista[0]
        f = float(ikkuna.taajuus_mhz)
        ylitykset, hetki = [], ikkuna.alku.replace(minute=0, second=0, microsecond=0)
        while hetki < ikkuna.loppu:
            raja = eteneminen.fot(self.fof2_hetkella(hetki), d)
            if f > raja:
                ylitykset.append((hetki, raja))
            hetki += timedelta(hours=1)
        if not ylitykset:
            return []
        alin = min(r for _, r in ylitykset)
        return [f"{f:g} MHz on yli arvioidun käyttötaajuuden (FOT {alin:.1f} MHz, {d} km) "
                f"{len(ylitykset)} tunnin ajan, alkaen {ylitykset[0][0]:%d.%m. %H}Z"]


class Viestiikkuna(models.Model):
    suunnitelma = models.ForeignKey(Viestisuunnitelma, on_delete=models.CASCADE, related_name="ikkunat")
    alku = models.DateTimeField("alku (UTC)")
    loppu = models.DateTimeField("loppu (UTC)")
    taajuus_mhz = models.DecimalField("taajuus MHz", max_digits=10, decimal_places=4)
    kanava = models.CharField("kanava", max_length=20, blank=True, help_text="Esim. K1. Tyhjä = numeroidaan viennissä.")
    lahetelaji = models.CharField("lähetelaji", max_length=30, default="SSB")
    alilaji = models.CharField("alilaji", max_length=20, blank=True, help_text="Esim. USB, LSB")
    kaytto = models.CharField("käyttö", max_length=200, blank=True, help_text="Esim. Pääpuheyhteys, verkko LAPPI")
    johtoasema = models.ForeignKey(Asema, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    asemat = models.ManyToManyField(Asema, blank=True, related_name="+", verbose_name="osallistujat",
                                    help_text="Tyhjä = kaikki asemat")
    etaisyys_km = models.PositiveIntegerField("tarkasteltava väli km", null=True, blank=True,
                                              help_text="Tyhjä = lasketaan johtoaseman ja osallistujien sijainneista")
    huom = models.CharField("huomiot", max_length=255, blank=True)

    class Meta:
        verbose_name = "viestintäikkuna"
        verbose_name_plural = "viestintäikkunat"
        ordering = ["alku", "taajuus_mhz"]

    def __str__(self):
        return f"{self.alku:%d.%m. %H:%M}–{self.loppu:%H:%M}Z {self.taajuus_mhz} {self.lahetelaji}"

    def json(self):
        return {
            "id": self.pk, "alku": self.alku.strftime("%Y-%m-%dT%H:%M:%SZ"), "loppu": self.loppu.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "taajuus": float(self.taajuus_mhz), "kanava": self.kanava, "laji": self.lahetelaji, "alilaji": self.alilaji,
            "kaytto": self.kaytto, "johtoasema": self.johtoasema_id, "asemat": [a.pk for a in self.asemat.all()],
            "etaisyys": self.etaisyys_km, "vali": self.valit(), "huom": self.huom,
        }

    def osallistujat(self):
        lista = list(self.asemat.all())
        return lista or list(self.suunnitelma.harjoitus.asemat.all())

    def osallistujat_teksti(self):
        lista = list(self.asemat.all())
        return ", ".join(a.tunnus for a in lista) if lista else "kaikki"

    def valit(self):
        """(lyhin, pisin) väli km johtoasemalta osallistujiin, tai None jos sijainnit puuttuvat."""
        if not self.johtoasema_id or not self.johtoasema.piste:
            return None
        matkat = [koordinaatit.etaisyys_km(self.johtoasema.piste, a.piste) for a in self.osallistujat()
                  if a.pk != self.johtoasema_id and a.piste]
        return [round(min(matkat)), round(max(matkat))] if matkat else None

    def tarkasteluvali(self):
        """Lyhin taivasaaltoväli määrää ylärajan: MUF kasvaa etäisyyden mukana, joten lyhin väli jää
        ensimmäisenä katvealueelle. Alle 40 km välit hoituvat yleensä maa-aallolla, joten niitä ei lasketa."""
        if self.etaisyys_km is not None:
            return self.etaisyys_km
        if not self.johtoasema_id or not self.johtoasema.piste:
            return None
        matkat = [koordinaatit.etaisyys_km(self.johtoasema.piste, a.piste) for a in self.osallistujat()
                  if a.pk != self.johtoasema_id and a.piste]
        matkat = [m for m in matkat if m >= 40]
        return round(min(matkat)) if matkat else None
