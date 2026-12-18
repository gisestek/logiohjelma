"""Karkea HF-etenemisarvio suunnittelun pohjaksi.

Tämä EI ole ennuste. Malli antaa ionosfäärin kriittisen taajuuden (foF2) tyypillisen vuorokausivaihtelun
pohjoisilla leveysasteilla vuodenajan ja auringon aktiivisuuden (SFI) mukaan. Arvot kannattaa korvata
mitatuilla, esimerkiksi Sodankylän ionosondin tiedoilla, ennen harjoitusta. Mitään ei haeta verkosta.

MUF tietylle etäisyydelle lasketaan sekanttilailla: MUF(d) = foF2 · sqrt(1 + (d / 2h)²), h = 300 km.
Käyttökelpoinen taajuus (FOT) on noin 85 % MUF:sta. NVIS-yhteydet (alle n. 400 km) toimivat foF2:n alapuolella.
"""
import math

KORKEUS_KM = 300

# (yöarvo, päivähuippu, puolileveys tunteina) SFI 120:lla, n. 65–70° N
KAUDET = {
    "talvi": (2.2, 5.0, 4.5),
    "kevat": (3.0, 7.0, 6.5),
    "kesa": (4.2, 6.2, 9.0),
    "syksy": (2.8, 6.5, 6.0),
}
KAUSI_VALINNAT = [("talvi", "talvi (marras–helmi)"), ("kevat", "kevät (maalis–huhti)"),
                  ("kesa", "kesä (touko–elo)"), ("syksy", "syksy (syys–loka)")]


def kausi_kuukaudesta(kk):
    return {12: "talvi", 1: "talvi", 2: "talvi", 11: "talvi", 3: "kevat", 4: "kevat",
            9: "syksy", 10: "syksy"}.get(kk, "kesa")


def fof2_arvio(kausi="talvi", sfi=120, pituusaste=26.0):
    """24 tuntiarvoa (UTC 00–23), MHz, yksi desimaali."""
    yo, paiva, leveys = KAUDET.get(kausi, KAUDET["talvi"])
    kerroin = max(0.6, min(1.5, 1 + 0.004 * (sfi - 120)))
    arvot = []
    for utc in range(24):
        paikallinen = (utc + 0.5 + pituusaste / 15) % 24
        etaisyys = min(abs(paikallinen - 13), 24 - abs(paikallinen - 13))
        muoto = math.cos(math.pi * etaisyys / (2 * leveys)) if etaisyys < leveys else 0.0
        arvot.append(round((yo + (paiva - yo) * muoto ** 1.5) * kerroin, 1))
    return arvot


def muf(fof2, etaisyys_km):
    return fof2 * math.sqrt(1 + (etaisyys_km / (2 * KORKEUS_KM)) ** 2)


def fot(fof2, etaisyys_km):
    return 0.85 * muf(fof2, etaisyys_km)
