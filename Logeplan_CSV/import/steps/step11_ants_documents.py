"""Étape 11 — ANTS + documents (PLAN §5.11/5.14, décision 7.5, §8.11).

Demande_ants -> trs_ants (direct). gestion_document -> documents (métadonnées seules,
aucun fichier dans l'export, décision 7.5) + trs_docs_attaches (élève résolu via id_eleve,
à défaut via map_contrats). `contrats` (PK idtiers+iduser+tampon, iduser NOT NULL) non
alimentée : pas d'utilisateur signataire identifiable dans l'export -> hors périmètre.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lib import db

ETAPE = "11_ants_documents"


def run():
    rpt = db.Report(ETAPE)
    tconn = db.target_conn()
    sconn = db.staging_conn()
    tcur = tconn.cursor()
    scur = sconn.cursor()

    scur.execute("SELECT id_eleve, code_tiers FROM map_eleves")
    eleve_map = dict(scur.fetchall())
    scur.execute("SELECT id_agence_lp, code_gp3301 FROM xref_agences")
    agence_map = {str(k): v for k, v in scur.fetchall()}
    scur.execute("SELECT id_contrat, code_tiers FROM map_contrats WHERE code_tiers IS NOT NULL")
    contrat_tiers_map = dict(scur.fetchall())
    rpt.log(f"{len(eleve_map)} élèves, {len(agence_map)} agences, {len(contrat_tiers_map)} contrats->tiers chargés")

    # --------------------------------------------------------- Demande_ants -> trs_ants
    rpt.section("Demande_ants -> trs_ants")
    insert_sql = (
        "INSERT IGNORE INTO trs_ants (idtiers, iddemande, agence, motifDemande, numDemande, "
        "dateCreation, dateMaJ, statut) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)"
    )
    batch = []
    n_total = n_ok = n_sans_tiers = 0

    def flush():
        nonlocal batch
        if not batch:
            return
        tcur.executemany(insert_sql, batch)
        tconn.commit()
        batch = []

    for row in db.read_csv("Demande_ants"):
        n_total += 1
        idtiers = eleve_map.get(db.parse_int(row.get("id_eleve")))
        if idtiers is None:
            n_sans_tiers += 1
            continue
        ctx = ("Demande_ants", row["id_demande_ANTS"])
        date_creation = db.parse_date4d(row.get("Date_creation_ANTS")) or db.parse_date4d(row.get("Date_creation_logeplan"))
        batch.append((
            idtiers,
            db.parse_int(row["id_demande_ANTS"]),
            agence_map.get(db.zero_to_none(row.get("id_agence"))),
            db.clean_latin1(row.get("Motif_demande"), ctx)[:100] if row.get("Motif_demande") else None,
            row.get("Num_demande") or None,
            date_creation,
            db.parse_date4d(row.get("Date_derniere_modif_ANTS")),
            row.get("Statue_en_cours_ANTS") or None,
        ))
        n_ok += 1
        if len(batch) >= 2000:
            flush()
    flush()
    rpt.log(f"{n_total} Demande_ants lues, {n_ok} trs_ants créés, {n_sans_tiers} sans tiers")

    # --------------------------------------------- gestion_document -> documents
    rpt.section("gestion_document -> documents + trs_docs_attaches")
    doc_insert = "INSERT INTO documents (nom, description) VALUES (%s,%s)"
    attach_insert = "INSERT IGNORE INTO trs_docs_attaches (idtiers, iddoc, tampon, publier) VALUES (%s,%s,%s,%s)"
    doc_batch = []  # (vals, idtiers_or_None, date_creation)
    n_total = n_ok = n_sans_tiers = 0

    def flush_docs():
        nonlocal doc_batch, n_ok
        if not doc_batch:
            return
        tcur.executemany(doc_insert, [d[0] for d in doc_batch])
        first_id = tcur.lastrowid
        attach_rows = []
        for i, (_vals, idtiers, date_creation) in enumerate(doc_batch):
            if idtiers is not None:
                attach_rows.append((idtiers, first_id + i, date_creation, 0))
        if attach_rows:
            tcur.executemany(attach_insert, attach_rows)
        tconn.commit()
        n_ok += len(doc_batch)
        doc_batch = []

    for row in db.read_csv("gestion_document"):
        n_total += 1
        idtiers = eleve_map.get(db.parse_int(row.get("id_eleve")))
        if idtiers is None:
            idtiers = contrat_tiers_map.get(db.parse_int(row.get("id_contrat")))
        if idtiers is None:
            n_sans_tiers += 1

        ctx = ("gestion_document", row["id_gestion_doc"])
        nom = db.clean_latin1(row.get("nom_fichier"), ctx)
        date_creation = db.parse_date4d(row.get("date_creation"))
        desc_parts = [p for p in (row.get("libelle"), row.get("famille")) if p]
        description = db.clean_latin1(" - ".join(desc_parts), ctx) if desc_parts else None
        doc_batch.append(((nom[:250] if nom else None, description), idtiers, date_creation))
        if len(doc_batch) >= 2000:
            flush_docs()
    flush_docs()
    rpt.log(f"{n_total} gestion_document lues, {n_ok} documents créés, {n_total - n_sans_tiers} rattachés à un tiers "
            f"(via id_eleve ou id_contrat), {n_sans_tiers} sans tiers résolu (document créé sans rattachement)")
    rpt.log("NB : contenu des documents absent de l'export (décision 7.5, métadonnées seules) ; "
            "table `contrats` non alimentée (iduser NOT NULL, aucun signataire identifiable dans l'export)")

    tcur.close()
    scur.close()
    tconn.close()
    sconn.close()
    return rpt.save()


if __name__ == "__main__":
    run()
