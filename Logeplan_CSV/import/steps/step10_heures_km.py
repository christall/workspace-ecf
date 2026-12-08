"""Étape 10 — Heures_moniteur -> heures_saisies ; km_aac -> trajets_geoloc_aac (PLAN §5.9/5.10).

heures_saisies.famille/activite (NOT NULL, pas de colonne source correspondante) : défauts
'00' (Hors activité, code réel vérifié dans gp3301.familles) / '0' — à affiner si besoin.
km_aac.duree_km vérifié en MINUTES (cohérence vitesse avec total_km sur les lignes non nulles).
"""
import datetime as _dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lib import db, staging

ETAPE = "10_heures_km"
FAMILLE_DEFAUT = "00"
ACTIVITE_DEFAUT = "0"

METEO_COL = {
    "soleil": "km_soleil", "nuageux": "km_nuage", "pluie": "km_pluie",
    "neige": "km_neige", "brouillard": "km_brume",
}


def run():
    rpt = db.Report(ETAPE)
    tconn = db.target_conn()
    sconn = db.staging_conn()
    tcur = tconn.cursor()
    scur = sconn.cursor()

    scur.execute("SELECT id_moniteur, code_intervt FROM map_monos")
    mono_map = dict(scur.fetchall())
    scur.execute("SELECT id_agence_lp, code_gp3301 FROM xref_agences")
    agence_map = {str(k): v for k, v in scur.fetchall()}
    scur.execute("SELECT id_eleve, code_tiers FROM map_eleves")
    eleve_map = dict(scur.fetchall())

    # ------------------------------------------------------- Heures_moniteur
    rpt.section("Heures_moniteur -> heures_saisies")
    insert_sql = (
        "INSERT IGNORE INTO heures_saisies (idress, date, agence, activite, famille, elem_paye, sec_calc) "
        "VALUES (%s,%s,%s,%s,%s,%s,%s)"
    )
    batch = []
    n_total = n_ok = n_sans_mono = n_sans_agence = n_semaine_invalide = 0

    def flush():
        nonlocal batch
        if not batch:
            return
        tcur.executemany(insert_sql, batch)
        tconn.commit()
        batch = []

    for row in db.read_csv("Heures_moniteur"):
        n_total += 1
        idress = mono_map.get(db.parse_int(row.get("id_moniteur")))
        if idress is None:
            n_sans_mono += 1
            continue
        agence = agence_map.get(db.zero_to_none(row.get("id_agence_heures")))
        if agence is None:
            n_sans_agence += 1
            continue
        annee = db.parse_int(row.get("annee"))
        semaine = db.parse_int(row.get("num_semaine"))
        try:
            lundi = _dt.date.fromisocalendar(annee, max(1, min(semaine, 53)), 1)
        except (ValueError, TypeError):
            n_semaine_invalide += 1
            continue

        heures_prod = db.parse_amount(row.get("heures_prod")) or 0
        heures_improd = db.parse_amount(row.get("heures_improd")) or 0
        if heures_prod:
            batch.append((idress, lundi, agence, ACTIVITE_DEFAUT, FAMILLE_DEFAUT, "hprod", int(heures_prod * 3600)))
        if heures_improd:
            batch.append((idress, lundi, agence, ACTIVITE_DEFAUT, FAMILLE_DEFAUT, "hadmin", int(heures_improd * 3600)))
        n_ok += 1
        if len(batch) >= 2000:
            flush()
    flush()
    rpt.log(f"{n_total} Heures_moniteur lues, {n_ok} semaines traitées, {n_sans_mono} sans moniteur, "
            f"{n_sans_agence} sans agence, {n_semaine_invalide} semaine invalide")

    # ------------------------------------------------------------------ km_aac
    rpt.section("km_aac -> trajets_geoloc_aac")
    insert_sql_km = (
        "INSERT IGNORE INTO trajets_geoloc_aac "
        "(idtiers, debut, fin, km_total, km_rn, km_ville, km_rd, km_ar, km_indeterminee, "
        "km_soleil, km_brume, km_nuage, km_pluie, km_neige, km_meteo_indet, kmjour, kmnuit, manuel) "
        "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)"
    )
    batch = []
    n_total = n_ok = n_sans_tiers = n_sans_date = 0

    def flush_km():
        nonlocal batch
        if not batch:
            return
        tcur.executemany(insert_sql_km, batch)
        tconn.commit()
        batch = []

    for row in db.read_csv("km_aac"):
        n_total += 1
        idtiers = eleve_map.get(db.parse_int(row.get("id_eleve")))
        if idtiers is None:
            n_sans_tiers += 1
            continue
        date_km = db.parse_date4d(row.get("date_km"))
        if date_km is None:
            n_sans_date += 1
            continue
        heure = (row.get("heure_km") or "00:00:00").strip() or "00:00:00"
        try:
            h, mi, s = (int(x) for x in heure.split(":"))
        except ValueError:
            h, mi, s = 0, 0, 0
        debut = _dt.datetime(date_km.year, date_km.month, date_km.day, h, mi, s)
        duree = db.parse_amount(row.get("duree_km")) or 0
        fin = debut + _dt.timedelta(minutes=duree)

        total = db.parse_amount(row.get("total_km"))
        type_km = (row.get("type_km") or "").strip().lower()
        kmjour = total if type_km == "jour" else (0 if type_km == "nuit" else None)
        kmnuit = total if type_km == "nuit" else (0 if type_km == "jour" else None)

        meteo_cols = {"km_soleil": None, "km_brume": None, "km_nuage": None, "km_pluie": None,
                      "km_neige": None, "km_meteo_indet": None}
        meteo = (row.get("meteo_km") or "").strip().lower()
        col = METEO_COL.get(meteo)
        if col:
            meteo_cols[col] = total
        else:
            meteo_cols["km_meteo_indet"] = total

        batch.append((
            idtiers, debut, fin,
            total,
            db.parse_amount(row.get("natio_km")),
            db.parse_amount(row.get("ville_km")),
            db.parse_amount(row.get("depart_km")),
            db.parse_amount(row.get("auto_km")),
            db.parse_amount(row.get("ind_km")),
            meteo_cols["km_soleil"], meteo_cols["km_brume"], meteo_cols["km_nuage"],
            meteo_cols["km_pluie"], meteo_cols["km_neige"], meteo_cols["km_meteo_indet"],
            kmjour, kmnuit, 0,
        ))
        n_ok += 1
        if len(batch) >= 3000:
            flush_km()
    flush_km()
    rpt.log(f"{n_total} km_aac lues, {n_ok} trajets créés, {n_sans_tiers} sans tiers, {n_sans_date} sans date")

    tcur.close()
    scur.close()
    tconn.close()
    sconn.close()
    return rpt.save()


if __name__ == "__main__":
    run()
