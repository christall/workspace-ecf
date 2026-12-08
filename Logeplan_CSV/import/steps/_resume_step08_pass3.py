"""Reprise ponctuelle de l'étape 8 : pass 1/2 déjà correctement en base (630 463 lignes,
vérifié contigu 529639-1160101), seule pass 3 doit être (re)jouée avec la clé corrigée
(id_mono_produit_plannif). Reconstruit map_plgarg_mono par relecture du CSV dans le même
ordre que l'exécution d'origine (idplgarg = 529639 + index), sans retoucher pass 1/2.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lib import db, staging

ETAPE = "08_planning"
BATCH = 3000
PASS1_FIRST_IDPLGARG = 529639


def run():
    rpt = db.Report(ETAPE + "_resume_pass3")
    tconn = db.target_conn()
    sconn = db.staging_conn()
    tcur = tconn.cursor()
    scur = sconn.cursor()

    scur.execute("SELECT id_moniteur, code_intervt FROM map_monos")
    mono_map = dict(scur.fetchall())
    scur.execute("SELECT id_administratif, iduser FROM map_administratifs")
    admin_map = dict(scur.fetchall())
    scur.execute("SELECT id_produit, code_gp3301 FROM map_produits")
    produit_map = dict(scur.fetchall())
    scur.execute("SELECT id_exam, idexam FROM map_examens")
    exam_map = dict(scur.fetchall())

    rpt.section("Reconstruction map_plgarg_mono (pass 1 déjà en base)")
    map_plgarg_mono = {}
    for i, row in enumerate(db.read_csv("moniteur_produit_plannif")):
        id_pp = db.parse_int(row["id_mono_produit_plannif"])
        if id_pp is not None:
            map_plgarg_mono[id_pp] = PASS1_FIRST_IDPLGARG + i
    rpt.log(f"{len(map_plgarg_mono)} clés reconstruites")

    tcur.execute("SELECT COUNT(*) FROM plg_arg WHERE idplgarg=%s", (PASS1_FIRST_IDPLGARG,))
    assert tcur.fetchone()[0] == 1, "ancre pass1 introuvable, reconstruction annulée par sécurité"
    tcur.execute("SELECT COUNT(*) FROM plg_arg WHERE idplgarg=%s",
                 (PASS1_FIRST_IDPLGARG + len(map_plgarg_mono) - 1,))
    assert tcur.fetchone()[0] == 1, "dernière ancre pass1 introuvable, reconstruction annulée par sécurité"
    rpt.log("ancres de plage pass1 vérifiées en base (début/fin) -> map jugée fiable")

    plgarg_insert = (
        "INSERT INTO plg_arg (date, hdeb, hfin, produit, qte, comment, iduser, idexam, nb_places) "
        "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)"
    )
    plgress_insert = "INSERT INTO plg_ress (idplgarg, ress) VALUES (%s,%s)"

    rpt.section("Pass 3 (corrigée) : Produits_plannif_eleve -> plg_arg individuel")
    n_total = n_deja_collectif = n_individuel = 0
    new_arg_batch = []

    def flush_individuels():
        nonlocal new_arg_batch, n_individuel
        if not new_arg_batch:
            return
        tcur.executemany(plgarg_insert, [b[0] for b in new_arg_batch])
        first_id = tcur.lastrowid
        ress_rows = []
        for i, (_vals, id_mono) in enumerate(new_arg_batch):
            if id_mono:
                ress_rows.append((first_id + i, id_mono))
        if ress_rows:
            tcur.executemany(plgress_insert, ress_rows)
        tconn.commit()
        n_individuel += len(new_arg_batch)
        new_arg_batch = []

    for row in db.read_csv("Produits_plannif_eleve"):
        n_total += 1
        if n_total % 300000 == 0:
            rpt.log(f"  ... {n_total} lignes traitées (déjà collectif={n_deja_collectif}, individuel={n_individuel})")

        id_mono_pp = db.parse_int(row.get("id_mono_produit_plannif"))
        if id_mono_pp and id_mono_pp in map_plgarg_mono:
            n_deja_collectif += 1
            continue

        id_exam = db.zero_to_none(row.get("id_exam"))
        vals = (
            db.parse_date4d(row.get("date_planif")),
            row.get("heure_deb") or None,
            row.get("heure_fin") or None,
            produit_map.get(db.parse_int(row.get("id_produit"))),
            db.parse_amount(row.get("qte_fact")),
            db.clean_latin1(row.get("commentaire") or "")[:250],
            admin_map.get(db.parse_int(row.get("id_hotesse_planif"))),
            exam_map.get(db.parse_int(id_exam)) if id_exam else None,
            1,
        )
        new_arg_batch.append((vals, mono_map.get(db.parse_int(row.get("id_moniteur")))))
        if len(new_arg_batch) >= BATCH:
            flush_individuels()
    flush_individuels()
    rpt.log(f"{n_total} Produits_plannif_eleve lues : {n_deja_collectif} déjà couvertes par un créneau "
            f"collectif (pass 1), {n_individuel} plg_arg individuels créés")
    rpt.log("IMPORTANT : aucun rattachement élève<->créneau posé (aff_plg_lfac) — cf. step08_planning.py en-tête")

    tcur.close()
    scur.close()
    tconn.close()
    sconn.close()
    return rpt.save()


if __name__ == "__main__":
    run()
