from django.conf import settings
from django.db import models
from django.forms.models import model_to_dict
from django.urls import reverse

from harjoitukset import koordinaatit
from harjoitukset.models import Asema, Harjoitus

from . import kaistat


class Yhteys(models.Model):
    """Yksi lokikirjaus: onnistunut, osittain onnistunut tai epäonnistunut yhteysyritys.

    Kenttien nimet seuraavat ADIF 3.1 -kenttiä (suluissa), jotta tuonti ja vienti on suoraviivaista.
    """

    class Tulos(models.TextChoices):
        ONNISTUI = "onnistui", "onnistui"
        OSITTAIN = "osittain", "osittain"
        EI = "ei", "ei onnistunut"

    class Lahde(models.TextChoices):
        KASIN = "kasin", "käsin"
        ADIF = "adif", "ADIF-tuonti"
        CSV = "csv", "CSV-tuonti"

    harjoitus = models.ForeignKey(Harjoitus, on_delete=models.CASCADE, related_name="yhteydet")
    asema = models.ForeignKey(Asema, on_delete=models.CASCADE, related_name="yhteydet", help_text="Kirjaava (oma) asema")
    oma_kutsu = models.CharField("oma kutsu (STATION_CALLSIGN)", max_length=30, blank=True)
    operaattori = models.CharField("operaattori (OPERATOR)", max_length=30, blank=True)

    vasta_kutsu = models.CharField("vasta-aseman kutsu (CALL)", max_length=30)
    vasta_asema = models.ForeignKey(
        Asema, null=True, blank=True, on_delete=models.SET_NULL, related_name="vastayhteydet",
        help_text="Täyttyy automaattisesti, jos kutsu kuuluu harjoituksen asemalle.",
    )
    vasta_lokaattori = models.CharField("vasta-aseman lokaattori (GRIDSQUARE)", max_length=10, blank=True)

    aika_alku = models.DateTimeField("alku UTC (QSO_DATE, TIME_ON)", db_index=True)
    aika_loppu = models.DateTimeField("loppu UTC (TIME_OFF)", null=True, blank=True)

    taajuus_mhz = models.DecimalField("taajuus MHz (FREQ)", max_digits=12, decimal_places=6, null=True, blank=True)
    taajuus_rx_mhz = models.DecimalField("vastaanottotaajuus MHz (FREQ_RX)", max_digits=12, decimal_places=6, null=True, blank=True)
    kaista = models.CharField("kaista (BAND)", max_length=20, blank=True, db_index=True)
    lahetelaji = models.CharField("lähetelaji (MODE)", max_length=30)
    alilaji = models.CharField("alilaji (SUBMODE)", max_length=30, blank=True)

    rst_lahetetty = models.CharField("RST lähetetty (RST_SENT)", max_length=10, blank=True)
    rst_vastaanotettu = models.CharField("RST vastaanotettu (RST_RCVD)", max_length=10, blank=True)
    teho_w = models.DecimalField("teho W (TX_PWR)", max_digits=8, decimal_places=1, null=True, blank=True)
    eteneminen = models.CharField(
        "eteneminen (PROP_MODE)", max_length=20, blank=True,
        help_text="Esim. GWAVE (maa-aalto), NVIS, F2, ES, TR (troposfääri), LOS (näköyhteys)",
    )
    antenni = models.CharField("käytetty antenni (teksti, MY_ANTENNA)", max_length=100, blank=True)
    radio = models.CharField("käytetty radio (teksti, MY_RIG)", max_length=100, blank=True)
    kaytetty_radio = models.ForeignKey(
        "harjoitukset.Radio", null=True, blank=True, on_delete=models.SET_NULL, related_name="+", verbose_name="radio"
    )
    kaytetty_antenni = models.ForeignKey(
        "harjoitukset.Antenni", null=True, blank=True, on_delete=models.SET_NULL, related_name="+", verbose_name="antenni"
    )

    tulos = models.CharField(max_length=10, choices=Tulos.choices, default=Tulos.ONNISTUI, db_index=True)
    viesti_tunniste = models.CharField("viestin tunniste", max_length=50, blank=True)
    viesti_pituus = models.PositiveIntegerField("viestin pituus (ryhmää / merkkiä)", null=True, blank=True)
    kuitattu = models.BooleanField("viesti kuitattu", default=False)

    kommentti = models.CharField("kommentti (COMMENT)", max_length=255, blank=True)
    huomiot = models.TextField("huomiot (NOTES)", blank=True)

    pari = models.OneToOneField(
        "self", null=True, blank=True, on_delete=models.SET_NULL, related_name="+",
        help_text="Vasta-aseman kirjaus samasta yhteydestä (vahvistus).",
    )

    lahde = models.CharField(max_length=10, choices=Lahde.choices, default=Lahde.KASIN)
    tuonti = models.ForeignKey("Tuonti", null=True, blank=True, on_delete=models.SET_NULL, related_name="yhteydet")
    adif_lisakentat = models.JSONField(default=dict, blank=True)
    kirjaaja = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    luotu = models.DateTimeField(auto_now_add=True)
    muokattu = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "yhteys"
        verbose_name_plural = "yhteydet"
        ordering = ["-aika_alku"]
        indexes = [models.Index(fields=["harjoitus", "aika_alku"])]

    def __str__(self):
        return f"{self.aika_alku:%Y-%m-%d %H:%MZ} {self.asema} → {self.vasta_kutsu} {self.kaista} {self.lahetelaji}"

    def get_absolute_url(self):
        return reverse("loki:muokkaa", args=[self.pk])

    def save(self, *args, **kwargs):
        self.harjoitus_id = self.asema.harjoitus_id
        self.vasta_kutsu = self.vasta_kutsu.strip().upper()
        self.oma_kutsu = (self.oma_kutsu or self.asema.paakutsu).strip().upper()
        self.lahetelaji = self.lahetelaji.strip().upper()
        if self.taajuus_mhz is not None:
            self.kaista = kaistat.kaista(self.taajuus_mhz)
        if self.kaytetty_radio_id:
            self.radio = str(self.kaytetty_radio)[:100]
        if self.kaytetty_antenni_id:
            self.antenni = str(self.kaytetty_antenni)[:100]
        super().save(*args, **kwargs)

    # --- Johdetut tiedot -------------------------------------------------

    @property
    def tila(self):
        """Kartan ja taulukon tila: vahvistettu, yksipuolinen, osittain tai epaonnistui."""
        if self.tulos == self.Tulos.EI:
            return "epaonnistui"
        if self.tulos == self.Tulos.OSITTAIN:
            return "osittain"
        if self.pari_id:
            pari = self.pari
            return "vahvistettu" if pari and pari.tulos == self.Tulos.ONNISTUI else "osittain"
        return "yksipuolinen"

    def vasta_piste(self):
        if self.vasta_asema_id and self.vasta_asema.piste:
            return self.vasta_asema.piste
        if self.vasta_lokaattori and koordinaatit.onko_lokaattori(self.vasta_lokaattori):
            return koordinaatit.lokaattori_pisteeksi(self.vasta_lokaattori)
        return None

    @property
    def etaisyys_km(self):
        a, b = self.asema.piste, self.vasta_piste()
        return round(koordinaatit.etaisyys_km(a, b), 1) if a and b else None

    @property
    def suunta(self):
        a, b = self.asema.piste, self.vasta_piste()
        return round(koordinaatit.suunta_astetta(a, b)) if a and b else None

    def tilannevedos(self):
        tiedot = model_to_dict(self, exclude=["adif_lisakentat"])
        return {k: (str(v) if v is not None and not isinstance(v, (bool, int, str)) else v) for k, v in tiedot.items()}


class YhteysMuutos(models.Model):
    """Muutoshistoria: jokaisesta luonnista, muokkauksesta ja poistosta jää jälki."""

    yhteys = models.ForeignKey(Yhteys, null=True, on_delete=models.SET_NULL, related_name="muutokset")
    yhteys_nro = models.PositiveBigIntegerField()
    kayttaja = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    aika = models.DateTimeField(auto_now_add=True)
    toiminto = models.CharField(max_length=20)
    tiedot = models.JSONField(default=dict)

    class Meta:
        verbose_name = "yhteyden muutos"
        verbose_name_plural = "yhteyksien muutokset"
        ordering = ["-aika"]

    @classmethod
    def kirjaa(cls, yhteys, kayttaja, toiminto):
        return cls.objects.create(
            yhteys=yhteys if toiminto != "poisto" else None,
            yhteys_nro=yhteys.pk,
            kayttaja=kayttaja if kayttaja and kayttaja.is_authenticated else None,
            toiminto=toiminto,
            tiedot=yhteys.tilannevedos(),
        )


class Tuonti(models.Model):
    """ADIF- tai CSV-tiedoston tuonti. Rivit tallennetaan ensin esikatselua varten."""

    class Tila(models.TextChoices):
        ESIKATSELU = "esikatselu", "esikatselu"
        TALLENNETTU = "tallennettu", "tallennettu"
        PERUTTU = "peruttu", "peruttu"
        KUMOTTU = "kumottu", "kumottu (kirjaukset poistettu)"

    harjoitus = models.ForeignKey(Harjoitus, on_delete=models.CASCADE, related_name="tuonnit")
    asema = models.ForeignKey(Asema, on_delete=models.CASCADE, related_name="tuonnit")
    kayttaja = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    tiedostonimi = models.CharField(max_length=255)
    muoto = models.CharField(max_length=10)
    rivit = models.JSONField(default=list)
    tila = models.CharField(max_length=20, choices=Tila.choices, default=Tila.ESIKATSELU)
    tallennettu_lkm = models.PositiveIntegerField(default=0)
    luotu = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "tuonti"
        verbose_name_plural = "tuonnit"
        ordering = ["-luotu"]

    def __str__(self):
        return f"{self.tiedostonimi} ({self.asema}, {self.luotu:%Y-%m-%d %H:%MZ})"
