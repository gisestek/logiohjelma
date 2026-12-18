"""Harjoitukset, viestiasemat ja asemakortit.

Kenttien nimet vastaavat dokumenttipohjien avaimia (docs/pohjat), esim.
`asema.tunnus` -> Asema.tunnus, `sijainti.mgrs` -> Sijainti.mgrs ja
`antenni.korkeus_m` -> Antenni.korkeus_m.
"""
import io
import uuid
from pathlib import PurePosixPath

from django.conf import settings
from django.core.files.base import ContentFile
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
    kuvake = models.ImageField(
        upload_to="kuvakkeet/", blank=True, help_text="Harjoituksen tunnus- tai logokuva (PNG, JPG). Näkyy valinnassa ja yläpalkissa."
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
    operaattorit_muut = models.CharField(
        "muut operaattorit", max_length=255, blank=True, help_text="Operaattorit, joilla ei ole tunnusta palveluun."
    )
    # Asemakortin kerran per asema -kentät, jotka eivät kuulu toistuviin riveihin
    radio_lisalaitteet = models.TextField(
        "lisälaitteet (radio.lisalaitteet)", blank=True,
        help_text="Viritin, vahvistin, suodattimet, modeemi, tietokone, TNC, äänikortti",
    )
    antenni_masto = models.TextField("masto, tuenta ja kiinnitys (antenni.masto)", blank=True)
    antenni_pystytys = models.CharField("pystytysaika ja henkilömäärä (antenni.pystytys)", max_length=200, blank=True)
    syotto_varaosat = models.TextField("varaliittimet ja adapterit (syotto.varaosat)", blank=True)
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

    @property
    def lahetelajit(self):
        """Aseman radioiden lähetelajit joukkona (isoin kirjaimin)."""
        lajit = set()
        for r in self.radiot.all():
            lajit |= r.lahetelajilista
        return lajit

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
    def dms(self):
        return self.piste.dms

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


# --- Asemakortin toistuvat rivit ja osiot ---------------------------------------

class KortinRivi(models.Model):
    """Yhteinen pohja toistuville riveille (R1, A1, S1, B1, K1)."""

    ETULIITE = ""
    nro = models.CharField("#", max_length=10, blank=True)

    class Meta:
        abstract = True
        ordering = ["nro"]

    def save(self, *args, **kwargs):
        if not self.nro:
            olemassa = set(type(self).objects.filter(asema=self.asema).values_list("nro", flat=True))
            i = 1
            while f"{self.ETULIITE}{i}" in olemassa:
                i += 1
            self.nro = f"{self.ETULIITE}{i}"
        super().save(*args, **kwargs)


class Radio(KortinRivi):
    ETULIITE = "R"
    asema = models.ForeignKey(Asema, on_delete=models.CASCADE, related_name="radiot")
    malli = models.CharField("valmistaja ja malli", max_length=100)
    tunniste = models.CharField("sarjanro / tunniste", max_length=100, blank=True)
    alueet = models.CharField("taajuusalueet", max_length=200, blank=True, help_text="Esim. HF 1,8–30 MHz, 2m, 70cm")
    lahetelajit = models.CharField("lähetelajit", max_length=200, blank=True, help_text="Pilkuilla eroteltuna, esim. SSB, CW, FT8, VARA HF")
    teho_max_w = models.DecimalField("maksimiteho W", max_digits=7, decimal_places=1, null=True, blank=True)
    teho_kaytetty_w = models.DecimalField("käytetty teho W", max_digits=7, decimal_places=1, null=True, blank=True)
    ohjelmisto = models.CharField("ohjelmisto / firmware", max_length=100, blank=True)
    huom = models.CharField("huom.", max_length=255, blank=True)

    class Meta(KortinRivi.Meta):
        verbose_name = "radio"
        verbose_name_plural = "radiot"

    def __str__(self):
        return f"{self.nro} {self.malli}"

    @property
    def lahetelajilista(self):
        return {l.strip().upper() for l in self.lahetelajit.replace(";", ",").split(",") if l.strip()}


class Antenni(KortinRivi):
    """Antenni määrämuotoisena, jotta tietoja voi käyttää myöhemmin esim. etenemissimulointiin.

    Suunnat ovat asteita pohjoisesta myötäpäivään (0 = pohjoinen, 90 = itä).
    - Lanka-antenneissa (dipoli, inverted V, EFHW, vaakasilmukka) kirjataan LANGAN suunta 0–179°.
      Dipolin säteilyn pääsuunnat ovat kohtisuoraan lankaa vastaan (langan suunta ± 90°).
    - Suunta-antenneissa kirjataan säteilyn PÄÄSUUNTA (pääkeilan atsimuutti) 0–359°.
    """

    class Laji(models.TextChoices):
        DIPOLI = "dipoli", "Dipoli (vaaka)"
        INVERTED_V = "inverted_v", "Inverted V"
        NVIS = "nvis", "NVIS-dipoli (matala vaakadipoli)"
        EFHW = "efhw", "Päätesyötetty lanka (EFHW, pitkälanka)"
        VAAKASILMUKKA = "vaakasilmukka", "Vaakasilmukka (loop)"
        MAGNEETTISILMUKKA = "magneettisilmukka", "Magneettisilmukka"
        PYSTY = "pysty", "Pystyantenni / GP"
        PIISKA = "piiska", "Ajoneuvo- tai reppupiiska"
        YAGI = "yagi", "Suunta-antenni (yagi, LPDA, moxon)"
        MUU = "muu", "Muu"

    class Polarisaatio(models.TextChoices):
        VAAKA = "vaaka", "vaaka"
        PYSTY = "pysty", "pysty"
        VINO = "vino", "vino / sekoitettu"
        YMPYRA = "ympyra", "ympyrä"

    class Kuvio(models.TextChoices):
        YMPARI = "ympari", "ympärisäteilevä"
        KAKSI = "kaksi", "kaksisuuntainen (kahdeksikko)"
        SUUNNATTU = "suunnattu", "suunnattu"
        NVIS = "nvis", "NVIS (pääosin ylöspäin)"

    # Mitkä lisäkentät kuuluvat millekin antennilajille (lomake näyttää vain nämä)
    KENTAT_LAJEITTAIN = {
        "dipoli": ["lanka_suunta_ast", "pituus_m"],
        "inverted_v": ["lanka_suunta_ast", "pituus_m", "kulma_ast"],
        "nvis": ["lanka_suunta_ast", "pituus_m"],
        "efhw": ["lanka_suunta_ast", "pituus_m", "vastapainot"],
        "vaakasilmukka": ["pituus_m"],
        "magneettisilmukka": ["atsimuutti_ast", "pituus_m"],
        "pysty": ["pituus_m", "vastapainot"],
        "piiska": ["pituus_m", "vastapainot"],
        "yagi": ["atsimuutti_ast", "vahvistus_dbi", "elementit"],
        "muu": ["lanka_suunta_ast", "atsimuutti_ast", "pituus_m", "vastapainot", "vahvistus_dbi"],
    }
    OLETUKSET = {
        "dipoli": ("vaaka", "kaksi"),
        "inverted_v": ("vaaka", "kaksi"),
        "nvis": ("vaaka", "nvis"),
        "efhw": ("vino", "kaksi"),
        "vaakasilmukka": ("vaaka", "ympari"),
        "magneettisilmukka": ("pysty", "kaksi"),
        "pysty": ("pysty", "ympari"),
        "piiska": ("pysty", "ympari"),
        "yagi": ("vaaka", "suunnattu"),
    }

    ETULIITE = "A"
    asema = models.ForeignKey(Asema, on_delete=models.CASCADE, related_name="antennit")
    laji = models.CharField("antennityyppi", max_length=20, choices=Laji.choices, default=Laji.DIPOLI)
    tyyppi = models.CharField("tarkenne", max_length=100, blank=True, help_text="Vapaa tarkenne, esim. 'G5RV' tai 'trap-dipoli 80/40'")
    malli = models.CharField("malli / oma rakenne", max_length=100, blank=True)
    alue = models.CharField("taajuusalue", max_length=100, blank=True, help_text="Esim. 80m, 60m, 40m")
    polarisaatio = models.CharField(max_length=10, choices=Polarisaatio.choices, blank=True)
    sateilykuvio = models.CharField("säteilykuvio", max_length=10, choices=Kuvio.choices, blank=True)
    korkeus_m = models.DecimalField("korkeus maasta m", max_digits=6, decimal_places=1, null=True, blank=True,
                                    help_text="Syöttöpisteen tai keskikohdan korkeus")
    lanka_suunta_ast = models.PositiveSmallIntegerField(
        "langan suunta °", null=True, blank=True,
        help_text="0–179°. 0 = pohjois–etelä, 90 = itä–länsi. Säteily on voimakkain kohtisuoraan lankaa vastaan.",
    )
    atsimuutti_ast = models.PositiveSmallIntegerField(
        "pääsuunta °", null=True, blank=True, help_text="0–359°, säteilyn pääkeilan suunta (0 = pohjoinen, 90 = itä)"
    )
    pituus_m = models.DecimalField("pituus / koko m", max_digits=7, decimal_places=2, null=True, blank=True,
                                   help_text="Langan kokonaispituus, säteilijän pituus tai silmukan halkaisija")
    kulma_ast = models.PositiveSmallIntegerField("kärkikulma °", null=True, blank=True, help_text="Inverted V:n haarojen välinen kulma")
    vahvistus_dbi = models.DecimalField("vahvistus dBi", max_digits=4, decimal_places=1, null=True, blank=True)
    elementit = models.PositiveSmallIntegerField("elementtejä", null=True, blank=True)
    vastapainot = models.CharField("vastapainot", max_length=100, blank=True, help_text="Määrä ja pituus, esim. 4 × 10 m")
    suunta = models.CharField("suuntaus / asento (vanha vapaa kenttä)", max_length=100, blank=True)
    mitat = models.CharField("pituus / mitat (vanha vapaa kenttä)", max_length=100, blank=True)
    maadoitus = models.CharField("maadoitus", max_length=200, blank=True)
    swr = models.CharField("SWR mitattu", max_length=100, blank=True)
    radio = models.ForeignKey(Radio, null=True, blank=True, on_delete=models.SET_NULL, related_name="antennit", verbose_name="liitetty radioon")
    huom = models.CharField("huom.", max_length=255, blank=True)

    class Meta(KortinRivi.Meta):
        verbose_name = "antenni"
        verbose_name_plural = "antennit"

    def __str__(self):
        return f"{self.nro} {self.get_laji_display()}{' ' + self.tyyppi if self.tyyppi else ''}"

    @property
    def suuntateksti(self):
        if self.atsimuutti_ast is not None:
            return f"pääsuunta {self.atsimuutti_ast}°"
        if self.lanka_suunta_ast is not None:
            a = self.lanka_suunta_ast % 180
            return f"lanka {a}°–{a + 180}°, pääsuunnat {(a + 90) % 360}° ja {(a + 270) % 360}°"
        return self.suunta

    @property
    def mitat_teksti(self):
        """Lajin mukaiset mitat yhdellä rivillä kortille ja tulosteeseen."""
        def luku(x):
            return f"{x.normalize():f}" if x is not None else ""

        osat = []
        if self.pituus_m is not None:
            osat.append(f"{luku(self.pituus_m)} m")
        if self.kulma_ast is not None:
            osat.append(f"kärkikulma {self.kulma_ast}°")
        if self.elementit is not None:
            osat.append(f"{self.elementit} el.")
        if self.vahvistus_dbi is not None:
            osat.append(f"{luku(self.vahvistus_dbi)} dBi")
        if self.vastapainot:
            osat.append(f"vastapainot {self.vastapainot}")
        if self.mitat:
            osat.append(self.mitat)
        return ", ".join(osat)


class Syotto(KortinRivi):
    ETULIITE = "S"
    asema = models.ForeignKey(Asema, on_delete=models.CASCADE, related_name="syotot")
    vali = models.CharField("väli (mistä → mihin)", max_length=100, blank=True, help_text="Esim. R1 → A1")
    kaapeli = models.CharField("kaapelityyppi", max_length=100, blank=True, help_text="RG-58, RG-213, LMR-400…")
    pituus_m = models.DecimalField("pituus m", max_digits=6, decimal_places=1, null=True, blank=True)
    liitin_a = models.CharField("liitin päässä A", max_length=50, blank=True)
    liitin_b = models.CharField("liitin päässä B", max_length=50, blank=True)
    adapterit = models.CharField(max_length=200, blank=True)
    balun = models.CharField("balun / unun / kuristin", max_length=100, blank=True)
    huom = models.CharField("huom.", max_length=255, blank=True)

    class Meta(KortinRivi.Meta):
        verbose_name = "syöttöjohto"
        verbose_name_plural = "syöttöjohdot"

    def __str__(self):
        return f"{self.nro} {self.vali}"


class Akku(KortinRivi):
    ETULIITE = "B"
    asema = models.ForeignKey(Asema, on_delete=models.CASCADE, related_name="akut")
    kemia = models.CharField(max_length=50, blank=True, help_text="LiFePO4, lyijy, Li-ion")
    jannite_v = models.DecimalField("nimellisjännite V", max_digits=5, decimal_places=1, null=True, blank=True)
    kapasiteetti_ah = models.DecimalField("kapasiteetti Ah", max_digits=6, decimal_places=1, null=True, blank=True)
    alku_pct = models.PositiveSmallIntegerField("lataustila alussa %", null=True, blank=True)
    loppu_pct = models.PositiveSmallIntegerField("lataustila lopussa %", null=True, blank=True)
    kayttoaika_h = models.DecimalField("käyttöaika h", max_digits=5, decimal_places=1, null=True, blank=True)
    lataus = models.CharField("lataustapa", max_length=100, blank=True)
    huom = models.CharField("huom. (kylmä, ikä)", max_length=255, blank=True)

    class Meta(KortinRivi.Meta):
        verbose_name = "akku"
        verbose_name_plural = "akut"

    def __str__(self):
        return f"{self.nro} {self.kemia} {self.kapasiteetti_ah or ''} Ah"


class Sahko(models.Model):
    asema = models.OneToOneField(Asema, on_delete=models.CASCADE, related_name="sahko")
    lahde = models.CharField("virtalähde", max_length=200, blank=True, help_text="Verkko / aggregaatti / akku / aurinko / ajoneuvo")
    jannite_virta = models.CharField("jännite (V) ja suurin virta (A)", max_length=100, blank=True)
    kulutus = models.CharField("arvioitu kulutus RX / TX", max_length=100, blank=True)
    liittimet = models.CharField("virtaliittimet", max_length=200, blank=True, help_text="Anderson PowerPole, XT60, tupakansytytin…")
    sulakkeet = models.CharField("sulakkeet (koko, sijainti)", max_length=200, blank=True)
    maadoitus = models.TextField("maadoitus ja sähköturvallisuus", blank=True)
    aggregaatti = models.TextField("aggregaatti: malli, teho, kulutus, polttoaine", blank=True)

    class Meta:
        verbose_name = "sähkö"
        verbose_name_plural = "sähkö"


class Suunnitelma(models.Model):
    asema = models.OneToOneField(Asema, on_delete=models.CASCADE, related_name="suunnitelma")
    taajuudet = models.TextField("suunnitellut taajuudet / kanavat", blank=True)
    vastaasemat = models.TextField("suunnitellut vasta-asemat", blank=True)
    aikataulu = models.TextField("yhteysaikataulu (UTC)", blank=True)
    varayhteydet = models.TextField("varayhteydet ja -taajuudet", blank=True)

    class Meta:
        verbose_name = "yhteyssuunnitelma"
        verbose_name_plural = "yhteyssuunnitelmat"


class Havainto(models.Model):
    asema = models.OneToOneField(Asema, on_delete=models.CASCADE, related_name="havainto")
    toimi = models.TextField("mikä toimi", blank=True)
    ongelmat = models.TextField("ongelmat ja viat (aika UTC, mitä tapahtui, miten korjattiin)", blank=True)
    hairiot = models.TextField("häiriöt (paikalliset, sää, kohina)", blank=True)
    saa = models.TextField("sää ja olosuhteet", blank=True)
    varusteet = models.TextField("puuttuneet tai turhat varusteet", blank=True)
    ensi_kerralla = models.TextField("seuraavalla kerralla tehdään toisin", blank=True)

    class Meta:
        verbose_name = "havainnot"
        verbose_name_plural = "havainnot"


def _kuvapolku(kuva, nimi):
    paate = PurePosixPath(nimi).suffix.lower() or ".jpg"
    return f"asemat/{kuva.asema.harjoitus.tunnus}/{kuva.asema.tunnus}_{uuid.uuid4().hex[:8]}{paate}"


class Kuva(KortinRivi):
    ETULIITE = "K"
    PIENOISKOKO = (480, 480)
    asema = models.ForeignKey(Asema, on_delete=models.CASCADE, related_name="kuvat")
    tiedosto = models.ImageField(upload_to=_kuvapolku)
    pienoiskuva = models.ImageField(upload_to="asemat/pienoiskuvat/", blank=True)
    kuvaus = models.CharField("mitä kuvassa", max_length=255, blank=True)
    suunta = models.CharField("suunta / kuvauspaikka", max_length=100, blank=True)
    ladannut = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    ladattu = models.DateTimeField(auto_now_add=True)

    class Meta(KortinRivi.Meta):
        verbose_name = "kuva"
        verbose_name_plural = "kuvat"

    def __str__(self):
        return f"{self.nro} {self.kuvaus}"

    def tee_pienoiskuva(self):
        from PIL import Image, ImageOps

        self.tiedosto.open("rb")
        with Image.open(self.tiedosto) as kuva:
            kuva = ImageOps.exif_transpose(kuva).convert("RGB")
            kuva.thumbnail(self.PIENOISKOKO)
            puskuri = io.BytesIO()
            kuva.save(puskuri, "JPEG", quality=82)
        nimi = PurePosixPath(self.tiedosto.name).stem + "_pieni.jpg"
        self.pienoiskuva.save(nimi, ContentFile(puskuri.getvalue()), save=False)

    def delete(self, *args, **kwargs):
        tiedostot = [self.tiedosto, self.pienoiskuva]
        super().delete(*args, **kwargs)
        for t in tiedostot:
            if t:
                t.delete(save=False)


# --- Viestiperusteet -----------------------------------------------------------------

def _viestiperustepolku(vp, nimi):
    paate = PurePosixPath(nimi).suffix.lower()
    return f"viestiperusteet/{vp.harjoitus.tunnus}/v{vp.versio}_{uuid.uuid4().hex[:8]}{paate}"


class Viestiperusteet(models.Model):
    """Harjoituksen viestiperusteet Excel-taulukkona. Jokainen lataus on uusi versio."""

    harjoitus = models.ForeignKey(Harjoitus, on_delete=models.CASCADE, related_name="viestiperusteet")
    versio = models.PositiveIntegerField()
    tiedosto = models.FileField(upload_to=_viestiperustepolku)
    alkuperainen_nimi = models.CharField(max_length=255)
    muutokset = models.TextField("muutokset edelliseen", blank=True)
    sisalto = models.JSONField(default=list, help_text="Taulukon välilehdet esitettävässä muodossa")
    ladannut = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    ladattu = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "viestiperusteet"
        verbose_name_plural = "viestiperusteet"
        ordering = ["-versio"]
        constraints = [models.UniqueConstraint(fields=["harjoitus", "versio"], name="viestiperusteet_versio")]

    def __str__(self):
        return f"{self.harjoitus} v{self.versio}"


# --- Päivystysvuorot ja vuoronvaihto ----------------------------------------------------

class Vuoro(models.Model):
    """Aseman päivystysvuoro: kuka päivysti milloinkin."""

    asema = models.ForeignKey(Asema, on_delete=models.CASCADE, related_name="vuorot")
    paivystaja = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="vuorot", verbose_name="päivystäjä"
    )
    paivystaja_nimi = models.CharField(
        "päivystäjä (nimi/kutsu)", max_length=100, blank=True, help_text="Jos päivystäjällä ei ole tunnusta palveluun."
    )
    alku = models.DateTimeField("alku (UTC)")
    loppu = models.DateTimeField("loppu (UTC)", null=True, blank=True)
    huomiot = models.TextField(blank=True)

    class Meta:
        verbose_name = "päivystysvuoro"
        verbose_name_plural = "päivystysvuorot"
        ordering = ["-alku"]

    def __str__(self):
        return f"{self.asema}: {self.nimi} {self.alku:%d.%m. %H:%M}Z"

    @property
    def nimi(self):
        if self.paivystaja_id:
            k = self.paivystaja
            koko = k.get_full_name()
            return f"{koko} ({k.get_username()})" if koko else k.get_username()
        return self.paivystaja_nimi or "?"

    @property
    def kesto_h(self):
        if self.loppu:
            return round((self.loppu - self.alku).total_seconds() / 3600, 1)
        return None


class Tarkistuskohta(models.Model):
    """Vuoronvaihdon tarkistuslistan kohta. Harjoituksen johto muokkaa listaa."""

    OLETUKSET = [
        "Avoimet ja kuittaamattomat viestit",
        "Seuraavat sovitut yhteysajat ja -taajuudet",
        "Viimeisimmät yhteydet ja yhteysvälien tila",
        "Laitteiden tila, viat ja tehdyt muutokset",
        "Akkujen varaustila ja polttoaine",
        "Häiriöt ja keliolosuhteet",
        "Johdon tiedotteet ja käskyt",
        "Loki ajan tasalla",
    ]

    harjoitus = models.ForeignKey(Harjoitus, on_delete=models.CASCADE, related_name="tarkistuskohdat")
    teksti = models.CharField(max_length=255)
    jarjestys = models.PositiveIntegerField(default=0)
    aktiivinen = models.BooleanField(default=True)

    class Meta:
        verbose_name = "vuoronvaihdon tarkistuskohta"
        verbose_name_plural = "vuoronvaihdon tarkistuslista"
        ordering = ["jarjestys", "pk"]

    def __str__(self):
        return self.teksti

    @classmethod
    def harjoitukselle(cls, harjoitus):
        """Palauttaa aktiiviset kohdat. Luo oletuslistan, jos harjoituksella ei vielä ole listaa."""
        if not cls.objects.filter(harjoitus=harjoitus).exists():
            edellinen = list(cls.objects.filter(harjoitus_id=harjoitus.edellinen_id)) if harjoitus.edellinen_id else []
            tekstit = [(k.teksti, k.jarjestys, k.aktiivinen) for k in edellinen] or [
                (t, (i + 1) * 10, True) for i, t in enumerate(cls.OLETUKSET)
            ]
            cls.objects.bulk_create([cls(harjoitus=harjoitus, teksti=t, jarjestys=j, aktiivinen=a) for t, j, a in tekstit])
        return cls.objects.filter(harjoitus=harjoitus, aktiivinen=True)


class Vuoronvaihto(models.Model):
    asema = models.ForeignKey(Asema, on_delete=models.CASCADE, related_name="vuoronvaihdot")
    aika = models.DateTimeField("aika (UTC)")
    luovutettu_vuoro = models.ForeignKey(Vuoro, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    uusi_vuoro = models.ForeignKey(Vuoro, null=True, on_delete=models.SET_NULL, related_name="+")
    kohdat = models.JSONField(default=list, help_text="[{teksti, ok, huom}]")
    siirtyvat_tiedot = models.TextField("siirtyvät tiedot", blank=True)
    kirjaaja = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)

    class Meta:
        verbose_name = "vuoronvaihto"
        verbose_name_plural = "vuoronvaihdot"
        ordering = ["-aika"]

    def __str__(self):
        return f"{self.asema} {self.aika:%d.%m. %H:%M}Z"

    @property
    def tarkistamatta(self):
        return [k for k in self.kohdat if not k.get("ok")]
