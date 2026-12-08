"""Étape 8 — Planning -> plg_arg/plg_ress (PLAN §5.7, §8.8, cœur de l'import).

CORRECTION IMPORTANTE (découverte en vérifiant les compteurs avant de lancer, jamais exécutée
avec l'ancienne version) : `plgtiers` n'est PAS une table — c'est une VUE calculée
(plgtiers -> plgtiersall -> UNION de plgtiersfromfac/plgtiersfromplg), reconstruite à la volée
depuis `aff_plg_lfac` + `factures`/`lfacture` (côté facturé) et `stg_elv`/`plg_stg` (côté stage).
Impossible d'y insérer. Le vrai mécanisme de liaison élève<->créneau passe par `aff_plg_lfac`
(PK composite numlig+numfact+idplgarg+tiers, toutes colonnes NOT NULL) : il exige un numéro de
ligne de facture précis par (élève, créneau), alors que côté LogePlan
Lig_facture_contrat.id_produit_plannif_eleve (le lien direct) est quasi toujours à 0 (constaté
dans PLAN-IMPORT-GPLEARN.md §5.7) -> pas de correspondance fiable ligne-à-ligne sans heuristique
(produit+date+montant), non implémentée ici.

Portée de cette étape, revue à la baisse en conséquence : uniquement la création des créneaux
eux-mêmes (plg_arg) et de leur ressource (plg_ress) — pas le rattachement élève.
- moniteur_produit_plannif (596 691) -> 1 plg_arg collectif + plg_ress (moniteur) chacun.
- admin_produit_plannif (33 772) -> 1 plg_arg chacun (iduser=administratif), pas de plg_ress.
- Produits_plannif_eleve (1 475 528) : seules les lignes SANS lien vers un plg_arg collectif
  (id_mono_produit_plannif non résolu) donnent un plg_arg individuel + plg_ress ; les lignes
  déjà couvertes par un créneau collectif n'ajoutent rien (le rattachement élève reste à faire).

Différé (hors périmètre, cf. ci-dessus et rapport) : aff_plg_lfac (rattachement élève<->créneau),
produit_plannif (sessions -> stage, §5.3), abspres, ANNULATION_PLANNING, bilan/exam_bl.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lib import db, staging

ETAPE = "08_planning"
BATCH = 3000


def run():
    rpt = db.Report(ETAPE)
    tconn = db.target_conn()
    sconn = db.staging_conn()
    tcur = tconn.cursor()
    scur = sconn.cursor()
    anomalies = []

    scur.execute("SELECT id_moniteur, code_intervt FROM map_monos")
    mono_map = dict(scur.fetchall())
    scur.execute("SELECT id_administratif, iduser FROM map_administratifs")
    admin_map = dict(scur.fetchall())
    scur.execute("SELECT id_produit, code_gp3301 FROM map_produits")
    produit_map = dict(scur.fetchall())
    scur.execute("SELECT id_exam, idexam FROM map_examens")
    exam_map = dict(scur.fetchall())
    rpt.log(f"{len(mono_map)} monos, {len(admin_map)} admins, "
            f"{len(produit_map)} produits, {len(exam_map)} examens chargés")

    plgarg_insert = (
        "INSERT INTO plg_arg (date, hdeb, hfin, produit, qte, comment, iduser, idexam, nb_places) "
        "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)"
    )
    plgress_insert = "INSERT INTO plg_ress (idplgarg, ress) VALUES (%s,%s)"

    # ---------------------------------------------------- Pass 1 : moniteur_produit_plannif
    rpt.section("Pass 1 : moniteur_produit_plannif -> plg_arg + plg_ress")
    map_plgarg_mono = {}
    arg_batch, n_total = [], 0

    def flush_pass1():
        nonlocal arg_batch
        if not arg_batch:
            return
        tcur.executemany(plgarg_insert, [a[1] for a in arg_batch])
        first_id = tcur.lastrowid
        ress_rows = []
        for i, (id_pp, _vals, id_mono) in enumerate(arg_batch):
            idplgarg = first_id + i
            map_plgarg_mono[id_pp] = idplgarg
            if id_mono:
                ress_rows.append((idplgarg, id_mono))
        if ress_rows:
            tcur.executemany(plgress_insert, ress_rows)
        tconn.commit()
        arg_batch = []

    for row in db.read_csv("moniteur_produit_plannif"):
        n_total += 1
        # id_produit_planif est toujours à 0 dans l'export (vérifié) ; la clé que
        # Produits_plannif_eleve référence réellement est id_mono_produit_plannif.
        id_pp = db.parse_int(row["id_mono_produit_plannif"])
        id_exam = db.zero_to_none(row.get("id_exam"))
        arg_batch.append((
            id_pp,
            (
                db.parse_date4d(row.get("date_produit")),
                row.get("heure_deb") or None,
                row.get("heure_fin") or None,
                produit_map.get(db.parse_int(row.get("id_produit"))),
                db.parse_amount(row.get("qte")),
                db.clean_latin1(row.get("commentaire") or "")[:250],
                admin_map.get(db.parse_int(row.get("id_admin_planif"))),
                exam_map.get(db.parse_int(id_exam)) if id_exam else None,
                db.parse_int(row.get("Nb_place_collectif")),
            ),
            mono_map.get(db.parse_int(row.get("id_moniteur"))),
        ))
        if len(arg_batch) >= BATCH:
            flush_pass1()
    flush_pass1()
    rpt.log(f"{n_total} moniteur_produit_plannif lus, {len(map_plgarg_mono)} plg_arg collectifs créés")

    # ------------------------------------------------------- Pass 2 : admin_produit_plannif
    rpt.section("Pass 2 : admin_produit_plannif -> plg_arg (autonomes, sans plg_ress)")
    arg_batch, n_total, n_created = [], 0, 0

    def flush_pass2():
        nonlocal arg_batch, n_created
        if not arg_batch:
            return
        tcur.executemany(plgarg_insert, arg_batch)
        n_created += len(arg_batch)
        tconn.commit()
        arg_batch = []

    for row in db.read_csv("admin_produit_plannif"):
        n_total += 1
        id_exam = db.zero_to_none(row.get("id_exam"))
        arg_batch.append((
            db.parse_date4d(row.get("date_produit")),
            row.get("heure_deb") or None,
            row.get("heure_fin") or None,
            produit_map.get(db.parse_int(row.get("id_produit"))),
            db.parse_amount(row.get("qte")),
            db.clean_latin1(row.get("commentaire") or "")[:250],
            admin_map.get(db.parse_int(row.get("id_administratif"))) or admin_map.get(db.parse_int(row.get("id_admin_planif"))),
            exam_map.get(db.parse_int(id_exam)) if id_exam else None,
            db.parse_int(row.get("Nb_place_collectif")),
        ))
        if len(arg_batch) >= BATCH:
            flush_pass2()
    flush_pass2()
    rpt.log(f"{n_total} admin_produit_plannif lus, {n_created} plg_arg créés")

    # ---------------------------------------------------- Pass 3 : Produits_plannif_eleve
    rpt.section("Pass 3 : Produits_plannif_eleve -> plg_arg individuel (créneaux non déjà collectifs)")
    n_total = n_deja_collectif = n_individuel = 0
    new_arg_batch = []  # (vals, id_moniteur)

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
    rpt.log("IMPORTANT : aucun rattachement élève<->créneau posé à cette étape (aff_plg_lfac, cf. "
            "en-tête du script) — les créneaux existent (date/heure/moniteur/produit) mais sans "
            "la liste des élèves présents. Prochaine étape nécessaire avant toute vérification "
            "applicative du planning par élève.")

    staging.bulk_log_anomalies(ETAPE, anomalies)

    tcur.close()
    scur.close()
    tconn.close()
    sconn.close()
    return rpt.save()


if __name__ == "__main__":
    run()
