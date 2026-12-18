"""Lomakelajien kuvaukset: malli, kentät, listan sarakkeet ja paperipohjan sarakkeet.

Yksi paikka, jota näkymät, sähköinen lomake, A5-tuloste ja Excel-vienti käyttävät.
"""
from dataclasses import dataclass, field

from .models import Asematapahtuma, Energiakirjaus, Hatailmoitus, Kuuluvuusmittaus, Operaattorimerkinta


@dataclass
class Laji:
    tunnus: str
    malli: type
    otsikko: str
    kuvaus: str
    kentat: list
    sarakkeet: list                      # [(otsikko, attr tai funktio)] lista- ja Excel-näkymään
    aikakentta: str = "aika"
    asema_pakollinen: bool = True
    paperi: list = field(default_factory=list)  # [(otsikko, leveys mm)] A5-taulukon sarakkeet
    paperirivit: int = 14
    ohjeankkuri: str = ""


def _naytto(nimi):
    return lambda o: getattr(o, f"get_{nimi}_display")()


def _aika(nimi):
    return lambda o: getattr(o, nimi).strftime("%d.%m. %H:%M") if getattr(o, nimi) else ""


LAJIT = {
    "energia": Laji(
        tunnus="energia", malli=Energiakirjaus, otsikko="Energiankulutuksen seuranta",
        kuvaus="Voimakone, energiapankki, akusto tai ajoneuvo: lukemat noin kahden tunnin välein ja aina tankatessa.",
        kentat=["asema", "aika", "lahde", "laite", "kayntitunnit", "tankattu_l", "polttoaine_jaljella", "matkamittari_km",
                "tyhjakaynti_min", "varaus_pct", "jannite_v", "kuorma_w", "lataus_w", "latauslahde", "lampotila_c", "huom"],
        sarakkeet=[("Aika (UTC)", _aika("aika")), ("Asema", "asema"), ("Lähde", _naytto("lahde")), ("Laite", "laite"),
                   ("Käyntitunnit", "kayntitunnit"), ("Tankattu l", "tankattu_l"), ("Polttoainetta", "polttoaine_jaljella"),
                   ("km", "matkamittari_km"), ("Tyhjäkäynti min", "tyhjakaynti_min"), ("Varaus %", "varaus_pct"),
                   ("V", "jannite_v"), ("Kuorma W", "kuorma_w"), ("Lataus W", "lataus_w"), ("°C", "lampotila_c"),
                   ("Huomiot", "huom")],
        ohjeankkuri="energia",
    ),
    "kuuluvuus": Laji(
        tunnus="kuuluvuus", malli=Kuuluvuusmittaus, otsikko="Kuuluvuuskartoitus (Meshtastic, VHF, UHF)",
        kuvaus="Partio testaa eri paikoista, kuuluuko ajoneuvoradio tai käsiradio vasta-asemalle ja takaisin.",
        kentat=["asema", "partio", "aika", "paikka", "koordinaatti", "valine", "radio", "kanava", "teho_w", "vasta_asema",
                "lahtevat", "tulevat", "rssi", "snr", "hypyt", "huom"],
        sarakkeet=[("Aika (UTC)", _aika("aika")), ("Partio", "partio"), ("Paikka", "paikka"), ("Koordinaatti", "koordinaatti"),
                   ("Väline", _naytto("valine")), ("Radio", _naytto("radio")), ("Kanava", "kanava"), ("W", "teho_w"),
                   ("Vasta-asema", "vasta_asema"), ("Meidät kuultiin", _naytto("lahtevat")),
                   ("Me kuulimme", _naytto("tulevat")), ("RSSI", "rssi"), ("SNR", "snr"), ("Hypyt", "hypyt"),
                   ("Huomiot", "huom")],
        asema_pakollinen=False,
        paperi=[("Aika UTC", 13), ("Paikka / koordinaatti", 34), ("Väline, radio, kanava", 22), ("Vasta-asema", 18),
                ("Meidät kuultiin S/H/E", 13), ("Me kuulimme S/H/E", 13), ("Huom. (RSSI, SNR)", 15)],
        paperirivit=13,
        ohjeankkuri="kuuluvuus",
    ),
    "hata": Laji(
        tunnus="hata", malli=Hatailmoitus, otsikko="Hätäilmoituksen vastaanotto ja välitys",
        kuvaus="Yksi ilmoitus per sivu. Kirjaa sanasta sanaan, lue takaisin, välitä ja vaadi toisto.",
        kentat=["asema", "numero", "vastaanotettu", "vastaanottotapa", "vastaanotto_kanava", "ilmoittaja",
                "ilmoittajan_tavoitettavuus", "tapahtuma", "sijainti", "koordinaatti", "vaarat", "kulkureitti",
                "loukkaantuneet", "apu", "takaisinluku_ok", "valitetty", "valitystapa", "valitetty_kenelle",
                "valitys_kanava", "vastaanottaja_toisti_ok", "kuitattu", "poikkeamat", "huom"],
        sarakkeet=[("Nro", "numero"), ("Vastaanotettu", _aika("vastaanotettu")), ("Asema", "asema"),
                   ("Tapa", _naytto("vastaanottotapa")), ("Ilmoittaja", "ilmoittaja"), ("Tapahtuma", "tapahtuma"),
                   ("Sijainti", "sijainti"), ("Loukkaantuneet", "loukkaantuneet"), ("Välitetty", _aika("valitetty")),
                   ("Kenelle", "valitetty_kenelle"), ("Viive min", "viive_min"), ("Kuitattu", _aika("kuitattu")),
                   ("Tila", "tila"), ("Puutteet", lambda o: ", ".join(o.tarkistuspuutteet)), ("Poikkeamat", "poikkeamat")],
        aikakentta="vastaanotettu",
        ohjeankkuri="hata",
    ),
    "asemapaivakirja": Laji(
        tunnus="asemapaivakirja", malli=Asematapahtuma, otsikko="Asemapäiväkirja",
        kuvaus="Antennien ja muun kaluston viat, korjaukset, huollot, lumenpoistot ja muutokset. Ei yhteyksiä eikä energiaa.",
        kentat=["asema", "aika", "kohde", "luokka", "kuvaus", "toimenpide", "kesto_min", "tekijat", "tila"],
        sarakkeet=[("Aika (UTC)", _aika("aika")), ("Asema", "asema"), ("Kohde", "kohde"), ("Merkintä", _naytto("luokka")),
                   ("Havainto / vika", "kuvaus"), ("Toimenpide", "toimenpide"), ("min", "kesto_min"),
                   ("Tekijät", "tekijat"), ("Tila", _naytto("tila"))],
        paperi=[("Aika UTC", 14), ("Kohde", 20), ("Merkintä (kirjain)", 14), ("Havainto / vika ja toimenpide", 54),
                ("min", 9), ("Tekijä", 17)],
        paperirivit=15,
        ohjeankkuri="asemapaivakirja",
    ),
    "operaattori": Laji(
        tunnus="operaattori", malli=Operaattorimerkinta, otsikko="Operaattoripäiväkirja",
        kuvaus="Henkilön kuormitus: päivystys, ajo, uni, lepo ja ruokailut. Jokainen täyttää omansa.",
        kentat=["kayttaja", "nimi", "asema", "alku", "loppu", "toiminta", "vireys", "huom"],
        sarakkeet=[("Henkilö", "henkilo"), ("Asema", "asema"), ("Alku (UTC)", _aika("alku")), ("Loppu (UTC)", _aika("loppu")),
                   ("h", "kesto_h"), ("Toiminta", _naytto("toiminta")), ("Vireys", "vireys"), ("Huomiot", "huom")],
        aikakentta="alku",
        asema_pakollinen=False,
        paperi=[("Alku UTC", 15), ("Loppu UTC", 15), ("Toiminta (kirjain)", 20), ("Vireys 1–5", 13), ("Huomiot (mitä söi, unen laatu, km)", 65)],
        paperirivit=16,
        ohjeankkuri="operaattori",
    ),
}

ENERGIA_PAPERI = {
    "aggregaatti": [("Aika UTC", 15), ("Käyntitunnit h", 18), ("Tankattu l", 16), ("Jäljellä", 16), ("Kuorma W", 16),
                    ("°C", 10), ("Huomiot", 37)],
    "energiapankki": [("Aika UTC", 15), ("Varaus %", 15), ("V", 13), ("Kuorma W", 16), ("Lataus W", 16),
                      ("Latauslähde", 22), ("Huomiot", 31)],
    "ajoneuvo": [("Aika UTC", 15), ("Matkamittari km", 20), ("Tankattu l", 15), ("Jäljellä", 15),
                 ("Tyhjäkäynti min", 18), ("Akku V", 12), ("Huomiot", 33)],
}
ENERGIA_PAPERI["akusto"] = ENERGIA_PAPERI["energiapankki"]


def arvo(obj, sarake):
    _, a = sarake
    v = a(obj) if callable(a) else getattr(obj, a)
    return "" if v is None else v
