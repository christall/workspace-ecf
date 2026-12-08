"""Étape 1 — Référentiels (PLAN-IMPORT-GPLEARN.md §3, §8.1).

Agences : remplacement complet des 9 agences CSV (décision 7.1), réaffectation
3301 -> config.AGENCE_REAFFECTATION_3301 pour intervt/modeles/user/age_ress.
Produits : décision 7.3 — 105 réutilisés (mapping seul, catalogue gp3301 non
modifié), 49 créés.
Xrefs TVA / type_permis / règlements chargés en staging pour les étapes suivantes.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lib import config, db, staging, xlsx

ETAPE = "01_referentiels"

# famille_tva (Produits.csv) et id_tva (Encaissement_contrat.csv) partagent la
# même échelle (vérifié via famille_tva.csv, source primaire). Le classeur
# 06-TVA s'arrête à l'id 4 ; l'id 5 (20%, marqué defaut=1 dans famille_tva.csv)
# est le plus fréquent (52% des encaissements) et manquait -> complété ici avec
# le code gp3301 '200' (20%, présent dans la liste de codes existants).
FAMILLE_TVA_MAP = {"1": "000", "5": "200"}

# examens (8 types existants gp3301) ; seuls 6/154 produits portent un Type_exam
# non vide dans Produits.csv -> mapping par libellé, vérifié ligne à ligne.
TYPEXAM_MAP = {"CODE": 1, "PLATEAU": 2, "CIRCULATION A": 3, "CIRCULATION B": 3}


def run():
    rpt = db.Report(ETAPE)
    tconn = db.target_conn()
    sconn = db.staging_conn()
    tcur = tconn.cursor()
    scur = sconn.cursor()
    encodage_log = []
    anomalies = []

    # ------------------------------------------------------------------ Agences
    rpt.section("Agences")
    ag_rows = xlsx.read_sheet("01-Agences")
    scur.executemany(
        "INSERT INTO xref_agences (id_agence_lp, code_gp3301, nom, nom_public, siret, agrement, "
        "adresse, cp, ville, tel, iban, fermee_le, remarque) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
        [(int(r["id_agence LP"]), r["code gp3301"], r["nom"], r["nom_public"], r["siret"], r["agrément"],
          r["adresse"], r["CP"], r["ville"], r["tel"], r["IBAN"], r["fermée le"], r["remarque"]) for r in ag_rows],
    )
    sconn.commit()
    rpt.log(f"{len(ag_rows)} agences chargées dans staging.xref_agences")

    agences_csv = {}
    for r in db.read_csv("Agences"):
        agences_csv[int(r["id_agence"])] = r

    tcur.execute("SELECT code FROM agences")
    anciennes = [r[0] for r in tcur.fetchall()]
    rpt.log(f"agences existantes avant purge : {anciennes}")

    insert_rows = []
    for r in ag_rows:
        code = r["code gp3301"]
        id_lp = int(r["id_agence LP"])
        src = agences_csv.get(id_lp, {})
        ctx = ("agences", code)
        insert_rows.append((
            code,
            db.clean_latin1(r["nom"], ctx, encodage_log),
            db.clean_latin1(src.get("nom_responsable"), ctx, encodage_log),
            db.clean_latin1(r["tel"] or src.get("tel"), ctx, encodage_log),
            db.clean_latin1(src.get("fax"), ctx, encodage_log),
            db.clean_latin1(r["adresse"], ctx, encodage_log),
            r["CP"],
            db.clean_latin1(r["ville"], ctx, encodage_log),
            r["siret"],
            r["agrément"],
            r["IBAN"],
            db.clean_latin1(src.get("email"), ctx, encodage_log),
        ))

    tcur.execute("DELETE FROM agences")
    tcur.executemany(
        "INSERT INTO agences (code, nom, respons, tel, fax, adr1, codep, ville, siret, agrem, cptbq_iban, email, comptable) "
        "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,1)",
        insert_rows,
    )
    tconn.commit()
    rpt.log(f"{len(insert_rows)} agences insérées (remplacement complet des {len(anciennes)} précédente(s))")
    rpt.log("NB : pas de colonne date_fin_activite/desactive dans gp3301.agences -> "
            "statut fermé/actif des 3 agences fermées (Mérignac/Talence/Pessac/Blanquefort/Carbon Blanc/CESR) non reporté, à confirmer avec Christophe")
    staging.bulk_log_encodage(ETAPE, "Agences", encodage_log)

    cible = config.AGENCE_REAFFECTATION_3301
    for table, col in [("intervt", "agence_def"), ("modeles", "agence"), ("user", "agence"), ("age_ress", "agence")]:
        tcur.execute(f"UPDATE {table} SET {col}=%s WHERE {col}='3301'", (cible,))
        rpt.log(f"{table}.{col} : {tcur.rowcount} ligne(s) réaffectée(s) 3301 -> {cible} (proposition PLAN §3.1, à confirmer)")
    tconn.commit()

    # ----------------------------------------------------------------- Produits
    rpt.section("Produits")
    prod_rows = xlsx.read_sheet("02-Produits")
    scur.executemany(
        "INSERT INTO xref_produits (id_produit_lp, code_lp, libelle_lp, type_lp, decision, code_gp3301, "
        "libelle_gp3301, commentaire) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
        [(int(r["id LP"]), r["code LP"], r["libellé LP"], r["type LP"], r["décision"], r["code gp3301"],
          r["libellé gp3301 (si réutilisé)"], r["commentaire"]) for r in prod_rows],
    )
    sconn.commit()
    rpt.log(f"{len(prod_rows)} produits chargés dans staging.xref_produits")

    produits_csv = {int(r["id_produit"]): r for r in db.read_csv("Produits")}

    tcur.execute("SELECT code FROM produits")
    existants = {r[0] for r in tcur.fetchall()}

    map_rows = []
    create_rows = []
    created_codes = set()
    n_reuse = n_create = n_skip_exists = 0
    for r in prod_rows:
        id_lp = int(r["id LP"])
        code = r["code gp3301"]
        decision = (r["décision"] or "").upper()
        map_rows.append((id_lp, code))
        if decision.startswith("RÉUT") or decision.startswith("REUT"):
            if code not in existants:
                anomalies.append(("Produits", str(id_lp), "produit_reutilise_absent",
                                   f"code {code} proposé en réutilisation mais absent de gp3301.produits"))
            n_reuse += 1
            continue
        if decision.startswith("CRÉ") or decision.startswith("CRE"):
            if code in created_codes:
                anomalies.append(("Produits", str(id_lp), "code_cree_mutualise",
                                   f"code {code} déjà créé par un autre produit LP de ce lot (mapping conservé)"))
                n_skip_exists += 1
                continue
            if code in existants:
                n_skip_exists += 1
                continue
            created_codes.add(code)
            src = produits_csv.get(id_lp, {})
            famille_tva = (src.get("famille_tva") or "").strip()
            ctva = FAMILLE_TVA_MAP.get(famille_tva)
            if famille_tva and ctva is None:
                anomalies.append(("Produits", str(id_lp), "famille_tva_non_mappee", famille_tva))
            type_exam = (src.get("Type_exam") or "").strip().upper()
            typexam = TYPEXAM_MAP.get(type_exam)
            nom = r.get("libellé gp3301 (si réutilisé)") or r["libellé LP"] or code
            create_rows.append((
                code,
                db.clean_latin1(nom, ("Produits", str(id_lp)), encodage_log)[:50],
                db.parse_amount(src.get("duree_produit")),
                db.parse_int(src.get("capacite_eleve")),
                ctva,
                typexam,
            ))
            n_create += 1
            continue
        anomalies.append(("Produits", str(id_lp), "decision_non_reconnue", repr(r["décision"])))

    if create_rows:
        tcur.executemany(
            "INSERT INTO produits (code, nom, duree, capacite, ctva, typexam) VALUES (%s,%s,%s,%s,%s,%s)",
            create_rows,
        )
        tconn.commit()
    scur.executemany("INSERT INTO map_produits (id_produit, code_gp3301) VALUES (%s,%s)", map_rows)
    sconn.commit()

    rpt.log(f"produits : {n_reuse} réutilisés (mapping seul, catalogue gp3301 non touché), "
            f"{n_create} créés, {n_skip_exists} déjà présents ignorés")
    rpt.log("NB : compta (Comptes_comptables_produits) non renseigné -> num_comptable est vide "
            "pour 100% des 154 produits LogePlan (vérifié) ; horsplg/horsacti laissés tels quels "
            "(aucune valeur 'IMPRODUCTIF' trouvée dans type_produit, contrairement au plan §3.2)")

    # ---------------------------------------------- Xrefs TVA / permis / règlements
    rpt.section("Xrefs TVA / type_permis / règlements (pour étapes 2, 5, 6)")
    tva_rows = xlsx.read_sheet("06-TVA")
    scur.executemany(
        "INSERT INTO xref_tva (id_tva_lp, code_gp3301, libelle) VALUES (%s,%s,%s)",
        [(r["id_tva LP"], r["code tva gp3301"], r["libellé"]) for r in tva_rows],
    )
    scur.execute(
        "INSERT INTO xref_tva (id_tva_lp, code_gp3301, libelle) VALUES "
        "('5','200','TVA 20% defaut - complete depuis famille_tva.csv, absent du classeur 06-TVA')"
    )
    sconn.commit()

    tp = xlsx.read_type_permis()
    scur.executemany(
        "INSERT INTO xref_type_permis (type_permis_lp, nb_contrats, idpermis, idfiliere, famille, commentaire) "
        "VALUES (%s,%s,%s,%s,%s,%s)",
        [(k, v["nb_contrats"], v["idpermis"], v["idfiliere"], v["famille"], v["commentaire"]) for k, v in tp.items()],
    )
    sconn.commit()
    rpt.log(f"{len(tva_rows) + 1} entrées xref_tva (dont id=5 complétée), {len(tp)} entrées xref_type_permis")

    reg_rows = xlsx.read_sheet("08-Reglements")
    scur.executemany(
        "INSERT INTO xref_reglements (id_reglement_lp, libelle_lp, reglts_type, commentaire) VALUES (%s,%s,%s,%s)",
        [(int(r["Id_reglement LP"]), r["libellé LP"], r["reglts.type"], r["commentaire"]) for r in reg_rows],
    )
    sconn.commit()
    rpt.log(f"{len(reg_rows)} entrées xref_reglements")

    staging.bulk_log_anomalies(ETAPE, anomalies)
    rpt.log(f"{len(anomalies)} anomalie(s) journalisée(s) dans staging.ctrl_anomalies")

    tcur.close()
    scur.close()
    tconn.close()
    sconn.close()
    return rpt.save()


if __name__ == "__main__":
    run()
