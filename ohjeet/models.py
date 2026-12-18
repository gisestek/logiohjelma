from django.conf import settings
from django.db import models
from django.urls import reverse


class Ohjesivu(models.Model):
    """Käyttöohjeen sivu. Ylläpitäjät voivat muokata tekstiä palvelussa."""

    tunnus = models.SlugField(unique=True)
    otsikko = models.CharField(max_length=200)
    sisalto = models.TextField(
        help_text="Muotoilu: # Otsikko, ## Alaotsikko, - luettelo, 1. numeroitu, **lihavointi**, [linkki](/osoite/). "
        "Otsikkoon saa ankkurin: ## Otsikko {#ankkuri}"
    )
    jarjestys = models.PositiveIntegerField(default=0)
    muokattu = models.DateTimeField(auto_now=True)
    muokkaaja = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)

    class Meta:
        verbose_name = "ohjesivu"
        verbose_name_plural = "ohjesivut"
        ordering = ["jarjestys", "otsikko"]

    def __str__(self):
        return self.otsikko

    def get_absolute_url(self):
        return reverse("ohjeet:sivu", args=[self.tunnus])
