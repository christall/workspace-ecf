"""Étape 3 — Moniteur -> intervt/age_ress ; Administratifs -> user (PLAN §5.2, §8.3).

Décision 7.4 : les 4 users existants (ALLEON/COSTE/MAGNE/ABDALLAH CORNET) ne sont pas
modifiés -> détectés par nom et mappés directement sans doublon. Nouveaux users :
mot de passe commun chiffré via la fonction stockée Fencrypt (jamais en clair ici).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lib import config, db, staging

ETAPE = "03_personnel"

CIVILITE = {"Monsieur": "Monsieur", "Madame": "Madame"}
TYPE_MONITEUR = 1  # seule valeur présente sur les 17 intervt existants


def _load_agence_map(scur):
    scur.execute("SELECT id_agence_lp, code_gp3301 FROM xref_agences")
    return {str(r[0]): r[1] for r in scur.fetchall()}


def run():
    rpt = db.Report(ETAPE)
    tconn = db.target_conn()
    sconn = db.staging_conn()
    tcur = tconn.cursor()
    scur = sconn.cursor()
    encodage_log = []
    anomalies = []

    agence_map = _load_agence_map(scur)
    agence_defaut = agence_map.get("1")

    # ------------------------------------------------------------- Moniteur -> intervt
    rpt.section("Moniteur -> intervt")
    tcur.execute("SELECT MAX(code) FROM intervt")
    max_code_avant = tcur.fetchone()[0]

    insert_sql = (
        "INSERT INTO intervt (type, nom, prenom, civilite, agence_def, tel1, tel2, "
        "no_autorisation_enseigner, date_valid_autor_ens, desactive, observations) "
        "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)"
    )
    batch, ids_batch, mono_to_intervt = [], [], {}
    BATCH = 500

    def flush_mono():
        nonlocal batch, ids_batch
        if not batch:
            return
        tcur.executemany(insert_sql, batch)
        first_id = tcur.lastrowid
        for i, id_mono in enumerate(ids_batch):
            mono_to_intervt[id_mono] = first_id + i
        tconn.commit()
        batch, ids_batch = [], []

    n_total = 0
    for row in db.read_csv("Moniteur"):
        n_total += 1
        id_mono = db.parse_int(row["id_moniteur"])
        ctx = ("Moniteur", str(id_mono))
        agence_def = agence_map.get(db.zero_to_none(row.get("id_agence_defaut"))) or agence_defaut

        obs_parts = []
        if row.get("salarie_fictif") == "1":
            obs_parts.append("salarié fictif (LogePlan)")
        if row.get("non_present") == "1":
            obs_parts.append("non présent (LogePlan)")

        batch.append((
            TYPE_MONITEUR,
            db.clean_latin1(row.get("nom"), ctx, encodage_log),
            db.clean_latin1(row.get("prenom"), ctx, encodage_log),
            CIVILITE.get((row.get("genre") or "").strip()),
            agence_def,
            row.get("tel_perso") or None,
            row.get("gsm") or None,
            row.get("num_autorisation_enseigner") or None,
            db.parse_date4d(row.get("Date_autorisation")),
            1 if (row.get("date_sortie") or "").strip() else 0,
            "; ".join(obs_parts) or None,
        ))
        ids_batch.append(id_mono)
        if len(batch) >= BATCH:
            flush_mono()
    flush_mono()
    rpt.log(f"{n_total} moniteurs lus, {len(mono_to_intervt)} intervt créés (code > {max_code_avant})")

    scur.executemany("INSERT INTO map_monos (id_moniteur, code_intervt) VALUES (%s,%s)", list(mono_to_intervt.items()))
    sconn.commit()

    rpt.section("agence_moniteur -> age_ress")
    seen = set()
    age_ress_rows = []
    n_am = 0
    for row in db.read_csv("agence_moniteur"):
        n_am += 1
        id_mono = db.parse_int(row["id_moniteur"])
        code_intervt = mono_to_intervt.get(id_mono)
        code_agence = agence_map.get(db.zero_to_none(row.get("id_agence")))
        if code_intervt is None or code_agence is None:
            anomalies.append(("agence_moniteur", str(id_mono), "non_resolu", f"intervt={code_intervt} agence={code_agence}"))
            continue
        key = (code_agence, code_intervt)
        if key in seen:
            continue
        seen.add(key)
        age_ress_rows.append(key)
    tcur.executemany("INSERT INTO age_ress (agence, idress) VALUES (%s,%s)", age_ress_rows)
    tconn.commit()
    rpt.log(f"{n_am} lignes agence_moniteur lues, {len(age_ress_rows)} age_ress créées (dédupliquées, sans les dates)")

    # --------------------------------------------------- Administratifs -> user
    rpt.section("Administratifs -> user")
    tcur.execute("SELECT iduser, UPPER(TRIM(nom)), UPPER(TRIM(prenom)) FROM user")
    existants = {r[1]: (r[0], r[2] or "") for r in tcur.fetchall() if r[1]}
    rpt.log(f"users existants (non touchés, décision 7.4) : {existants}")

    # Bug trouvé le 07/12/2026 (même cause que step13_stages.py, cf PLAN §5.2bis(f)) :
    # Fencrypt(%s, LENGTH(%s), 1, 4) mélangé aux %s dans VALUES casse la regex bulk-insert de
    # pymysql -> lastrowid devenait l'id de la DERNIÈRE ligne du lot, pas la première (6/251
    # map_administratifs collisionnés sur le run du 01-02/12). Le mot de passe étant commun à
    # tous les nouveaux users (décision 7.4), on le chiffre une seule fois en amont et on
    # l'insère comme %s pur.
    tcur.execute("SELECT Fencrypt(%s, LENGTH(%s), 1, 4)", (config.NEW_USER_PWD, config.NEW_USER_PWD))
    (new_user_pwd_chiffre,) = tcur.fetchone()
    insert_sql_user = (
        "INSERT INTO user (nom, prenom, pwd, agence, desactive) VALUES (%s,%s,%s,%s,%s)"
    )
    batch, ids_batch, admin_to_user = [], [], {}

    def flush_user():
        nonlocal batch, ids_batch
        if not batch:
            return
        tcur.executemany(insert_sql_user, batch)
        first_id = tcur.lastrowid
        for i, id_admin in enumerate(ids_batch):
            admin_to_user[id_admin] = first_id + i
        tconn.commit()
        batch, ids_batch = [], []

    n_total = n_existing_matched = 0
    for row in db.read_csv("Administratifs"):
        n_total += 1
        id_admin = db.parse_int(row["id_administratif"])
        ctx = ("Administratifs", str(id_admin))
        nom = db.clean_latin1(row.get("nom"), ctx, encodage_log)
        nom_key = (nom or "").strip().upper()
        prenom_key = (row.get("prenom") or "").strip().upper()

        existing = existants.get(nom_key)
        # même nom ET premier prénom en commun (ex. 'ABDALLAH CORNET' a 2 personnes distinctes :
        # Cécile [existante] et Morgane [nouvelle] -> le nom seul collisionnait à tort)
        if existing and prenom_key.split()[:1] == existing[1].split()[:1]:
            admin_to_user[id_admin] = existing[0]
            n_existing_matched += 1
            continue

        agence = agence_map.get(db.zero_to_none(row.get("id_agence_defaut"))) or agence_defaut
        batch.append((
            nom,
            db.clean_latin1(row.get("prenom"), ctx, encodage_log),
            new_user_pwd_chiffre,
            agence,
            1 if (row.get("date_sortie") or "").strip() else 0,
        ))
        ids_batch.append(id_admin)
        if len(batch) >= BATCH:
            flush_user()
    flush_user()
    rpt.log(f"{n_total} administratifs lus, {n_existing_matched} déjà existants (mappés sans doublon), "
            f"{len(admin_to_user) - n_existing_matched} users créés avec mot de passe commun (non affiché)")

    scur.executemany("INSERT INTO map_administratifs (id_administratif, iduser) VALUES (%s,%s)", list(admin_to_user.items()))
    sconn.commit()

    scur.execute("SELECT COUNT(*), COUNT(DISTINCT iduser) FROM map_administratifs")
    n_map_adm, n_distinct_adm = scur.fetchone()
    rpt.log(f"map_administratifs : {n_map_adm} lignes, {n_distinct_adm} iduser distincts "
            f"(collision si <{n_map_adm} — garde contre le bug du 07/12/2026)")

    staging.bulk_log_anomalies(ETAPE, anomalies)
    staging.bulk_log_encodage(ETAPE, "Moniteur_Administratifs", encodage_log)
    rpt.log(f"{len(anomalies)} anomalies, {len(encodage_log)} caractères translitérés")
    rpt.log("NB : dts_user (droits) non alimenté pour les nouveaux comptes -> mapping à construire avec Christophe (PLAN §3.2)")

    tcur.close()
    scur.close()
    tconn.close()
    sconn.close()
    return rpt.save()


if __name__ == "__main__":
    run()
