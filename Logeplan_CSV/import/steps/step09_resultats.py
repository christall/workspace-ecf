"""Étape 9 — Résultats (PLAN §5.8, §5.7.6, décision 7.8, §8.9).

A) Produits_plannif_eleve.resultat_examen -> res_ex, sur les créneaux déjà posés (étape 8).
   Convention de codage (non documentée dans le plan, posée ici -> à confirmer) :
   1=Reussite, 2=Echec, 3=Absence, 4=Excuse (comparaison insensible à la casse).
B) antec_exam : SANS OBJET -- resultats_agence_exam n'a pas de colonne id_eleve (vérifié sur
   les 50 037 lignes), ce sont des agrégats agence x examen, aucun tiers à y accrocher.
C) test_code (34 753, décision 7.8) -> 1 plg_arg individuel (produit='TH', horsfact=1,
   idexam=6 'Tests code') + res_ex (resultat <- nb_fautes).
"""
import datetime as _dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lib import db, staging

ETAPE = "09_resultats"
# Bug trouvé le 07/12/2026 (même cause qu'étape 8c, cf PLAN §5.2bis(f)) : ces 3 constantes
# venaient du 1er essai, où une purge/relance partielle avait décalé l'AUTO_INCREMENT. Sur un
# rejeu propre, calculées dynamiquement dans run() (start_collectif/FIRST_INDIVIDUAL_IDPLGARG).

RESULTAT_MAP = {"reussite": 1, "echec": 2, "absence": 3, "excuse": 4}
IDEXAM_TESTCODE = 6


def _reconstruire_map_plgarg_mono(start_collectif):
    m = {}
    for i, row in enumerate(db.read_csv("moniteur_produit_plannif")):
        id_pp = db.parse_int(row["id_mono_produit_plannif"])
        if id_pp is not None:
            m[id_pp] = start_collectif + i
    return m


def run():
    rpt = db.Report(ETAPE)
    tconn = db.target_conn()
    sconn = db.staging_conn()
    tcur = tconn.cursor()
    scur = sconn.cursor()
    anomalies = []

    scur.execute("SELECT id_eleve, code_tiers FROM map_eleves")
    eleve_map = dict(scur.fetchall())
    scur.execute("SELECT id_produit, code_gp3301 FROM map_produits")
    produit_map = dict(scur.fetchall())

    rpt.section("Reconstruction map_plgarg_mono + ancre individuels")
    tcur.execute("SELECT MIN(idplgarg) FROM plg_arg")
    (start_collectif,) = tcur.fetchone()
    n_pass1 = sum(1 for _ in db.read_csv("moniteur_produit_plannif"))
    n_pass2 = sum(1 for _ in db.read_csv("admin_produit_plannif"))
    FIRST_INDIVIDUAL_IDPLGARG = start_collectif + n_pass1 + n_pass2
    map_plgarg_mono = _reconstruire_map_plgarg_mono(start_collectif)
    tcur.execute("SELECT COUNT(*) FROM plg_arg WHERE idplgarg=%s", (FIRST_INDIVIDUAL_IDPLGARG,))
    assert tcur.fetchone()[0] == 1, "ancre individuels introuvable, abandon par sécurité"
    rpt.log(f"start_collectif={start_collectif} -> FIRST_INDIVIDUAL_IDPLGARG={FIRST_INDIVIDUAL_IDPLGARG} ; "
            f"{len(map_plgarg_mono)} clés collectives reconstruites, ancre individuels vérifiée")

    tcur.execute("SELECT idplgarg FROM plg_arg WHERE date IS NULL")
    idplgarg_sans_date = {r[0] for r in tcur.fetchall()}

    # ---------------------------------------------------------------- A) res_ex
    rpt.section("A) Produits_plannif_eleve.resultat_examen -> res_ex")
    insert_sql = "INSERT IGNORE INTO res_ex (idplgarg, tiers, resultat) VALUES (%s,%s,%s)"
    batch = []
    n_total = n_ok = n_vide = n_non_mappe = n_sans_tiers = 0
    individual_counter = 0

    def flush():
        nonlocal batch
        if not batch:
            return
        tcur.executemany(insert_sql, batch)
        tconn.commit()
        batch = []

    for row in db.read_csv("Produits_plannif_eleve"):
        n_total += 1
        id_mono_pp = db.parse_int(row.get("id_mono_produit_plannif"))
        if id_mono_pp and id_mono_pp in map_plgarg_mono:
            idplgarg = map_plgarg_mono[id_mono_pp]
        else:
            idplgarg = FIRST_INDIVIDUAL_IDPLGARG + individual_counter
            individual_counter += 1

        res_src = (row.get("resultat_examen") or "").strip().lower()
        if not res_src:
            n_vide += 1
            continue
        resultat = RESULTAT_MAP.get(res_src)
        if resultat is None:
            n_non_mappe += 1
            anomalies.append(("Produits_plannif_eleve", row["id_produit_plannif_eleve"], "resultat_examen_non_mappe", res_src))
            continue
        if idplgarg in idplgarg_sans_date:
            continue
        tiers = eleve_map.get(db.parse_int(row.get("id_eleve")))
        if tiers is None:
            n_sans_tiers += 1
            continue

        batch.append((idplgarg, tiers, resultat))
        n_ok += 1
        if len(batch) >= 3000:
            flush()
    flush()
    tcur.execute("SELECT COUNT(*) FROM plg_arg WHERE idplgarg >= %s", (FIRST_INDIVIDUAL_IDPLGARG,))
    (n_individuels_reels,) = tcur.fetchone()
    assert individual_counter == n_individuels_reels, (
        f"compteur individuel {individual_counter} != réel {n_individuels_reels}"
    )
    rpt.log(f"{n_total} lues : {n_ok} res_ex créés, {n_vide} sans résultat, "
            f"{n_non_mappe} résultat non mappé, {n_sans_tiers} sans tiers")
    rpt.log("B) antec_exam : sans objet, resultats_agence_exam n'a pas de colonne id_eleve "
            "(agrégats agence x examen uniquement, vérifié sur les 50 037 lignes)")

    # ------------------------------------------------------- C) test_code
    rpt.section("C) test_code -> plg_arg individuel + res_ex")
    plgarg_insert = (
        "INSERT INTO plg_arg (date, hdeb, hfin, produit, qte, comment, idexam, horsfact, nb_places) "
        "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)"
    )
    arg_batch = []  # (vals, tiers, nb_fautes)
    n_total = n_ok = n_sans_tiers = 0

    def flush_testcode():
        nonlocal arg_batch, n_ok
        if not arg_batch:
            return
        tcur.executemany(plgarg_insert, [a[0] for a in arg_batch])
        first_id = tcur.lastrowid
        res_rows = []
        for i, (_vals, tiers, nb_fautes) in enumerate(arg_batch):
            res_rows.append((first_id + i, tiers, nb_fautes))
        tcur.executemany("INSERT IGNORE INTO res_ex (idplgarg, tiers, resultat) VALUES (%s,%s,%s)", res_rows)
        tconn.commit()
        n_ok += len(arg_batch)
        arg_batch = []

    produit_th = "TH" if "TH" in set(produit_map.values()) else None
    if produit_th is None:
        rpt.log("ALERTE : code produit 'TH' absent de gp3301.produits -> test_code ignoré")
    else:
        for row in db.read_csv("test_code"):
            n_total += 1
            tiers = eleve_map.get(db.parse_int(row.get("id_eleve")))
            if tiers is None:
                n_sans_tiers += 1
                continue
            date_test = db.parse_date4d(row.get("date_test"))
            if date_test is None:
                continue
            heure = (row.get("heure_test") or "00:00:00").strip()
            nb_quest = db.parse_int(row.get("nb_quest")) or 20
            try:
                h, m, s = (int(x) for x in heure.split(":"))
                deb = _dt.datetime(2000, 1, 1, h, m, s)
                fin = deb + _dt.timedelta(hours=nb_quest / 20)
                hfin = fin.strftime("%H:%M:%S")
            except ValueError:
                heure, hfin = None, None
            nb_fautes = db.parse_int(row.get("nb_fautes")) or 0
            comment = db.clean_latin1(f"{row.get('code_support') or ''} {row.get('code_serie') or ''}".strip())[:250]
            arg_batch.append((
                (date_test, heure, hfin, produit_th, 1, comment, IDEXAM_TESTCODE, 1, 1),
                tiers, nb_fautes,
            ))
            if len(arg_batch) >= 3000:
                flush_testcode()
        flush_testcode()
    rpt.log(f"{n_total} test_code lues, {n_ok} plg_arg+res_ex créés, {n_sans_tiers} sans tiers")
    rpt.log("NB : detail par thème (champ 'detail') non repris (hors périmètre de ce galop d'essai)")

    staging.bulk_log_anomalies(ETAPE, anomalies)

    tcur.close()
    scur.close()
    tconn.close()
    sconn.close()
    return rpt.save()


if __name__ == "__main__":
    run()
