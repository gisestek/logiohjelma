"""ADIF (.adi) ja CSV: jäsennys, muunto lokikirjauksiksi ja vienti.

Omat kentät viedään APP_VIESTI_*-kenttinä, joita muut lokiohjelmat eivät tulkitse.
"""
import csv
import io
import re
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

from . import kaistat

ADIF_VERSIO = "3.1.5"
OHJELMA = "Yhteysloki"

_KENTTA_RE = re.compile(rb"<([A-Za-z0-9_]+):(\d+)(?::[A-Za-z])?>")
_EOH_RE = re.compile(rb"<eoh>", re.I)
_EOR_RE = re.compile(rb"<eor>", re.I)


class AdifVirhe(ValueError):
    pass


def _dekoodaa(arvo):
    try:
        return arvo.decode("utf-8")
    except UnicodeDecodeError:
        return arvo.decode("latin-1")


def _paattyy_oikein(data, kohta):
    """Arvon jälkeen pitää tulla seuraava kenttä, tyhjää tai tiedoston loppu."""
    loput = data[kohta: kohta + 64].lstrip()
    return not loput or loput.startswith(b"<")


def _arvon_pituus(data, alku, pituus):
    """Palauttaa arvon pituuden tavuina.

    ADIF-määrittely ei ole yksiselitteinen siitä, lasketaanko pituus tavuina vai merkkeinä,
    ja ohjelmat tekevät eri tavoin. Jos tavutulkinta ei pääty kentän rajalle, kokeillaan
    UTF-8-merkkeinä laskettua pituutta.
    """
    if _paattyy_oikein(data, alku + pituus):
        return pituus
    try:
        merkit = data[alku: alku + pituus * 4].decode("utf-8", errors="ignore")[:pituus]
    except Exception:
        return pituus
    tavuina = len(merkit.encode("utf-8"))
    if tavuina != pituus and _paattyy_oikein(data, alku + tavuina):
        return tavuina
    return pituus


def jasenna_adi(data: bytes):
    """Palauttaa listan tietueita (dict kenttä -> arvo, kentät isoilla kirjaimilla).

    Kentän pituus tulkitaan tavuina, mikä vastaa yleisimpien lokiohjelmien käytäntöä.
    """
    if not isinstance(data, bytes):
        data = data.encode("utf-8")
    alku = 0
    eoh = _EOH_RE.search(data)
    if eoh:
        alku = eoh.end()
    elif not data.lstrip().startswith(b"<"):
        raise AdifVirhe("Tiedostosta puuttuu ADIF-otsake (<EOH>).")

    tietueet, nykyinen = [], {}
    i = alku
    while True:
        m = _KENTTA_RE.search(data, i)
        eor = _EOR_RE.search(data, i)
        if eor and (not m or eor.start() < m.start()):
            if nykyinen:
                tietueet.append(nykyinen)
            nykyinen = {}
            i = eor.end()
            continue
        if not m:
            break
        nimi = m.group(1).decode("ascii").upper()
        pituus = _arvon_pituus(data, m.end(), int(m.group(2)))
        arvo = data[m.end(): m.end() + pituus]
        nykyinen[nimi] = _dekoodaa(arvo).strip()
        i = m.end() + pituus
    if nykyinen:
        tietueet.append(nykyinen)
    return tietueet


# CSV:ssä hyväksytään ADIF-kenttänimet sekä suomenkieliset vastineet.
CSV_ALIAKSET = {
    "AIKA": "_AIKA", "ALKU": "_AIKA", "AIKA_UTC": "_AIKA",
    "LOPPU": "_AIKA_LOPPU",
    "KUTSU": "CALL", "VASTA_KUTSU": "CALL", "VASTA-ASEMA": "CALL",
    "OMA_KUTSU": "STATION_CALLSIGN",
    "TAAJUUS": "FREQ", "TAAJUUS_MHZ": "FREQ",
    "KAISTA": "BAND",
    "LAHETELAJI": "MODE", "LÄHETELAJI": "MODE",
    "RST_LAHETETTY": "RST_SENT", "RST_VASTAANOTETTU": "RST_RCVD",
    "TEHO": "TX_PWR", "TEHO_W": "TX_PWR",
    "TULOS": "APP_VIESTI_TULOS",
    "KOMMENTTI": "COMMENT", "HUOMIOT": "NOTES",
    "LOKAATTORI": "GRIDSQUARE", "VASTA_LOKAATTORI": "GRIDSQUARE",
    "OPERAATTORI": "OPERATOR",
    "ETENEMINEN": "PROP_MODE",
    "VIESTI": "APP_VIESTI_VIESTI_ID", "VIESTI_TUNNISTE": "APP_VIESTI_VIESTI_ID",
}


def jasenna_csv(teksti: str):
    if teksti.startswith("\ufeff"):
        teksti = teksti[1:]
    try:
        murre = csv.Sniffer().sniff(teksti[:4096], delimiters=",;\t")
    except csv.Error:
        murre = csv.excel
    lukija = csv.DictReader(io.StringIO(teksti), dialect=murre)
    tietueet = []
    for rivi in lukija:
        tietue = {}
        for avain, arvo in rivi.items():
            if not avain or arvo is None:
                continue
            k = avain.strip().upper().replace(" ", "_")
            tietue[CSV_ALIAKSET.get(k, k)] = arvo.strip()
        if any(tietue.values()):
            tietueet.append(tietue)
    return tietueet


def _aika(pvm, klo):
    pvm = (pvm or "").strip()
    klo = (klo or "").strip().replace(":", "")
    if not pvm:
        return None
    klo = (klo + "000000")[:6] if klo else "000000"
    return datetime.strptime(pvm + klo, "%Y%m%d%H%M%S").replace(tzinfo=timezone.utc)


def _iso_aika(teksti):
    t = teksti.strip().replace("Z", "+00:00").replace(" ", "T", 1)
    dt = datetime.fromisoformat(t)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _desimaali(teksti):
    if not teksti:
        return None
    try:
        return Decimal(teksti.replace(",", ".").strip())
    except InvalidOperation:
        return None


TUNNETUT = {
    "QSO_DATE", "TIME_ON", "QSO_DATE_OFF", "TIME_OFF", "CALL", "STATION_CALLSIGN", "OPERATOR",
    "FREQ", "FREQ_RX", "BAND", "MODE", "SUBMODE", "RST_SENT", "RST_RCVD", "TX_PWR", "PROP_MODE",
    "GRIDSQUARE", "COMMENT", "NOTES", "QSO_COMPLETE", "MY_ANTENNA", "MY_RIG",
    "APP_VIESTI_TULOS", "APP_VIESTI_VIESTI_ID", "APP_VIESTI_VIESTI_PITUUS", "APP_VIESTI_KUITATTU",
    "_AIKA", "_AIKA_LOPPU",
}

_TULOKSET = {
    "ONNISTUI": "onnistui", "OK": "onnistui", "KYLLA": "onnistui", "KYLLÄ": "onnistui", "Y": "onnistui",
    "OSITTAIN": "osittain", "?": "osittain",
    "EI": "ei", "EI ONNISTUNUT": "ei", "N": "ei", "NIL": "ei", "FAIL": "ei",
}


def tietue_kirjaukseksi(t):
    """Muuntaa ADIF/CSV-tietueen kirjauksen kentiksi. Palauttaa (kentät, virheet)."""
    virheet = []
    kentat = {}
    try:
        if t.get("_AIKA"):
            alku = _iso_aika(t["_AIKA"])
        else:
            alku = _aika(t.get("QSO_DATE"), t.get("TIME_ON"))
        if alku is None:
            virheet.append("Aika puuttuu (QSO_DATE/TIME_ON).")
        kentat["aika_alku"] = alku
        if t.get("_AIKA_LOPPU"):
            kentat["aika_loppu"] = _iso_aika(t["_AIKA_LOPPU"])
        elif t.get("TIME_OFF"):
            kentat["aika_loppu"] = _aika(t.get("QSO_DATE_OFF") or t.get("QSO_DATE"), t.get("TIME_OFF"))
    except ValueError:
        virheet.append("Ajan muoto ei kelpaa.")

    kentat["vasta_kutsu"] = (t.get("CALL") or "").upper()
    if not kentat["vasta_kutsu"]:
        virheet.append("Vasta-aseman kutsu (CALL) puuttuu.")
    kentat["lahetelaji"] = (t.get("MODE") or "").upper()
    if not kentat["lahetelaji"]:
        virheet.append("Lähetelaji (MODE) puuttuu.")
    kentat["alilaji"] = (t.get("SUBMODE") or "").upper()

    taajuus = _desimaali(t.get("FREQ"))
    kentat["taajuus_mhz"] = taajuus
    kentat["taajuus_rx_mhz"] = _desimaali(t.get("FREQ_RX"))
    if taajuus is None:
        kaista = (t.get("BAND") or "").strip()
        if not kaista:
            virheet.append("Taajuus (FREQ) tai kaista (BAND) puuttuu.")
        kentat["kaista"] = kaistat.ADIF_KAISTANIMET.get(kaista.lower(), kaista)

    kentat["oma_kutsu"] = (t.get("STATION_CALLSIGN") or "").upper()
    kentat["operaattori"] = (t.get("OPERATOR") or "").upper()
    kentat["rst_lahetetty"] = t.get("RST_SENT", "")
    kentat["rst_vastaanotettu"] = t.get("RST_RCVD", "")
    kentat["teho_w"] = _desimaali(t.get("TX_PWR"))
    kentat["eteneminen"] = (t.get("PROP_MODE") or "").upper()
    kentat["vasta_lokaattori"] = t.get("GRIDSQUARE", "")
    kentat["kommentti"] = t.get("COMMENT", "")[:255]
    kentat["huomiot"] = t.get("NOTES", "")
    kentat["antenni"] = t.get("MY_ANTENNA", "")[:100]
    kentat["radio"] = t.get("MY_RIG", "")[:100]
    kentat["viesti_tunniste"] = t.get("APP_VIESTI_VIESTI_ID", "")[:50]
    pituus = t.get("APP_VIESTI_VIESTI_PITUUS", "")
    kentat["viesti_pituus"] = int(pituus) if pituus.isdigit() else None
    kentat["kuitattu"] = t.get("APP_VIESTI_KUITATTU", "").upper() in ("Y", "1", "KYLLA", "KYLLÄ", "TRUE")

    tulos = t.get("APP_VIESTI_TULOS") or t.get("QSO_COMPLETE") or ""
    kentat["tulos"] = _TULOKSET.get(tulos.strip().upper(), "onnistui")
    if tulos and tulos.strip().upper() not in _TULOKSET:
        virheet.append(f"Tuntematon tulos '{tulos}', tulkittu onnistuneeksi.")

    kentat["adif_lisakentat"] = {k: v for k, v in t.items() if k not in TUNNETUT and v}
    return kentat, virheet


# --- Vienti ------------------------------------------------------------------

def _kentta(nimi, arvo):
    if arvo is None or arvo == "":
        return ""
    s = str(arvo)
    return f"<{nimi}:{len(s.encode('utf-8'))}>{s} "


def _taajuus(d):
    return format(d.normalize(), "f") if d is not None else None


def yhteys_adif(y):
    osat = [
        _kentta("QSO_DATE", y.aika_alku.strftime("%Y%m%d")),
        _kentta("TIME_ON", y.aika_alku.strftime("%H%M%S")),
    ]
    if y.aika_loppu:
        osat += [_kentta("QSO_DATE_OFF", y.aika_loppu.strftime("%Y%m%d")), _kentta("TIME_OFF", y.aika_loppu.strftime("%H%M%S"))]
    oma_lok = y.asema.sijainti.lokaattori if y.asema.piste else ""
    osat += [
        _kentta("STATION_CALLSIGN", y.oma_kutsu),
        _kentta("OPERATOR", y.operaattori),
        _kentta("MY_GRIDSQUARE", oma_lok),
        _kentta("CALL", y.vasta_kutsu),
        _kentta("GRIDSQUARE", y.vasta_lokaattori or (y.vasta_asema.sijainti.lokaattori if y.vasta_asema_id and y.vasta_asema.piste else "")),
        _kentta("FREQ", _taajuus(y.taajuus_mhz)),
        _kentta("FREQ_RX", _taajuus(y.taajuus_rx_mhz)),
        _kentta("BAND", y.kaista if kaistat.on_adif_kaista(y.kaista) else ""),
        _kentta("MODE", y.lahetelaji),
        _kentta("SUBMODE", y.alilaji),
        _kentta("RST_SENT", y.rst_lahetetty),
        _kentta("RST_RCVD", y.rst_vastaanotettu),
        _kentta("TX_PWR", _taajuus(y.teho_w)),
        _kentta("PROP_MODE", y.eteneminen),
        _kentta("MY_ANTENNA", y.antenni),
        _kentta("MY_RIG", y.radio),
        _kentta("QSO_COMPLETE", {"onnistui": "Y", "osittain": "?", "ei": "N"}[y.tulos]),
        _kentta("COMMENT", y.kommentti),
        _kentta("NOTES", y.huomiot),
        _kentta("APP_VIESTI_TULOS", y.tulos),
        _kentta("APP_VIESTI_ASEMA", y.asema.tunnus),
        _kentta("APP_VIESTI_VIESTI_ID", y.viesti_tunniste),
        _kentta("APP_VIESTI_VIESTI_PITUUS", y.viesti_pituus),
        _kentta("APP_VIESTI_KUITATTU", "Y" if y.kuitattu else ""),
        _kentta("APP_VIESTI_VAHVISTETTU", "Y" if y.pari_id else "N"),
    ]
    for k, v in (y.adif_lisakentat or {}).items():
        if re.fullmatch(r"[A-Z0-9_]+", k) and k not in TUNNETUT and not k.startswith("APP_VIESTI_"):
            osat.append(_kentta(k, v))
    return "".join(osat).rstrip() + " <EOR>\n"


def vie_adif(yhteydet):
    nyt = datetime.now(timezone.utc)
    otsake = (
        f"Yhteysloki ADIF-vienti {nyt:%Y-%m-%d %H:%MZ}\n"
        + _kentta("ADIF_VER", ADIF_VERSIO)
        + _kentta("PROGRAMID", OHJELMA)
        + _kentta("CREATED_TIMESTAMP", nyt.strftime("%Y%m%d %H%M%S"))
        + "<EOH>\n"
    )
    return otsake + "".join(yhteys_adif(y) for y in yhteydet)


CSV_SARAKKEET = [
    ("aika_utc", lambda y: y.aika_alku.strftime("%Y-%m-%dT%H:%M:%SZ")),
    ("loppu_utc", lambda y: y.aika_loppu.strftime("%Y-%m-%dT%H:%M:%SZ") if y.aika_loppu else ""),
    ("asema", lambda y: y.asema.tunnus),
    ("oma_kutsu", lambda y: y.oma_kutsu),
    ("operaattori", lambda y: y.operaattori),
    ("vasta_kutsu", lambda y: y.vasta_kutsu),
    ("vasta_asema", lambda y: y.vasta_asema.tunnus if y.vasta_asema_id else ""),
    ("taajuus_mhz", lambda y: _taajuus(y.taajuus_mhz) or ""),
    ("kaista", lambda y: y.kaista),
    ("lahetelaji", lambda y: y.lahetelaji),
    ("rst_lahetetty", lambda y: y.rst_lahetetty),
    ("rst_vastaanotettu", lambda y: y.rst_vastaanotettu),
    ("teho_w", lambda y: _taajuus(y.teho_w) or ""),
    ("eteneminen", lambda y: y.eteneminen),
    ("tulos", lambda y: y.tulos),
    ("tila", lambda y: y.tila),
    ("etaisyys_km", lambda y: y.etaisyys_km if y.etaisyys_km is not None else ""),
    ("suunta", lambda y: y.suunta if y.suunta is not None else ""),
    ("viesti_tunniste", lambda y: y.viesti_tunniste),
    ("kommentti", lambda y: y.kommentti),
    ("huomiot", lambda y: y.huomiot),
]


def vie_csv(yhteydet):
    puskuri = io.StringIO()
    kirjoittaja = csv.writer(puskuri, delimiter=";")
    kirjoittaja.writerow([n for n, _ in CSV_SARAKKEET])
    for y in yhteydet:
        kirjoittaja.writerow([f(y) for _, f in CSV_SARAKKEET])
    return "\ufeff" + puskuri.getvalue()
