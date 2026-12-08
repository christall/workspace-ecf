"""Étape 6 — Encaissement_contrat -> reglts (PLAN §5.6, §8.6).

Chaîne de résolution du type de règlement (absente du plan, reconstruite sur données) :
Encaissement_contrat.id_reglement_agence -> reglement_agence.id_reglement ->
Reglement.libelle_reglement -> xref_reglements (classeur 08-Reglements) -> reglts.type.

Hors périmètre de ce galop d'essai (différés, sans impact sur les montants) :
- lettrage factures<->reglts (encaissement_facture) : nécessite un code par tiers, pas
  juste id_encaissement (reglts.lettrage est char(2), pas assez large pour un id global) ;
- reglts.banque (nécessiterait une table de référence Banque supplémentaire) ;
- tierspar société (pas de tiers société importé dans ce galop d'essai).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lib import db, staging

ETAPE = "06_encaissements"


def run():
    rpt = db.Report(ETAPE)
    tconn = db.target_conn()
    sconn = db.staging_conn()
    tcur = tconn.cursor()
    scur = sconn.cursor()
    encodage_log = []
    anomalies = []

    scur.execute("SELECT id_eleve, code_tiers FROM map_eleves")
    eleve_map = dict(scur.fetchall())
    scur.execute("SELECT id_administratif, iduser FROM map_administratifs")
    admin_map = dict(scur.fetchall())
    scur.execute("SELECT id_reglement_lp, reglts_type FROM xref_reglements")
    reglement_type_map = dict(scur.fetchall())

    reglement_libelle = {r["Id_reglement"]: r["libelle_reglement"] for r in db.read_csv("Reglement")}
    reglement_agence_map = {r["id_reglement_agence"]: r["id_reglement"] for r in db.read_csv("reglement_agence")}
    rpt.log(f"{len(eleve_map)} élèves, {len(reglement_type_map)} types règlement, "
            f"{len(reglement_agence_map)} reglement_agence chargés")

    def resoudre_type(id_reglement_agence):
        id_reglement = reglement_agence_map.get((id_reglement_agence or "").strip())
        if id_reglement is None:
            return None, None
        t = reglement_type_map.get(db.parse_int(id_reglement))
        lib = reglement_libelle.get(id_reglement)
        return t, lib

    insert_sql = (
        "INSERT INTO reglts (dtreg, date, tierspar, tierspour, libelle, montant, type, daterem, iduser) "
        "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)"
    )
    batch, ids_batch, enc_to_numero = [], [], {}
    n_total = n_sans_tiers = n_sans_date = 0

    def flush():
        nonlocal batch, ids_batch
        if not batch:
            return
        tcur.executemany(insert_sql, batch)
        first_id = tcur.lastrowid
        for i, id_enc in enumerate(ids_batch):
            enc_to_numero[id_enc] = first_id + i
        tconn.commit()
        batch, ids_batch = [], []

    for row in db.read_csv("Encaissement_contrat"):
        n_total += 1
        id_enc = db.parse_int(row["id_encaissement_contrat"])
        id_eleve = db.parse_int(row.get("id_eleve"))
        tiers = eleve_map.get(id_eleve)
        if tiers is None:
            n_sans_tiers += 1
            anomalies.append(("Encaissement_contrat", str(id_enc), "eleve_non_resolu", str(id_eleve)))
            continue

        date_reglt = db.parse_date4d(row.get("date_reglement")) or db.parse_date4d(row.get("date_encaissement"))
        if date_reglt is None:
            n_sans_date += 1
            anomalies.append(("Encaissement_contrat", str(id_enc), "date_reglement_invalide", ""))
            continue

        type_reglt, lib_reglt = resoudre_type(row.get("id_reglement_agence"))
        if type_reglt is None:
            anomalies.append(("Encaissement_contrat", str(id_enc), "type_reglement_non_resolu",
                               str(row.get("id_reglement_agence"))))

        ctx = ("Encaissement_contrat", str(id_enc))
        num_origine = (row.get("num_reglement") or "").strip()
        libelle = db.clean_latin1(f"{lib_reglt or '?'} [LP {num_origine}]", ctx, encodage_log)[:50]

        batch.append((
            date_reglt, date_reglt, tiers, tiers,
            libelle,
            db.parse_amount(row.get("montant")),
            type_reglt,
            db.parse_date4d(row.get("date_remise_en_banque")),
            admin_map.get(db.parse_int(row.get("id_admin_modif"))),
        ))
        ids_batch.append(id_enc)
        if len(batch) >= 2000:
            flush()
    flush()
    rpt.log(f"{n_total} Encaissement_contrat lues, {len(enc_to_numero)} reglts créés, "
            f"{n_sans_tiers} sans tiers, {n_sans_date} sans date valide (ignorées)")

    scur.executemany("INSERT INTO map_reglts (id_encaissement_contrat, numero) VALUES (%s,%s)", list(enc_to_numero.items()))
    sconn.commit()

    staging.bulk_log_anomalies(ETAPE, anomalies)
    staging.bulk_log_encodage(ETAPE, "Encaissement_contrat", encodage_log)
    rpt.log(f"{len(anomalies)} anomalies, {len(encodage_log)} caractères translitérés")
    rpt.log("NB : lettrage factures<->reglts non posé (encaissement_facture non traité), "
            "reglts.banque non renseigné -> différés sans impact sur les montants (cf. en-tête du script)")

    tcur.close()
    scur.close()
    tconn.close()
    sconn.close()
    return rpt.save()


if __name__ == "__main__":
    run()
