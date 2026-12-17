"""Taajuuden muunto kaistaksi (ADIF 3.1 Band -luettelo) ja lähetelajien ryhmittely."""
from decimal import Decimal

# (nimi, alaraja MHz, yläraja MHz)
ADIF_KAISTAT = [
    ("2190m", 0.1357, 0.1378),
    ("630m", 0.472, 0.479),
    ("560m", 0.501, 0.504),
    ("160m", 1.8, 2.0),
    ("80m", 3.5, 4.0),
    ("60m", 5.06, 5.45),
    ("40m", 7.0, 7.3),
    ("30m", 10.1, 10.15),
    ("20m", 14.0, 14.35),
    ("17m", 18.068, 18.168),
    ("15m", 21.0, 21.45),
    ("12m", 24.89, 24.99),
    ("10m", 28.0, 29.7),
    ("8m", 40.0, 45.0),
    ("6m", 50.0, 54.0),
    ("5m", 54.000001, 69.9),
    ("4m", 70.0, 71.0),
    ("2m", 144.0, 148.0),
    ("1.25m", 222.0, 225.0),
    ("70cm", 420.0, 450.0),
    ("33cm", 902.0, 928.0),
    ("23cm", 1240.0, 1300.0),
    ("13cm", 2300.0, 2450.0),
    ("9cm", 3300.0, 3500.0),
    ("6cm", 5650.0, 5925.0),
    ("3cm", 10000.0, 10500.0),
]
ADIF_KAISTANIMET = {nimi.lower(): nimi for nimi, _, _ in ADIF_KAISTAT}


def kaista(taajuus_mhz):
    """Palauttaa ADIF-kaistan nimen tai yleisen alueen (esim. 'HF muu') muille taajuuksille."""
    if taajuus_mhz is None:
        return ""
    f = float(taajuus_mhz)
    for nimi, ala, yla in ADIF_KAISTAT:
        if ala <= f <= yla:
            return nimi
    if f < 3:
        return "LF/MF muu"
    if f < 30:
        return "HF muu"
    if f < 300:
        return "VHF muu"
    if f < 3000:
        return "UHF muu"
    return "SHF muu"


def on_adif_kaista(nimi):
    return nimi.lower() in ADIF_KAISTANIMET


def kaistan_keskitaajuus(nimi):
    for k, ala, yla in ADIF_KAISTAT:
        if k.lower() == nimi.lower():
            return Decimal(str(ala))
    return None


_LAJIRYHMAT = {"USB": "SSB", "LSB": "SSB", "SSB": "SSB", "AM": "AM", "FM": "FM", "NFM": "FM", "CW": "CW"}


def lajiryhma(lahetelaji):
    l = (lahetelaji or "").upper().strip()
    return _LAJIRYHMAT.get(l, l)


YLEISET_LAHETELAJIT = [
    "SSB", "CW", "AM", "FM", "DIGITALVOICE", "RTTY", "PSK", "OLIVIA", "MFSK", "FT8", "JS8",
    "VARA HF", "ARDOP", "PACKET", "ALE", "DMR", "MUU",
]
