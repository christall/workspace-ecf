"""Étape 12 — Contrôles finaux et rapprochements chiffrés (PLAN §9, §8.12).

Rapprochements source -> cible (comptages + sommes) et cohérence interne gp3301. Rapport
texte uniquement (aucune écriture) : dernière étape du galop d'essai avant vérification
applicative par Christophe.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lib import db

ETAPE = "12_controles_finaux"


def run():
    rpt = db.Report(ETAPE)
    tconn = db.target_conn()
    tcur = tconn.cursor()

    rpt.section("A) Comptages cible (gp3301)")
    comptages = {}
    for table in ("agences", "produits", "tiers", "intervt", "user", "age_ress", "devis", "ldevis",
                  "factures", "lfacture", "reglts", "examen", "plg_arg", "plg_ress", "aff_plg_lfac",
                  "res_ex", "heures_saisies", "trajets_geoloc_aac", "trs_ants", "documents",
                  "trs_docs_attaches"):
        tcur.execute(f"SELECT COUNT(*) FROM {table}")
        comptages[table] = tcur.fetchone()[0]
        rpt.log(f"  {table} : {comptages[table]}")

    rpt.section("B) Rapprochements chiffrés source -> cible")

    def somme_source(fichier, champ):
        s = 0.0
        n = 0
        for row in db.read_csv(fichier):
            v = db.parse_amount(row.get(champ))
            if v is not None:
                s += v
                n += 1
        return s, n

    tcur.execute("SELECT COUNT(*), SUM(montant) FROM reglts")
    n_reglts, somme_reglts = tcur.fetchone()
    s_enc, n_enc = somme_source("Encaissement_contrat", "montant")
    rpt.log(f"  Encaissement_contrat.montant : source={s_enc:.2f} ({n_enc} lignes) vs reglts.montant={float(somme_reglts or 0):.2f} ({n_reglts} lignes) "
            f"-> écart {abs(s_enc - float(somme_reglts or 0)):.2f}")

    tcur.execute("SELECT SUM(montttc), SUM(montht) FROM lfacture")
    somme_ttc, somme_ht = tcur.fetchone()
    s_ttc, _ = somme_source("Lig_facture_contrat", "Montant_LigTTC")
    s_ht, _ = somme_source("Lig_facture_contrat", "Montant_LigHT")
    rpt.log(f"  Lig_facture_contrat.Montant_LigTTC : source={s_ttc:.2f} vs lfacture.montttc={float(somme_ttc or 0):.2f} "
            f"-> écart {abs(s_ttc - float(somme_ttc or 0)):.2f}")
    rpt.log(f"  Lig_facture_contrat.Montant_LigHT : source={s_ht:.2f} vs lfacture.montht={float(somme_ht or 0):.2f} "
            f"-> écart {abs(s_ht - float(somme_ht or 0)):.2f}")

    tcur.execute("SELECT COUNT(*) FROM devis")
    n_devis_cible = tcur.fetchone()[0]
    n_devis_src = sum(1 for _ in db.read_csv("Devis_eleve"))
    rpt.log(f"  Devis_eleve : source={n_devis_src} vs devis={n_devis_cible}")

    rpt.section("C) Cohérence interne gp3301")

    tcur.execute("SELECT COUNT(*) FROM tiers t WHERE NOT EXISTS (SELECT 1 FROM factures f WHERE f.tiersfact=t.code) "
                 "AND NOT EXISTS (SELECT 1 FROM aff_plg_lfac a WHERE a.tiers=t.code)")
    n_tiers_isoles = tcur.fetchone()[0]
    rpt.log(f"  tiers sans facture ni créneau rattaché : {n_tiers_isoles} / {comptages['tiers']} "
            f"(prospects/nouveaux users attendus, à relativiser en applicatif)")

    tcur.execute("SELECT COUNT(*) FROM factures f WHERE NOT EXISTS (SELECT 1 FROM lfacture l WHERE l.numfact=f.numero)")
    n_fact_sans_ligne = tcur.fetchone()[0]
    rpt.log(f"  factures sans ligne lfacture : {n_fact_sans_ligne} / {comptages['factures']}")

    tcur.execute("SELECT COUNT(*) FROM reglts WHERE lettrage IS NOT NULL")
    n_reglts_lettres = tcur.fetchone()[0]
    rpt.log(f"  reglts lettrés : {n_reglts_lettres} / {comptages['reglts']} "
            f"(lettrage non implémenté dans ce galop d'essai -> 0 attendu)")

    tcur.execute("SELECT COUNT(*) FROM plg_arg p WHERE NOT EXISTS (SELECT 1 FROM plg_ress r WHERE r.idplgarg=p.idplgarg) "
                 "AND NOT EXISTS (SELECT 1 FROM aff_plg_lfac a WHERE a.idplgarg=p.idplgarg)")
    n_plgarg_vides = tcur.fetchone()[0]
    rpt.log(f"  plg_arg sans ressource ni élève rattaché : {n_plgarg_vides} / {comptages['plg_arg']} "
            f"(créneaux collectifs/admin sans moniteur affecté ou sans ligne facture dispo, cf. étape 8)")

    tcur.execute("SELECT MIN(date), MAX(date) FROM plg_arg WHERE date IS NOT NULL")
    dmin, dmax = tcur.fetchone()
    rpt.log(f"  plg_arg : dates de {dmin} à {dmax} (historique depuis 1998 attendu)")

    tcur.execute("SELECT MIN(date), MAX(date) FROM factures")
    dmin, dmax = tcur.fetchone()
    rpt.log(f"  factures : dates de {dmin} à {dmax}")

    rpt.section("D) Synthèse")
    rpt.log("Étapes 1-11/12 exécutées. Étape 12 = contrôles seuls (aucune écriture).")
    rpt.log("Points différés (sans impact chiffré, cf. rapports précédents) : lettrage "
            "factures<->reglts, reglts.banque, modeles/lmodele/tarifs_apf, previ_exam, "
            "ANNULATION_PLANNING, produit_plannif->stage, table `contrats`, pédago RC, "
            "conventions FP (décision 7.7).")
    rpt.log("Prochaine étape : vérification applicative par Christophe dans GPLearn "
            "(connexion gp3301, dossiers élèves, planning, factures, remise en banque).")

    tcur.close()
    tconn.close()
    return rpt.save()


if __name__ == "__main__":
    run()
