"""Asemien dokumentointilomakkeet: energia, kuuluvuus, hätäilmoitukset, asemapäiväkirja ja operaattoripäiväkirja.

Jokaisella lomakkeella on sama rakenne paperilla (A5-vihko) ja palvelussa, jotta paperilta siirto on suoraa.
"""
from django.conf import settings
from django.db import models

from harjoitukset import koordinaatit
from harjoitukset.models import Asema, Harjoitus

AIKA = "aika (UTC)"


class Merkinta(models.Model):
    """Yhteinen pohja: harjoitus, kirjaaja ja aikaleimat."""

    harjoitus = models.ForeignKey(Harjoitus, on_delete=models.CASCADE, related_name="+")
    kirjaaja = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    luotu = models.DateTimeField(auto_now_add=True)
    muokattu = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


# --- 1. Energiankulutuksen seuranta -----------------------------------------------------

class Energiakirjaus(Merkinta):
    class Lahde(models.TextChoices):
        AGGREGAATTI = "aggregaatti", "Voimakone (aggregaatti)"
        ENERGIAPANKKI = "energiapankki", "Energiapankki (EcoFlow tms.)"
        AKUSTO = "akusto", "Akusto"
        AJONEUVO = "ajoneuvo", "Ajoneuvo"

    # Kentät, jotka näytetään kunkin lähteen lomakkeella ja paperipohjassa
    KENTAT_LAHTEITTAIN = {
        "aggregaatti": ["kayntitunnit", "tankattu_l", "polttoaine_jaljella", "kuorma_w"],
        "energiapankki": ["varaus_pct", "jannite_v", "kuorma_w", "lataus_w", "latauslahde"],
        "akusto": ["varaus_pct", "jannite_v", "kuorma_w", "lataus_w", "latauslahde"],
        "ajoneuvo": ["matkamittari_km", "tankattu_l", "polttoaine_jaljella", "tyhjakaynti_min", "jannite_v"],
    }

    asema = models.ForeignKey(Asema, on_delete=models.CASCADE, related_name="energiakirjaukset")
    aika = models.DateTimeField(AIKA)
    lahde = models.CharField("energialähde", max_length=20, choices=Lahde.choices)
    laite = models.CharField("laite", max_length=100, blank=True, help_text="Esim. Honda EU22i, EcoFlow Delta 2, auton rekisterinumero")
    kayntitunnit = models.DecimalField("käyntitunnit (tuntimittari) h", max_digits=8, decimal_places=1, null=True, blank=True)
    tankattu_l = models.DecimalField("tankattu l", max_digits=6, decimal_places=1, null=True, blank=True)
    polttoaine_jaljella = models.CharField("polttoainetta jäljellä", max_length=30, blank=True, help_text="Litroina tai osuutena, esim. 3 l tai 1/2")
    kuorma_w = models.DecimalField("kuorma W", max_digits=7, decimal_places=0, null=True, blank=True, help_text="Laitteen näyttämä ulosotto")
    varaus_pct = models.PositiveSmallIntegerField("varaus %", null=True, blank=True)
    jannite_v = models.DecimalField("jännite V", max_digits=5, decimal_places=2, null=True, blank=True)
    lataus_w = models.DecimalField("lataus sisään W", max_digits=7, decimal_places=0, null=True, blank=True)
    latauslahde = models.CharField("latauslähde", max_length=50, blank=True, help_text="Aurinkopaneeli, aggregaatti, ajoneuvo, verkko")
    matkamittari_km = models.PositiveIntegerField("matkamittari km", null=True, blank=True)
    tyhjakaynti_min = models.PositiveIntegerField("tyhjäkäynti edellisestä min", null=True, blank=True)
    lampotila_c = models.DecimalField("ulkolämpötila °C", max_digits=4, decimal_places=1, null=True, blank=True)
    huom = models.CharField("huomiot", max_length=255, blank=True)

    class Meta:
        verbose_name = "energiakirjaus"
        verbose_name_plural = "energiakirjaukset"
        ordering = ["-aika"]

    def __str__(self):
        return f"{self.asema} {self.aika:%d.%m. %H:%M}Z {self.get_lahde_display()}"


# --- 2. Kuuluvuuskartoitus (Meshtastic, VHF, UHF) ----------------------------------------

class Kuuluvuusmittaus(Merkinta):
    class Valine(models.TextChoices):
        MESHTASTIC = "meshtastic", "Meshtastic"
        VHF = "vhf", "VHF"
        UHF = "uhf", "UHF"
        PMR = "pmr", "PMR446"
        LVE = "lve", "LVE / RHA68"
        MUU = "muu", "muu"

    class Radio(models.TextChoices):
        AJONEUVO = "ajoneuvo", "ajoneuvoradio"
        KASI = "kasi", "käsiradio"
        KIINTEA = "kiintea", "kiinteä / mastoantenni"
        SOLMU = "solmu", "Meshtastic-solmu"

    class Kuuluvuus(models.TextChoices):
        SELVA = "selva", "selvä"
        HEIKKO = "heikko", "heikko / rätisee"
        EI = "ei", "ei kuulu"
        EI_TESTATTU = "", "ei testattu"

    asema = models.ForeignKey(Asema, null=True, blank=True, on_delete=models.SET_NULL, related_name="kuuluvuusmittaukset",
                              verbose_name="oma asema / partion tukiasema")
    partio = models.CharField("partio", max_length=50, blank=True, help_text="Partion tunnus tai ajoneuvo")
    aika = models.DateTimeField(AIKA)
    paikka = models.CharField("paikka", max_length=100, help_text="Paikan nimi tai kuvaus, esim. Vikajärven risteys")
    koordinaatti = models.CharField("koordinaatti", max_length=100, blank=True, help_text="WGS84, MGRS tai lokaattori")
    lat = models.FloatField(null=True, blank=True, editable=False)
    lon = models.FloatField(null=True, blank=True, editable=False)
    valine = models.CharField("väline", max_length=20, choices=Valine.choices)
    radio = models.CharField("radio", max_length=20, choices=Radio.choices)
    kanava = models.CharField("kanava / taajuus", max_length=50, blank=True)
    teho_w = models.DecimalField("teho W", max_digits=6, decimal_places=1, null=True, blank=True)
    vasta_asema = models.CharField("vasta-asema", max_length=50, help_text="Kutsu, aseman nimi tai solmu")
    lahtevat = models.CharField("meidät kuultiin", max_length=10, choices=Kuuluvuus.choices, blank=True)
    tulevat = models.CharField("me kuulimme", max_length=10, choices=Kuuluvuus.choices, blank=True)
    rssi = models.SmallIntegerField("RSSI dBm", null=True, blank=True)
    snr = models.DecimalField("SNR dB", max_digits=4, decimal_places=1, null=True, blank=True)
    hypyt = models.PositiveSmallIntegerField("hyppyjä (Meshtastic)", null=True, blank=True)
    huom = models.CharField("huomiot", max_length=255, blank=True, help_text="Maasto, esteet, sää")

    class Meta:
        verbose_name = "kuuluvuusmittaus"
        verbose_name_plural = "kuuluvuusmittaukset"
        ordering = ["-aika"]

    def __str__(self):
        return f"{self.paikka} → {self.vasta_asema} {self.aika:%H:%M}Z"

    def save(self, *args, **kwargs):
        self.lat = self.lon = None
        if self.koordinaatti:
            try:
                p = koordinaatit.jasenna(self.koordinaatti)
                self.lat, self.lon = p.lat, p.lon
            except koordinaatit.KoordinaattiVirhe:
                pass
        super().save(*args, **kwargs)

    @property
    def piste(self):
        return koordinaatit.Piste(self.lat, self.lon) if self.lat is not None else None

    @property
    def tulos(self):
        """Yhteenveto molemmista suunnista: selva, heikko, yksi (vain toinen suunta) tai ei."""
        arvot = {self.lahtevat, self.tulevat} - {""}
        if not arvot:
            return ""
        if arvot == {"selva"}:
            return "selva"
        if "ei" in arvot and arvot != {"ei"}:
            return "yksi"
        if arvot == {"ei"}:
            return "ei"
        return "heikko"


# --- 3. Hätäilmoituksen vastaanotto ja välitys -------------------------------------------

class Hatailmoitus(Merkinta):
    """Rakenne METHANE-mallin mukaan. Takaisinluku ja vastaanottajan toisto ovat pakollisia tarkistuksia."""

    class Tapa(models.TextChoices):
        RADIO = "radio", "radio"
        PUHELIN = "puhelin", "puhelin"
        MESHTASTIC = "meshtastic", "Meshtastic / tekstiviesti"
        HENKILO = "henkilo", "henkilö paikan päällä"
        LAHETTI = "lahetti", "lähetti / paperiviesti"
        MUU = "muu", "muu"

    asema = models.ForeignKey(Asema, on_delete=models.CASCADE, related_name="hatailmoitukset")
    numero = models.CharField("ilmoituksen numero", max_length=20, blank=True)
    # Vastaanotto
    vastaanotettu = models.DateTimeField("vastaanotettu (UTC)")
    vastaanottotapa = models.CharField("vastaanottotapa", max_length=20, choices=Tapa.choices)
    vastaanotto_kanava = models.CharField("kanava / taajuus / numero", max_length=50, blank=True)
    ilmoittaja = models.CharField("ilmoittaja (kutsu / nimi)", max_length=100)
    ilmoittajan_tavoitettavuus = models.CharField("miten ilmoittaja tavoitetaan", max_length=100, blank=True)
    # METHANE
    tapahtuma = models.TextField("M+T: mitä on tapahtunut", help_text="Onnettomuuden tai tilanteen laji, lyhyesti")
    sijainti = models.TextField("E: tarkka sijainti", help_text="Osoite, paikan nimi, maamerkit")
    koordinaatti = models.CharField("koordinaatti", max_length=100, blank=True)
    vaarat = models.TextField("H: vaarat", blank=True, help_text="Tuli, vesi, sähkö, kemikaalit, liikenne, sää")
    kulkureitti = models.TextField("A: kulkureitti", blank=True, help_text="Miten paikalle pääsee, kohtaamispaikka")
    loukkaantuneet = models.CharField("N: loukkaantuneiden määrä ja tila", max_length=200, blank=True)
    apu = models.TextField("E: tarvittava apu / paikalla jo", blank=True)
    takaisinluku_ok = models.BooleanField(
        "luettu takaisin ilmoittajalle ja vahvistettu oikeaksi", default=False,
    )
    # Välitys
    valitetty = models.DateTimeField("välitetty (UTC)", null=True, blank=True)
    valitystapa = models.CharField("välitystapa", max_length=20, choices=Tapa.choices, blank=True)
    valitetty_kenelle = models.CharField("välitetty kenelle", max_length=100, blank=True)
    valitys_kanava = models.CharField("välityksen kanava / numero", max_length=50, blank=True)
    vastaanottaja_toisti_ok = models.BooleanField("vastaanottaja toisti viestin ja se tarkistettiin", default=False)
    kuitattu = models.DateTimeField("kuittaus saatu (UTC)", null=True, blank=True)
    poikkeamat = models.TextField("virheet ja poikkeamat", blank=True, help_text="Mikä meni väärin tai korjattiin, ja miten")
    huom = models.TextField("huomiot", blank=True)

    class Meta:
        verbose_name = "hätäilmoitus"
        verbose_name_plural = "hätäilmoitukset"
        ordering = ["-vastaanotettu"]

    def __str__(self):
        return f"{self.numero or 'H?'} {self.vastaanotettu:%d.%m. %H:%M}Z"

    def save(self, *args, **kwargs):
        if not self.numero:
            olemassa = set(Hatailmoitus.objects.filter(harjoitus=self.harjoitus).values_list("numero", flat=True))
            i = 1
            while f"H{i}" in olemassa:
                i += 1
            self.numero = f"H{i}"
        super().save(*args, **kwargs)

    @property
    def tila(self):
        if self.kuitattu and self.vastaanottaja_toisti_ok:
            return "kuitattu"
        if self.valitetty:
            return "välitetty"
        return "vastaanotettu"

    @property
    def tarkistuspuutteet(self):
        puutteet = []
        if not self.takaisinluku_ok:
            puutteet.append("takaisinluku puuttuu")
        if self.valitetty and not self.vastaanottaja_toisti_ok:
            puutteet.append("vastaanottajan toisto puuttuu")
        if self.valitetty and not self.kuitattu:
            puutteet.append("kuittaus puuttuu")
        return puutteet

    @property
    def viive_min(self):
        if self.valitetty:
            return round((self.valitetty - self.vastaanotettu).total_seconds() / 60)
        return None


# --- 4. Asemapäiväkirja (kalusto) ----------------------------------------------------------

class Asematapahtuma(Merkinta):
    class Luokka(models.TextChoices):
        VIKA = "vika", "vika"
        KORJAUS = "korjaus", "korjaus / kunnostus"
        HUOLTO = "huolto", "huolto"
        LUMI = "lumi", "lumen- tai jäänpoisto"
        TARKASTUS = "tarkastus", "tarkastus"
        MUUTOS = "muutos", "muutos / siirto"
        MUU = "muu", "muu"

    class Tila(models.TextChoices):
        AVOIN = "avoin", "avoin"
        KUNNOSSA = "kunnossa", "kunnossa"

    asema = models.ForeignKey(Asema, on_delete=models.CASCADE, related_name="asematapahtumat")
    aika = models.DateTimeField(AIKA)
    kohde = models.CharField("kohde", max_length=100, help_text="Esim. A1 NVIS-dipoli, R1, masto, aggregaatti, teltta")
    luokka = models.CharField("merkintä", max_length=20, choices=Luokka.choices)
    kuvaus = models.TextField("havainto / vika")
    toimenpide = models.TextField("toimenpide", blank=True)
    kesto_min = models.PositiveIntegerField("työaika min", null=True, blank=True)
    tekijat = models.CharField("tekijät", max_length=100, blank=True)
    tila = models.CharField("tila", max_length=10, choices=Tila.choices, default=Tila.KUNNOSSA)

    class Meta:
        verbose_name = "asemapäiväkirjan merkintä"
        verbose_name_plural = "asemapäiväkirja"
        ordering = ["-aika"]

    def __str__(self):
        return f"{self.asema} {self.aika:%d.%m. %H:%M}Z {self.kohde}"


# --- 5. Operaattoripäiväkirja (kuormitus) ---------------------------------------------------

class Operaattorimerkinta(Merkinta):
    class Toiminta(models.TextChoices):
        PAIVYSTYS = "paivystys", "päivystys / operointi"
        AJO = "ajo", "ajo"
        UNI = "uni", "uni"
        LEPO = "lepo", "lepo"
        RUOKAILU = "ruokailu", "ruokailu"
        RAKENNUS = "rakennus", "rakentaminen / huolto"
        SIIRTYMINEN = "siirtyminen", "siirtyminen jalan / suksilla"
        MUU = "muu", "muu"

    LYHENTEET = {"paivystys": "P", "ajo": "A", "uni": "U", "lepo": "L", "ruokailu": "R", "rakennus": "H",
                 "siirtyminen": "S", "muu": "M"}

    kayttaja = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                 related_name="+", verbose_name="henkilö (tunnus)")
    nimi = models.CharField("henkilö", max_length=100, blank=True, help_text="Jos henkilöllä ei ole tunnusta")
    asema = models.ForeignKey(Asema, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    alku = models.DateTimeField("alku (UTC)")
    loppu = models.DateTimeField("loppu (UTC)", null=True, blank=True)
    toiminta = models.CharField("toiminta", max_length=20, choices=Toiminta.choices)
    vireys = models.PositiveSmallIntegerField(
        "vireys 1–5", null=True, blank=True, choices=[(i, str(i)) for i in range(1, 6)],
        help_text="Oma arvio jakson lopussa: 1 = hyvin väsynyt, 5 = virkeä",
    )
    huom = models.CharField("huomiot", max_length=255, blank=True, help_text="Esim. mitä söi, unen laatu, ajomatka km")

    class Meta:
        verbose_name = "operaattoripäiväkirjan merkintä"
        verbose_name_plural = "operaattoripäiväkirja"
        ordering = ["-alku"]

    def __str__(self):
        return f"{self.henkilo} {self.get_toiminta_display()} {self.alku:%d.%m. %H:%M}Z"

    @property
    def henkilo(self):
        if self.kayttaja_id:
            koko = self.kayttaja.get_full_name()
            return koko or self.kayttaja.get_username()
        return self.nimi or "?"

    @property
    def kesto_h(self):
        if self.loppu:
            return round((self.loppu - self.alku).total_seconds() / 3600, 1)
        return None
