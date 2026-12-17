"""Excel-taulukon (.xlsx) muunto selaimessa näytettävään muotoon. Tiedosto käsitellään omalla palvelimella."""
import datetime as dt

from openpyxl import load_workbook

MAX_RIVIT = 3000
MAX_SARAKKEET = 80


class ExcelVirhe(ValueError):
    pass


def _arvo(v, muoto=""):
    if v is None:
        return ""
    if isinstance(v, dt.datetime):
        if v.hour == v.minute == v.second == 0:
            return v.strftime("%Y-%m-%d")
        return v.strftime("%Y-%m-%d %H:%M")
    if isinstance(v, dt.date):
        return v.strftime("%Y-%m-%d")
    if isinstance(v, dt.time):
        return v.strftime("%H:%M")
    if isinstance(v, float):
        if "%" in (muoto or ""):
            return f"{v * 100:g} %"
        if v.is_integer():
            return str(int(v))
        return f"{v:.6g}".replace(".", ",") if abs(v) < 1e6 else str(v)
    return str(v)


def _vari(solu):
    try:
        tayte = solu.fill
        if tayte is not None and tayte.fill_type == "solid":
            rgb = tayte.fgColor.rgb
            if isinstance(rgb, str) and len(rgb) == 8 and rgb not in ("00000000", "FFFFFFFF"):
                return "#" + rgb[2:]
    except (AttributeError, TypeError):
        pass
    return ""


def lue(tiedosto):
    """Palauttaa listan välilehtiä: {"nimi", "rivit": [[{"t","cs","rs","b","bg"} | None, ...]]}."""
    try:
        kirja = load_workbook(tiedosto, data_only=True)
    except Exception as e:  # openpyxl heittää monenlaisia poikkeuksia viallisesta tiedostosta
        raise ExcelVirhe(f"Tiedostoa ei voitu lukea Excel-taulukkona: {e}") from e
    valilehdet = []
    for lehti in kirja.worksheets:
        if lehti.sheet_state != "visible":
            continue
        max_r = min(lehti.max_row or 0, MAX_RIVIT)
        max_c = min(lehti.max_column or 0, MAX_SARAKKEET)
        yhdistetyt, piilotetut = {}, set()
        for alue in lehti.merged_cells.ranges:
            yhdistetyt[(alue.min_row, alue.min_col)] = (alue.max_col - alue.min_col + 1, alue.max_row - alue.min_row + 1)
            for r in range(alue.min_row, alue.max_row + 1):
                for c in range(alue.min_col, alue.max_col + 1):
                    if (r, c) != (alue.min_row, alue.min_col):
                        piilotetut.add((r, c))
        rivit = []
        for r, rivi in enumerate(lehti.iter_rows(min_row=1, max_row=max_r, max_col=max_c), start=1):
            if lehti.row_dimensions[r].hidden:
                continue
            solut = []
            for c, solu in enumerate(rivi, start=1):
                if (r, c) in piilotetut:
                    solut.append(None)
                    continue
                tieto = {"t": _arvo(solu.value, solu.number_format)}
                if (r, c) in yhdistetyt:
                    cs, rs = yhdistetyt[(r, c)]
                    tieto["cs"], tieto["rs"] = cs, rs
                if solu.font is not None and solu.font.b:
                    tieto["b"] = True
                vari = _vari(solu)
                if vari:
                    tieto["bg"] = vari
                solut.append(tieto)
            rivit.append(solut)
        # Poistetaan tyhjät rivit lopusta ja tyhjät sarakkeet oikealta
        def tyhja(s):
            return s is None or (not s["t"] and not s.get("bg"))

        while rivit and all(tyhja(s) for s in rivit[-1]):
            rivit.pop()
        leveys = 0
        for rivi in rivit:
            for i, s in enumerate(rivi):
                if s is not None and (s["t"] or s.get("bg")):
                    leveys = max(leveys, i + s.get("cs", 1))
        rivit = [rivi[:leveys] for rivi in rivit]
        valilehdet.append({"nimi": lehti.title, "rivit": rivit, "katkaistu": (lehti.max_row or 0) > MAX_RIVIT})
    if not valilehdet:
        raise ExcelVirhe("Taulukossa ei ole näkyviä välilehtiä.")
    return valilehdet
