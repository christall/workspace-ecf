"""Étape 4 — Devis_eleve -> devis ; produits_Devis_eleve -> ldevis (PLAN §5.12, §8.4)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lib import db, staging

ETAPE = "04_devis"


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
    scur.execute("SELECT id_produit, code_gp3301 FROM map_produits")
    produit_map = dict(scur.fetchall())
    scur.execute("SELECT id_tva_lp, code_gp3301 FROM xref_tva")
    tva_map = dict(scur.fetchall())
    rpt.log(f"{len(eleve_map)} élèves, {len(produit_map)} produits, {len(tva_map)} tva chargés depuis staging")

    rpt.section("Devis_eleve -> devis")
    insert_sql = "INSERT INTO devis (date, tiers, libelle) VALUES (%s,%s,%s)"
    batch, ids_batch, devis_to_numero = [], [], {}

    def flush():
        nonlocal batch, ids_batch
        if not batch:
            return
        tcur.executemany(insert_sql, batch)
        first_id = tcur.lastrowid
        for i, id_devis in enumerate(ids_batch):
            devis_to_numero[id_devis] = first_id + i
        tconn.commit()
        batch, ids_batch = [], []

    n_total = n_sans_tiers = 0
    for row in db.read_csv("Devis_eleve"):
        n_total += 1
        id_devis = db.parse_int(row["id_devis"])
        id_eleve = db.parse_int(row.get("id_eleve"))
        tiers = eleve_map.get(id_eleve)
        if tiers is None:
            n_sans_tiers += 1
            anomalies.append(("Devis_eleve", str(id_devis), "eleve_non_resolu", str(id_eleve)))
            continue
        ctx = ("Devis_eleve", str(id_devis))
        batch.append((
            db.parse_date4d(row.get("Date_devis")),
            tiers,
            db.clean_latin1(row.get("libelle_devis"), ctx, encodage_log),
        ))
        ids_batch.append(id_devis)
        if len(batch) >= 500:
            flush()
    flush()
    rpt.log(f"{n_total} devis lus, {len(devis_to_numero)} créés, {n_sans_tiers} sans tiers résolu (ignorés)")

    rpt.section("produits_Devis_eleve -> ldevis")
    insert_sql_l = "INSERT INTO ldevis (numdev, numlig, produit, qte, ctva, montht, montttc) VALUES (%s,%s,%s,%s,%s,%s,%s)"
    batch = []
    n_total = n_ok = n_sans_devis = n_sans_produit = 0
    numlig_par_devis = {}
    for row in db.read_csv("produits_Devis_eleve"):
        n_total += 1
        id_devis = db.parse_int(row["id_devis"])
        numdev = devis_to_numero.get(id_devis)
        if numdev is None:
            n_sans_devis += 1
            continue
        code_produit = produit_map.get(db.parse_int(row.get("id_produit")))
        if code_produit is None:
            n_sans_produit += 1
            anomalies.append(("produits_Devis_eleve", row["id_produit_devis_eleve"], "produit_non_resolu", str(row.get("id_produit"))))
            continue
        numlig = numlig_par_devis.get(numdev, 0) + 1
        numlig_par_devis[numdev] = numlig
        batch.append((
            numdev, numlig, code_produit,
            db.parse_amount(row.get("qte")),
            tva_map.get(db.zero_to_none(row.get("id_tva"))),
            db.parse_amount(row.get("montant_ligHT")),
            db.parse_amount(row.get("montant_ligTTC")),
        ))
        n_ok += 1
        if len(batch) >= 2000:
            tcur.executemany(insert_sql_l, batch)
            tconn.commit()
            batch = []
    if batch:
        tcur.executemany(insert_sql_l, batch)
        tconn.commit()
    rpt.log(f"{n_total} lignes lues, {n_ok} ldevis créées, {n_sans_devis} sans devis résolu, {n_sans_produit} sans produit résolu")

    staging.bulk_log_anomalies(ETAPE, anomalies)
    staging.bulk_log_encodage(ETAPE, "Devis_eleve", encodage_log)
    rpt.log(f"{len(anomalies)} anomalies, {len(encodage_log)} caractères translitérés")

    tcur.close()
    scur.close()
    tconn.close()
    sconn.close()
    return rpt.save()


if __name__ == "__main__":
    run()
