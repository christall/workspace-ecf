"""Étape 5 — Facture_contrat -> factures ; Lig_facture_contrat -> lfacture (PLAN §5.5, §8.5).

Renumérotation (décision 7.2) : numero auto-incrément gp3301, numéro LogePlan d'origine
conservé dans libelle (préfixe [LP ...]). Les avoirs ont déjà des montants négatifs dans
la source (vérifié) -> aucun retraitement de signe nécessaire.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lib import db, staging

ETAPE = "05_factures"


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
    scur.execute("SELECT id_agence_lp, code_gp3301 FROM xref_agences")
    agence_map = {str(k): v for k, v in scur.fetchall()}
    scur.execute("SELECT id_produit, code_gp3301 FROM map_produits")
    produit_map = dict(scur.fetchall())
    tcur.execute("SELECT code, ctva FROM produits")
    ctva_by_code = dict(tcur.fetchall())
    rpt.log(f"{len(eleve_map)} élèves, {len(admin_map)} admins, {len(agence_map)} agences, {len(produit_map)} produits")

    # Bug trouvé le 01/12/2026, corrigé à la main sur gp3301 mais jamais reporté dans ce
    # script (cf PLAN §5.2bis(f)/mémoire du chantier) : sans ctva, Tlfacture_bi/bu retombe sur
    # un taux par défaut de 20% pour recalculer montht -> faux sur ~32% des lignes. Renseigné
    # ici dès l'INSERT (113/113 produits de gp3301 déjà correctement taxés) pour éviter tout
    # correctif a posteriori.
    #
    # Tfactures_bi et Tlfacture_bi/bu bloquent aussi toute date <= hier (SIGNAL 'Facturation
    # clôturée') tant que options.autoriser_facturation_avant_date_jour='off' (son état de
    # repos) : nécessaire pour cette étape, comme pour les autres écritures historiques
    # (cf step08c_aff_plg_lfac.py). Levé en entrée, restauré en sortie.
    tcur.execute("UPDATE options SET valeur='on' WHERE cle='autoriser_facturation_avant_date_jour'")
    tconn.commit()

    rpt.section("Facture_contrat -> factures")
    insert_sql = (
        "INSERT INTO factures (date, tiersfact, tierscons, echeance, libelle, age_cpt, iduser, verrouillee) "
        "VALUES (%s,%s,%s,%s,%s,%s,%s,%s)"
    )
    batch, ids_batch, facture_to_numero = [], [], {}
    n_total = n_sans_tiers = 0

    def flush():
        nonlocal batch, ids_batch
        if not batch:
            return
        tcur.executemany(insert_sql, batch)
        first_id = tcur.lastrowid
        for i, id_fc in enumerate(ids_batch):
            facture_to_numero[id_fc] = first_id + i
        tconn.commit()
        batch, ids_batch = [], []

    for row in db.read_csv("Facture_contrat"):
        n_total += 1
        id_fc = db.parse_int(row["id_facture_contrat"])
        id_eleve = db.parse_int(row.get("id_eleve"))
        tiers = eleve_map.get(id_eleve)
        if tiers is None:
            n_sans_tiers += 1
            anomalies.append(("Facture_contrat", str(id_fc), "eleve_non_resolu", str(id_eleve)))
            continue
        date_facture = db.parse_date4d(row.get("date_facture"))
        if date_facture is None:
            # Tfactures_bi rejette NEW.date NULL (IFNULL(...,0) <= IFNULL(Vdatelim,0)) ;
            # 15/276232 lignes source sans date_facture valide -> ignorées plutôt qu'une date inventée
            anomalies.append(("Facture_contrat", str(id_fc), "date_facture_invalide", repr(row.get("date_facture"))))
            continue
        ctx = ("Facture_contrat", str(id_fc))
        num_origine = (row.get("num_facture_contrat") or "").strip()
        prefix = "[LP AVOIR " if row.get("avoir") == "1" else "[LP "
        libelle = db.clean_latin1(f"{prefix}{num_origine}]", ctx, encodage_log)[:50]
        batch.append((
            date_facture,
            tiers, tiers,
            db.parse_date4d(row.get("date_echeance")),
            libelle,
            agence_map.get(db.zero_to_none(row.get("id_agence"))),
            admin_map.get(db.parse_int(row.get("id_admin"))),
            1 if row.get("Verrouiller") == "1" else 0,
        ))
        ids_batch.append(id_fc)
        if len(batch) >= 2000:
            flush()
    flush()
    rpt.log(f"{n_total} Facture_contrat lues, {len(facture_to_numero)} factures créées, {n_sans_tiers} sans tiers (ignorées)")

    scur.executemany(
        "INSERT INTO map_factures (id_facture_contrat, numero) VALUES (%s,%s)",
        list(facture_to_numero.items()),
    )
    sconn.commit()

    rpt.section("Lig_facture_contrat -> lfacture")
    insert_sql_l = (
        "INSERT INTO lfacture (numfact, numlig, produit, qte, montht, montttc, ctva, libelle) "
        "VALUES (%s,%s,%s,%s,%s,%s,%s,%s)"
    )
    batch = []
    n_total = n_ok = n_sans_facture = n_sans_produit = 0
    numlig_par_facture = {}
    for row in db.read_csv("Lig_facture_contrat"):
        n_total += 1
        id_fc = db.parse_int(row["id_facture_contrat"])
        numfact = facture_to_numero.get(id_fc)
        if numfact is None:
            n_sans_facture += 1
            continue
        code_produit = produit_map.get(db.parse_int(row.get("id_produit")))
        if code_produit is None:
            n_sans_produit += 1
            anomalies.append(("Lig_facture_contrat", row["id_lig_facture_contrat"], "produit_non_resolu", str(row.get("id_produit"))))
            continue
        numlig = numlig_par_facture.get(numfact, 0) + 1
        numlig_par_facture[numfact] = numlig
        ctx = ("Lig_facture_contrat", row["id_lig_facture_contrat"])
        libelle_src = row.get("libelle_enregistre") or row.get("produit") or ""
        batch.append((
            numfact, numlig, code_produit,
            db.parse_amount(row.get("qte")),
            db.parse_amount(row.get("Montant_LigHT")),
            db.parse_amount(row.get("Montant_LigTTC")),
            ctva_by_code.get(code_produit),
            db.clean_latin1(libelle_src, ctx, encodage_log)[:50] or None,
        ))
        n_ok += 1
        if len(batch) >= 5000:
            tcur.executemany(insert_sql_l, batch)
            tconn.commit()
            batch = []
    if batch:
        tcur.executemany(insert_sql_l, batch)
        tconn.commit()
    tcur.execute("UPDATE options SET valeur='off' WHERE cle='autoriser_facturation_avant_date_jour'")
    tconn.commit()

    rpt.log(f"{n_total} lignes lues, {n_ok} lfacture créées, {n_sans_facture} sans facture résolue, {n_sans_produit} sans produit résolu")
    rpt.log("NB : ctva renseigné depuis produits.ctva dès l'INSERT (corrigé le 07/12/2026, cf PLAN "
            "§5.2bis(f) — évite le repli à 20% du trigger Tlfacture_bi/bu) ; tiersfact=tierscons=élève "
            "(societe_payeur non traité, pas de tiers société en périmètre de ce galop d'essai)")

    staging.bulk_log_anomalies(ETAPE, anomalies)
    staging.bulk_log_encodage(ETAPE, "Facture_contrat", encodage_log)
    rpt.log(f"{len(anomalies)} anomalies, {len(encodage_log)} caractères translitérés")

    tcur.close()
    scur.close()
    tconn.close()
    sconn.close()
    return rpt.save()


if __name__ == "__main__":
    run()
