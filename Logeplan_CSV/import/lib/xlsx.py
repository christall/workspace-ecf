from . import config

import openpyxl

_wb = None


def _workbook():
    global _wb
    if _wb is None:
        _wb = openpyxl.load_workbook(str(config.XLSX_CORRESPONDANCES), read_only=True, data_only=True)
    return _wb


def read_sheet(sheet_name):
    """Première ligne = en-têtes -> liste de dicts, lignes vides en fin de feuille ignorées."""
    ws = _workbook()[sheet_name]
    rows = ws.iter_rows(values_only=True)
    header = next(rows)
    out = []
    for r in rows:
        if all(v is None for v in r):
            continue
        out.append(dict(zip(header, r)))
    return out


def read_type_permis():
    """03/04/05-* sont la même table (groupes de 3 lignes : idpermis, idfiliere, famille).
    Renvoie {type_permis_lp: {nb_contrats, idpermis, idfiliere, famille, commentaire}}."""
    rows = read_sheet("03-Permis")
    out = {}
    i = 0
    while i < len(rows):
        g = rows[i:i + 3]
        if len(g) < 3:
            break
        key = g[0]["type_permis LP"]
        key = "" if key is None else str(key)
        out[key] = {
            "nb_contrats": g[0]["nb contrats"],
            "idpermis": int(g[0]["idpermis gp3301"]),
            "idfiliere": int(g[1]["idpermis gp3301"]),
            "famille": str(g[2]["idpermis gp3301"]),
            "commentaire": g[0]["commentaire"],
        }
        i += 3
    return out
