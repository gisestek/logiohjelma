from django.db import models


class Kirjautumisyritys(models.Model):
    """Kirjautumisyritykset, joiden perusteella tunnus tai osoite lukitaan hetkeksi."""

    tunnus = models.CharField(max_length=150, db_index=True)
    ip = models.GenericIPAddressField(null=True, blank=True, db_index=True)
    aika = models.DateTimeField(auto_now_add=True, db_index=True)
    onnistui = models.BooleanField(default=False)

    class Meta:
        verbose_name = "kirjautumisyritys"
        verbose_name_plural = "kirjautumisyritykset"
        ordering = ["-aika"]

    def __str__(self):
        tila = "ok" if self.onnistui else "virhe"
        return f"{self.aika:%Y-%m-%d %H:%MZ} {self.tunnus} {self.ip} {tila}"
