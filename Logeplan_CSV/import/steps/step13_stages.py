"""Étape 13 — Planning_formation_base (sessions STAGE) -> stage/stg_elv/plg_stg (PLAN §5.3,
différé au 1er run, implémenté le 02/12/2026 sur demande explicite de Christophe).

Périmètre : seules les formations dont Formation_base.type_stage='CONDUITE' (10 formations
sur 132 — les autres, TRADI/MODULE, sont déjà couvertes par plg_arg via step08_planning.py).

Simplifications assumées, faute de source fiable (journalisées, pas de valeur inventée) :
- `stage.tarif`/`idmodele` laissés NULL : la tarification (modeles/lmodele/tarifs_apf) est
  différée (cf. PLAN "Différé, hors périmètre"), pas de prix fiable à reprendre ici.
- `stage.id_type_stage` laissé NULL : pas de mapping fiable entre type_stage (catalogue
  GPLearn par permis) et les 10 formations CONDUITE sans risque de classement erroné.
- 1 `plg_arg` par jour calendaire [date_deb, date_fin] (pas de détail horaire par jour dans
  la source) : hdeb/hfin laissés NULL plutôt qu'inventés, horsfact=1 (hors chaîne de
  facturation normale, la facturation des stages est elle-même hors périmètre).
- `jour_exclusion` (quasi toujours 0, 25 860/26 050) ignoré : pas de documentation fiable de
  son encodage, impact marginal.
"""
import sys
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lib import db, staging

ETAPE = "13_stages"
TYPE_STAGE_CSV = "CONDUITE"


def formations_conduite():
    ids = set()
    for row in db.read_csv("Formation_base"):
        if (row.get("type_stage") or "").strip() == TYPE_STAGE_CSV:
            ids.add(row["id_formation_base"])
    return ids


def run():
    rpt = db.Report(ETAPE)
    tconn = db.target_conn()
    sconn = db.staging_conn()
    tcur = tconn.cursor()
    scur = sconn.cursor()
    anomalies = []

    scur.execute(
        "CREATE TABLE IF NOT EXISTS map_stages ("
        "id_planning_base VARCHAR(20) PRIMARY KEY, idstage BIGINT NOT NULL)"
    )
    scur.execute("TRUNCATE map_stages")
    sconn.commit()

    scur.execute("SELECT id_eleve, code_tiers FROM map_eleves")
    eleve_map = dict(scur.fetchall())
    scur.execute("SELECT id_agence_lp, code_gp3301 FROM xref_agences")
    agence_map = {str(k): v for k, v in scur.fetchall()}
    scur.execute("SELECT id_administratif, iduser FROM map_administratifs")
    admin_map = dict(scur.fetchall())

    ids_conduite = formations_conduite()
    rpt.log(f"{len(ids_conduite)} formations CONDUITE (Formation_base.type_stage) : {sorted(ids_conduite)}")

    rpt.section("Planning_formation_base -> stage")
    # Bug trouvé le 07/12/2026 : avec des valeurs littérales (NULL,NULL,NULL,0) mélangées aux
    # %s, pymysql.executemany() ne réécrit pas l'INSERT en un seul VALUES (...),(...),... (sa
    # regex RE_INSERT_VALUES exige des %s purs) -> il retombe sur une boucle execute() ligne à
    # ligne, et lastrowid devient l'id de la DERNIÈRE ligne du lot, pas la première (first_id+i
    # ci-dessous devient faux pour tout le lot). D'où le besoin de passer tarif/idmodele/
    # id_type_stage/publie_ecommerce en paramètres %s (valeurs constantes mais placeholders
    # purs) plutôt qu'en littéral SQL. Cf PLAN-IMPORT-GPLEARN.md §5.2bis(f).
    insert_stage = (
        "INSERT INTO stage (nom, agence, debut, fin, iduser, tarif, idmodele, id_type_stage, publie_ecommerce) "
        "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)"
    )
    n_total = n_ok = n_sans_date = n_sans_agence = 0
    stage_batch, planbase_batch = [], []
    stage_jours = {}  # id_planning_base -> (debut, fin, capacite_eleve) pour l'expansion plg_arg

    def flush_stage():
        nonlocal stage_batch, planbase_batch
        if not stage_batch:
            return
        tcur.executemany(insert_stage, stage_batch)
        first_id = tcur.lastrowid
        rows = [(pb, first_id + i) for i, pb in enumerate(planbase_batch)]
        scur.executemany("INSERT INTO map_stages (id_planning_base, idstage) VALUES (%s,%s)", rows)
        sconn.commit()
        tconn.commit()
        stage_batch, planbase_batch = [], []

    for row in db.read_csv("Planning_formation_base"):
        if row["id_formation_base"] not in ids_conduite:
            continue
        n_total += 1
        id_pb = row["id_planning_base"]
        debut = db.parse_date4d(row.get("date_deb"))
        fin = db.parse_date4d(row.get("date_fin"))
        if debut is None or fin is None:
            n_sans_date += 1
            anomalies.append(("Planning_formation_base", id_pb, "date_deb_ou_fin_invalide", repr((row.get("date_deb"), row.get("date_fin")))))
            continue
        agence = agence_map.get(db.zero_to_none(row.get("id_agence")))
        if agence is None:
            n_sans_agence += 1
            anomalies.append(("Planning_formation_base", id_pb, "agence_non_resolue", str(row.get("id_agence"))))
            continue
        ctx = ("Planning_formation_base", id_pb)
        nom = db.clean_latin1(row.get("libelle") or "", ctx, [])[:50]
        admin = admin_map.get(db.parse_int(row.get("id_admin")))
        # Repli capacite_eleve_prevue si capacite_eleve est à 0 -- signalé par Christophe le
        # 08/12/2026 : 183 des 362 sessions à capacite_eleve=0 ont une capacite_eleve_prevue
        # non nulle et plausible (1-20). Les deux diffèrent dans 777/4180 cas où les deux sont
        # renseignées (18,6%) -- capacite_eleve reste la source primaire, prevue en repli
        # seulement, jamais l'inverse.
        capacite = db.parse_int(row.get("capacite_eleve")) or db.parse_int(row.get("capacite_eleve_prevue")) or 0
        stage_batch.append((nom, agence, debut, fin, admin, None, None, None, 0))
        planbase_batch.append(id_pb)
        stage_jours[id_pb] = (debut, fin, capacite, nom, admin)
        n_ok += 1
        if len(stage_batch) >= 1000:
            flush_stage()
    flush_stage()
    rpt.log(f"{n_total} sessions CONDUITE lues, {n_ok} stage créées, {n_sans_date} sans date valide, {n_sans_agence} sans agence résolue")

    rpt.section("Expansion jour par jour -> plg_arg + plg_stg")
    scur.execute("SELECT id_planning_base, idstage FROM map_stages")
    stage_map = dict(scur.fetchall())
    insert_plgarg = (
        "INSERT INTO plg_arg (date, comment, iduser, horsfact, nb_places) VALUES (%s,%s,%s,1,%s)"
    )
    n_jours = 0
    plgstg_rows = []
    for id_pb, (debut, fin, capacite, nom, admin) in stage_jours.items():
        idstage = stage_map.get(id_pb)
        if idstage is None:
            continue
        jour = debut
        batch_dates = []
        while jour <= fin:
            batch_dates.append(jour)
            jour += timedelta(days=1)
        for d in batch_dates:
            tcur.execute(insert_plgarg, (d, nom, admin, capacite or None))
            plgstg_rows.append((idstage, tcur.lastrowid))
            n_jours += 1
        if n_jours % 5000 < len(batch_dates):
            tconn.commit()
    tconn.commit()
    if plgstg_rows:
        tcur.executemany("INSERT INTO plg_stg (idstage, idplgarg) VALUES (%s,%s)", plgstg_rows)
        tconn.commit()
    rpt.log(f"{n_jours} plg_arg créés (1/jour calendaire), {len(plgstg_rows)} liens plg_stg")

    rpt.section("resa_form_plannif -> stg_elv")
    insert_stgelv = "INSERT IGNORE INTO stg_elv (idstage, tiers, idguser, base) VALUES (%s,%s,0,'')"
    n_total_r = n_ok_r = n_annulee = n_sans_eleve = n_hors_perimetre = 0
    batch = []
    for row in db.read_csv("resa_form_plannif"):
        id_pb = row["id_planning_base"]
        if id_pb not in stage_map:
            n_hors_perimetre += 1
            continue
        n_total_r += 1
        if row.get("annulee") == "1":
            n_annulee += 1
            continue
        tiers = eleve_map.get(db.parse_int(row.get("id_eleve")))
        if tiers is None:
            n_sans_eleve += 1
            anomalies.append(("resa_form_plannif", row["id_resa"], "eleve_non_resolu", str(row.get("id_eleve"))))
            continue
        batch.append((stage_map[id_pb], tiers))
        n_ok_r += 1
        if len(batch) >= 2000:
            tcur.executemany(insert_stgelv, batch)
            tconn.commit()
            batch = []
    if batch:
        tcur.executemany(insert_stgelv, batch)
        tconn.commit()
    rpt.log(f"{n_total_r} resa_form_plannif dans le périmètre CONDUITE ({n_hors_perimetre} hors périmètre TRADI/MODULE ignorées), "
            f"{n_annulee} annulées, {n_sans_eleve} sans élève résolu, {n_ok_r} tentées -> stg_elv (INSERT IGNORE, doublons éventuels dédupliqués par la clé)")

    staging.bulk_log_anomalies(ETAPE, anomalies)
    rpt.log(f"{len(anomalies)} anomalies")

    rpt.section("Vérification d'intégrité map_stages (garde contre le bug du 07/12/2026)")
    scur.execute("SELECT COUNT(*), COUNT(DISTINCT idstage) FROM map_stages")
    n_map, n_distinct = scur.fetchone()
    scur.execute("SELECT id_planning_base, idstage FROM map_stages")
    pairs = scur.fetchall()
    tcur.execute("SELECT idstage FROM stage WHERE ponctuel='0'")
    vrais_idstage = {r[0] for r in tcur.fetchall()}
    hors_plage = sum(1 for _pb, ist in pairs if ist not in vrais_idstage)
    rpt.log(f"map_stages : {n_map} lignes, {n_distinct} idstage distincts (collision si <{n_map}), "
            f"{hors_plage} idstage hors plage réelle (doit être 0 — sinon lastrowid a encore dérivé, "
            f"ne pas continuer vers plg_stg/stg_elv sans corriger)")

    tcur.close()
    scur.close()
    tconn.close()
    sconn.close()
    return rpt.save()


if __name__ == "__main__":
    run()
