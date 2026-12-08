"""Étape 7 — examen -> examen (PLAN §5.8, §8.7, décision 7.6).

exam_idage = agence qui détient le plus d'unités dans exam_agence (décision 7.6).
Différé (hors périmètre de ce galop d'essai, volumétrie faible, pas d'impact financier) :
previ_exam / previ_exam_eleves (227/227/7842 lignes, enum typexam différent de examen.type_exam).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lib import db, staging

ETAPE = "07_examens"

TYPE_EXAM_MAP = {"CODE": "ETG", "CIRCULATION B": "B", "MOTO": "ALA"}


def _agence_majoritaire_par_exam():
    """id_exam -> id_agence avec le plus d'unités (exam_agence.nb_unites_agence)."""
    best = {}
    for row in db.read_csv("exam_agence"):
        id_exam = db.parse_int(row["id_exam"])
        nb = db.parse_int(row.get("nb_unites_agence")) or 0
        cur = best.get(id_exam)
        if cur is None or nb > cur[1]:
            best[id_exam] = (row.get("id_agence"), nb)
    return {k: v[0] for k, v in best.items()}


def run():
    rpt = db.Report(ETAPE)
    tconn = db.target_conn()
    sconn = db.staging_conn()
    tcur = tconn.cursor()
    scur = sconn.cursor()
    anomalies = []

    scur.execute("SELECT id_agence_lp, code_gp3301 FROM xref_agences")
    agence_map = {str(k): v for k, v in scur.fetchall()}

    rpt.section("exam_agence -> agence majoritaire par examen")
    agence_maj = _agence_majoritaire_par_exam()
    rpt.log(f"{len(agence_maj)} examens avec agence majoritaire déterminée")

    rpt.section("examen -> examen")
    insert_sql = (
        "INSERT INTO examen (date, hdeb, hfin, exam_idage, exam_cle, exam_num, unites, type_exam) "
        "VALUES (%s,%s,%s,%s,%s,%s,%s,%s)"
    )
    batch, ids_batch, exam_to_idexam = [], [], {}
    n_total = n_type_non_mappe = 0

    def flush():
        nonlocal batch, ids_batch
        if not batch:
            return
        tcur.executemany(insert_sql, batch)
        first_id = tcur.lastrowid
        for i, id_exam in enumerate(ids_batch):
            exam_to_idexam[id_exam] = first_id + i
        tconn.commit()
        batch, ids_batch = [], []

    for row in db.read_csv("examen"):
        n_total += 1
        id_exam = db.parse_int(row["id_exam"])
        type_exam_src = (row.get("type_exam") or "").strip().upper()
        type_exam = TYPE_EXAM_MAP.get(type_exam_src)
        if type_exam is None and type_exam_src:
            n_type_non_mappe += 1
            anomalies.append(("examen", str(id_exam), "type_exam_non_mappe", type_exam_src))

        id_agence_lp = agence_maj.get(id_exam)
        exam_idage = agence_map.get(id_agence_lp) if id_agence_lp else None

        batch.append((
            db.parse_date4d(row.get("date_exam")),
            row.get("heure_debut") or None,
            row.get("heure_fin") or None,
            exam_idage,
            db.parse_int(row.get("clef_bordereau")),
            db.parse_int(row.get("numero")),
            db.parse_int(row.get("nb_unites")),
            type_exam,
        ))
        ids_batch.append(id_exam)
        if len(batch) >= 2000:
            flush()
    flush()
    rpt.log(f"{n_total} examen lus, {len(exam_to_idexam)} créés, {n_type_non_mappe} type_exam non mappé")

    scur.executemany("INSERT INTO map_examens (id_exam, idexam) VALUES (%s,%s)", list(exam_to_idexam.items()))
    sconn.commit()

    staging.bulk_log_anomalies(ETAPE, anomalies)
    rpt.log(f"{len(anomalies)} anomalies")
    rpt.log("NB : previ_exam/previ_exam_eleves différés (hors périmètre de ce galop d'essai)")

    tcur.close()
    scur.close()
    tconn.close()
    sconn.close()
    return rpt.save()


if __name__ == "__main__":
    run()
