"""Koordinaattimuunnokset: WGS84, MGRS, ETRS-TM35FIN ja Maidenhead-lokaattori.

Sijainnit tallennetaan aina WGS84-desimaaliasteina. Muut muodot lasketaan niistä.
"""
import math
import re
from dataclasses import dataclass

import mgrs as _mgrs
from pyproj import Transformer

_MGRS = _mgrs.MGRS()
_WGS84_TM35 = Transformer.from_crs("EPSG:4326", "EPSG:3067", always_xy=True)
_TM35_WGS84 = Transformer.from_crs("EPSG:3067", "EPSG:4326", always_xy=True)
MAAN_SADE_KM = 6371.0088


class KoordinaattiVirhe(ValueError):
    pass


@dataclass(frozen=True)
class Piste:
    lat: float
    lon: float

    @property
    def mgrs(self):
        return mgrs_muotoon(self.lat, self.lon)

    @property
    def tm35fin(self):
        return tm35fin_muotoon(self.lat, self.lon)

    @property
    def lokaattori(self):
        return lokaattoriksi(self.lat, self.lon)

    @property
    def wgs84(self):
        return f"{self.lat:.6f}, {self.lon:.6f}"

    @property
    def dms(self):
        return dms_muotoon(self.lat, self.lon)


def _tarkista(lat, lon):
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise KoordinaattiVirhe("Koordinaatit ovat sallitun alueen ulkopuolella.")
    return Piste(lat, lon)


# --- WGS84 asteet, minuutit, sekunnit (ensisijainen näyttömuoto) ----------------

def _dms(arvo, pos, neg, leveys):
    suunta = pos if arvo >= 0 else neg
    arvo = abs(arvo)
    kokonaiset = round(arvo * 36000)  # kymmenesosasekunteina
    asteet, loput = divmod(kokonaiset, 36000)
    minuutit, kymmenykset = divmod(loput, 600)
    return f"{asteet:0{leveys}d}°{minuutit:02d}'{kymmenykset / 10:04.1f}\"{suunta}"


def dms_muotoon(lat, lon):
    """Esim. 65°00'36.0"N 025°28'12.0"E"""
    return f"{_dms(lat, 'N', 'S', 2)} {_dms(lon, 'E', 'W', 3)}"


# --- MGRS -----------------------------------------------------------------

def mgrs_muotoon(lat, lon, tarkkuus=5):
    """Palauttaa MGRS-merkkijonon välilyönnein, esim. '35V LG 85700 72126'."""
    raaka = _MGRS.toMGRS(lat, lon, MGRSPrecision=tarkkuus)
    if isinstance(raaka, bytes):
        raaka = raaka.decode()
    m = re.match(r"^(\d{1,2}[C-X])([A-Z]{2})(\d*)$", raaka)
    if not m:
        return raaka
    vyohyke, ruutu, numerot = m.groups()
    puoli = len(numerot) // 2
    return f"{vyohyke} {ruutu} {numerot[:puoli]} {numerot[puoli:]}".strip()


_MGRS_RE = re.compile(r"^(\d{1,2})\s*([C-HJ-NP-X])\s*([A-HJ-NP-Z]{2})\s*(\d+)?\s*(\d+)?$", re.I)


def mgrs_pisteeksi(teksti):
    m = _MGRS_RE.match(teksti.strip())
    if not m:
        raise KoordinaattiVirhe("MGRS-muoto ei kelpaa.")
    vyohyke, kaista, ruutu, a, b = m.groups()
    numerot = (a or "") + (b or "")
    if len(numerot) % 2:
        raise KoordinaattiVirhe("MGRS-koordinaatissa itä- ja pohjoisosan pitää olla yhtä pitkät.")
    teksti = f"{int(vyohyke):02d}{kaista.upper()}{ruutu.upper()}{numerot}"
    # Keskitetään piste ruudun keskelle, jos tarkkuus on alle metrin.
    try:
        lat, lon = _MGRS.toLatLon(teksti, inDegrees=True)
    except Exception as e:  # mgrs-kirjasto heittää yleisiä poikkeuksia
        raise KoordinaattiVirhe(f"MGRS-koordinaattia ei voitu muuntaa: {e}") from e
    return _tarkista(lat, lon)


# --- ETRS-TM35FIN ------------------------------------------------------------

def tm35fin_muotoon(lat, lon):
    e, n = _WGS84_TM35.transform(lon, lat)
    return f"N {n:.0f}, E {e:.0f}"


def tm35fin_pisteeksi(n, e):
    lon, lat = _TM35_WGS84.transform(e, n)
    return _tarkista(lat, lon)


# --- Maidenhead -------------------------------------------------------------

def lokaattoriksi(lat, lon, merkkeja=6):
    lon += 180
    lat += 90
    tulos = chr(ord("A") + int(lon // 20)) + chr(ord("A") + int(lat // 10))
    lon %= 20
    lat %= 10
    tulos += str(int(lon // 2)) + str(int(lat // 1))
    if merkkeja >= 6:
        lon %= 2
        lat %= 1
        tulos += chr(ord("a") + int(lon * 12)) + chr(ord("a") + int(lat * 24))
    if merkkeja >= 8:
        lon = (lon * 12) % 1
        lat = (lat * 24) % 1
        tulos += str(int(lon * 10)) + str(int(lat * 10))
    return tulos


_LOKAATTORI_RE = re.compile(r"^[A-R]{2}[0-9]{2}([A-X]{2}([0-9]{2})?)?$", re.I)


def onko_lokaattori(teksti):
    return bool(_LOKAATTORI_RE.match(teksti.strip()))


def lokaattori_pisteeksi(teksti):
    """Palauttaa lokaattoriruudun keskipisteen."""
    t = teksti.strip()
    if not onko_lokaattori(t):
        raise KoordinaattiVirhe("Maidenhead-lokaattori ei kelpaa.")
    t = t[:2].upper() + t[2:4] + t[4:6].lower() + t[6:]
    lon = (ord(t[0]) - ord("A")) * 20 - 180
    lat = (ord(t[1]) - ord("A")) * 10 - 90
    lon += int(t[2]) * 2
    lat += int(t[3])
    leveys_lon, leveys_lat = 2.0, 1.0
    if len(t) >= 6:
        leveys_lon, leveys_lat = 2 / 24, 1 / 24
        lon += (ord(t[4]) - ord("a")) * leveys_lon
        lat += (ord(t[5]) - ord("a")) * leveys_lat
    if len(t) >= 8:
        leveys_lon, leveys_lat = leveys_lon / 10, leveys_lat / 10
        lon += int(t[6]) * leveys_lon
        lat += int(t[7]) * leveys_lat
    return _tarkista(lat + leveys_lat / 2, lon + leveys_lon / 2)


# --- Yleinen jäsennys ---------------------------------------------------------

_DMS_RE = re.compile(
    r"(\d+(?:[.,]\d+)?)\s*[°d ]\s*(?:(\d+(?:[.,]\d+)?)\s*['′m ]\s*)?(?:(\d+(?:[.,]\d+)?)\s*[\"″s]?\s*)?([NSEWPIÄLO])",
    re.I,
)


def _luku(s):
    return float(s.replace(",", "."))


def jasenna(teksti):
    """Tunnistaa koordinaatin muodon ja palauttaa Pisteen.

    Hyväksyy: MGRS ('35V LG 85700 72126'), Maidenhead ('KP20le'),
    WGS84 desimaaleina ('60.17, 24.94') tai asteina ja minuutteina ('60°10.2'N 24°56.4'E'),
    ETRS-TM35FIN ('N 6672000 E 385000' tai '6672000 385000').
    """
    t = (teksti or "").strip()
    if not t:
        raise KoordinaattiVirhe("Koordinaatti puuttuu.")

    if onko_lokaattori(t):
        return lokaattori_pisteeksi(t)
    if _MGRS_RE.match(t):
        return mgrs_pisteeksi(t)

    # Asteet-minuutit-sekunnit ilmansuunnin. GPS-laitteiden muoto "N65°00.600' E025°28.200'"
    # käännetään muotoon, jossa ilmansuunta on lopussa.
    if re.search(r"[°'′]", t) and re.match(r"^\s*[NSPEWIL]\s*\d", t, re.I):
        t = re.sub(r"([NSPEWIL])\s*([\d][^NSPEWIL]*)", lambda m: m.group(2).strip() + m.group(1) + " ", t, flags=re.I).strip()
    osat = _DMS_RE.findall(t)
    if len(osat) == 2:
        arvot = {}
        for aste, minuutti, sekunti, suunta in osat:
            arvo = _luku(aste) + (_luku(minuutti) / 60 if minuutti else 0) + (_luku(sekunti) / 3600 if sekunti else 0)
            s = suunta.upper()
            if s in ("S", "W", "L"):
                arvo = -arvo
            arvot["lat" if s in ("N", "S", "P") else "lon"] = arvo
        if len(arvot) == 2:
            return _tarkista(arvot["lat"], arvot["lon"])

    # TM35FIN nimetyin akselein
    m = re.match(r"^[NP]\s*[:=]?\s*(\d{7}(?:[.,]\d+)?)\s*[,;\s]\s*[EI]\s*[:=]?\s*(\d{5,6}(?:[.,]\d+)?)$", t, re.I)
    if m:
        return tm35fin_pisteeksi(_luku(m.group(1)), _luku(m.group(2)))

    luvut = re.findall(r"-?\d+(?:\.\d+)?", t.replace(",", " ").replace(";", " ")) if re.search(r"\d\.\d", t) else None
    if luvut is None:
        # Pilkku desimaalierottimena ("60,17 24,94") tai kokonaisluvut
        luvut = re.findall(r"-?\d+(?:,\d+)?", t)
        luvut = [l.replace(",", ".") for l in luvut]
    if len(luvut) == 2:
        a, b = float(luvut[0]), float(luvut[1])
        if abs(a) <= 90 and abs(b) <= 180:
            return _tarkista(a, b)
        if 6_000_000 <= a <= 8_000_000 and 0 <= b <= 1_000_000:
            return tm35fin_pisteeksi(a, b)
        if 6_000_000 <= b <= 8_000_000 and 0 <= a <= 1_000_000:
            return tm35fin_pisteeksi(b, a)
    raise KoordinaattiVirhe(
        "Koordinaatin muotoa ei tunnistettu. Käytä MGRS-, WGS84-, ETRS-TM35FIN- tai Maidenhead-muotoa."
    )


# --- Etäisyys ja suunta ----------------------------------------------------------

def etaisyys_km(a, b):
    lat1, lon1, lat2, lon2 = map(math.radians, (a.lat, a.lon, b.lat, b.lon))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * MAAN_SADE_KM * math.asin(math.sqrt(h))


def suunta_astetta(a, b):
    lat1, lon1, lat2, lon2 = map(math.radians, (a.lat, a.lon, b.lat, b.lon))
    y = math.sin(lon2 - lon1) * math.cos(lat2)
    x = math.cos(lat1) * math.sin(lat2) - math.sin(lat1) * math.cos(lat2) * math.cos(lon2 - lon1)
    return (math.degrees(math.atan2(y, x)) + 360) % 360
