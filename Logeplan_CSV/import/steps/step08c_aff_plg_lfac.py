"""Étape 8 (suite) — aff_plg_lfac : rattachement élève<->créneau (PLAN §5.7 note sous 5.5).

Pas de lien direct fiable côté source : Lig_facture_contrat.id_produit_plannif_eleve est à 0
sur 100% des 991 541 lignes (vérifié — pire que "quasi toujours 0" annoncé par le plan).
Heuristique de repli : pour chaque Produits_plannif_eleve, on résout l'idplgarg (même logique
que step08_planning.py / _resume_step08_pass3.py : map collectif sinon compteur séquentiel sur
la plage des individuels créés), puis on cherche sur la facture liée (id_facture_contrat ->
numfact) une ligne lfacture RÉELLE (lue dans gp3301, pas recalculée) du même produit avec de la
quantité encore disponible (compteur décrémenté au fur et à mesure). Sans facture ou sans ligne
disponible -> pas de rattachement pour ce créneau (créneau conservé dans plg_arg, juste sans
élève visible via la vue plgtiers).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lib import db, staging

ETAPE = "08c_aff_plg_lfac"
BATCH = 3000
# Bug trouvé le 07/12/2026 en rejouant sur une base fraîchement purgée : les anciennes valeurs
# figées ici (529639/2635630) venaient du 1er essai, où l'AUTO_INCREMENT avait déjà consommé des
# valeurs lors d'une purge/relance partielle (pass1+2 finissant à 1160101 mais individuels
# reprenant à 2635630, pas 1160102). Sur un rejeu propre (TRUNCATE avant step08), ces bornes sont
# différentes à chaque run -> calculées dynamiquement ci-dessous (pass1/pass2 n'ignorent aucune
# ligne CSV, vérifié : nb lignes lues == nb plg_arg créés dans le rapport de step08_planning.py).


def run():
    rpt = db.Report(ETAPE)
    tconn = db.target_conn()
    sconn = db.staging_conn()
    tcur = tconn.cursor()
    scur = sconn.cursor()
    anomalies = []

    scur.execute("SELECT id_eleve, code_tiers FROM map_eleves")
    eleve_map = dict(scur.fetchall())
    scur.execute("SELECT id_facture_contrat, numero FROM map_factures")
    facture_map = dict(scur.fetchall())
    scur.execute("SELECT id_produit, code_gp3301 FROM map_produits")
    produit_map = dict(scur.fetchall())
    tcur.execute("SELECT idplgarg FROM plg_arg WHERE date IS NULL")
    idplgarg_sans_date = {r[0] for r in tcur.fetchall()}
    rpt.log(f"{len(eleve_map)} élèves, {len(facture_map)} factures, {len(produit_map)} produits chargés, "
            f"{len(idplgarg_sans_date)} plg_arg sans date (Taff_plg_lfac_bi les rejette -> exclus)")

    rpt.section("Reconstruction map_plgarg_mono (bornes calculées dynamiquement, cf. note du 07/12/2026)")
    tcur.execute("SELECT MIN(idplgarg) FROM plg_arg")
    (start_collectif,) = tcur.fetchone()
    n_pass1 = sum(1 for _ in db.read_csv("moniteur_produit_plannif"))
    n_pass2 = sum(1 for _ in db.read_csv("admin_produit_plannif"))
    FIRST_INDIVIDUAL_IDPLGARG = start_collectif + n_pass1 + n_pass2

    map_plgarg_mono = {}
    for i, row in enumerate(db.read_csv("moniteur_produit_plannif")):
        id_pp = db.parse_int(row["id_mono_produit_plannif"])
        if id_pp is not None:
            map_plgarg_mono[id_pp] = start_collectif + i
    tcur.execute("SELECT COUNT(*) FROM plg_arg WHERE idplgarg=%s", (FIRST_INDIVIDUAL_IDPLGARG,))
    assert tcur.fetchone()[0] == 1, f"ancre début individuels {FIRST_INDIVIDUAL_IDPLGARG} introuvable, abandon par sécurité"
    tcur.execute("SELECT COUNT(*) FROM plg_arg WHERE idplgarg >= %s", (FIRST_INDIVIDUAL_IDPLGARG,))
    n_dispo = tcur.fetchone()[0]
    rpt.log(f"start_collectif={start_collectif}, n_pass1={n_pass1}, n_pass2={n_pass2} -> "
            f"FIRST_INDIVIDUAL_IDPLGARG={FIRST_INDIVIDUAL_IDPLGARG} ; "
            f"{len(map_plgarg_mono)} clés collectives reconstruites, {n_dispo} individuels disponibles à partir de là")

    rpt.section("Chargement des lignes lfacture RÉELLES depuis gp3301 (pas recalculées)")
    tcur.execute("SELECT numfact, numlig, produit, qte FROM lfacture")
    lines_by_numfact = {}
    n_lignes = 0
    for numfact, numlig, produit, qte in tcur.fetchall():
        lines_by_numfact.setdefault(numfact, []).append([numlig, produit, float(qte) if qte is not None else 0.0])
        n_lignes += 1
    rpt.log(f"{n_lignes} lignes lfacture chargées sur {len(lines_by_numfact)} factures")

    rpt.section("Produits_plannif_eleve -> aff_plg_lfac")
    insert_sql = "INSERT IGNORE INTO aff_plg_lfac (numlig, numfact, idplgarg, tiers, qte) VALUES (%s,%s,%s,%s,%s)"
    batch = []
    n_total = n_ok = n_sans_tiers = n_sans_facture = n_sans_produit = n_sans_ligne_dispo = n_sans_date_plgarg = 0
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
        if n_total % 300000 == 0:
            rpt.log(f"  ... {n_total} lignes traitées (rattachées={n_ok})")

        id_mono_pp = db.parse_int(row.get("id_mono_produit_plannif"))
        if id_mono_pp and id_mono_pp in map_plgarg_mono:
            idplgarg = map_plgarg_mono[id_mono_pp]
        else:
            idplgarg = FIRST_INDIVIDUAL_IDPLGARG + individual_counter
            individual_counter += 1

        tiers = eleve_map.get(db.parse_int(row.get("id_eleve")))
        if tiers is None:
            n_sans_tiers += 1
            continue

        if idplgarg in idplgarg_sans_date:
            n_sans_date_plgarg += 1
            continue

        numfact = facture_map.get(db.parse_int(row.get("id_facture_contrat")))
        if numfact is None:
            n_sans_facture += 1
            continue

        produit_code = produit_map.get(db.parse_int(row.get("id_produit")))
        if produit_code is None:
            n_sans_produit += 1
            continue

        lignes = lines_by_numfact.get(numfact)
        if not lignes:
            n_sans_ligne_dispo += 1
            continue
        qte_row = db.parse_amount(row.get("qte_fact")) or 0.0
        ligne_trouvee = None
        for ligne in lignes:
            if ligne[1] == produit_code and ligne[2] > 0:
                ligne_trouvee = ligne
                break
        if ligne_trouvee is None:
            n_sans_ligne_dispo += 1
            anomalies.append(("Produits_plannif_eleve", row["id_produit_plannif_eleve"],
                               "aucune_ligne_facture_disponible", f"numfact={numfact} produit={produit_code}"))
            continue

        consume = min(ligne_trouvee[2], qte_row) if qte_row > 0 else 0.0
        ligne_trouvee[2] -= consume
        batch.append((ligne_trouvee[0], numfact, idplgarg, tiers, consume))
        n_ok += 1
        if len(batch) >= BATCH:
            flush()
    flush()

    individual_counter_attendu = 699277
    rpt.log(f"compteur individuel final = {individual_counter} (attendu {individual_counter_attendu})")
    rpt.log(f"{n_total} Produits_plannif_eleve lues : {n_ok} aff_plg_lfac créées, "
            f"{n_sans_tiers} sans tiers, {n_sans_date_plgarg} créneau sans date, "
            f"{n_sans_facture} sans facture, {n_sans_produit} sans produit, "
            f"{n_sans_ligne_dispo} sans ligne facture disponible (produit absent de la facture ou quantité épuisée)")
    rpt.log("Heuristique (produit+facture+capacité restante), pas un lien garanti exact — cf. en-tête du script")

    staging.bulk_log_anomalies(ETAPE, anomalies)

    # Correctif du 02/12/2026 (signalé par Christophe) : step05_factures.py n'écrit pas
    # lfacture.forfait (reste au défaut 0 = "Facturation directe" côté module_facturation/
    # divs.php). Toute ligne qui vient d'être rattachée à du planning doit passer à
    # 1 = "Facturation d'avance" (0=directe, 2="de planning" ne concerne pas de la donnée
    # reprise). Ne peut se faire qu'ici, après coup : aff_plg_lfac n'existe pas encore au
    # moment de step05. Garde de clôture levée/restaurée comme pour les autres écritures
    # historiques (Tlfacture_bu bloque sinon sur les dates passées).
    tcur.execute("UPDATE options SET valeur='on' WHERE cle='autoriser_facturation_avant_date_jour'")
    tcur.execute(
        "UPDATE lfacture lf JOIN (SELECT DISTINCT numfact, numlig FROM aff_plg_lfac) x "
        "ON x.numfact=lf.numfact AND x.numlig=lf.numlig SET lf.forfait=1 WHERE lf.forfait=0"
    )
    n_forfait = tcur.rowcount
    tcur.execute("UPDATE options SET valeur='off' WHERE cle='autoriser_facturation_avant_date_jour'")
    tconn.commit()
    rpt.log(f"Correctif forfait : {n_forfait} lignes lfacture passées à 1 (Facturation d'avance)")

    # Correctif du 03/12/2026 (signalé par Christophe) : plg_arg.qte reste à 0 pour une
    # grosse part des créneaux collectifs — vérifié en source : moniteur_produit_plannif.qte
    # (utilisé par step08_planning.py Pass 1) est à '0' pour 61% des 596 691 lignes (vrai
    # trou de la source LogePlan, pas un bug de parsing). aff_plg_lfac.qte (alimenté depuis
    # Produits_plannif_eleve.qte_fact, fiable à 99,7%) est la bonne source de vérité une fois
    # le rattachement élève fait. Ne peut se faire qu'ici, après coup, pour la même raison que
    # le correctif forfait ci-dessus. MAX() par idplgarg : seuls 1861/1 155 502 créneaux
    # (0,16%) ont des qte différents entre élèves d'un même créneau collectif — négligeable,
    # pas investigué plus avant. Bypass trigger Tplg_arg_au (même P_maj_date_eval_ coûteux
    # que Tstg_elv_ai, cf. step14) via @_enrplg_pas_de_blagues_ — variable de session, à
    # reposer ici (ne survit pas d'un script/connexion à l'autre).
    tcur.execute("SET @_enrplg_pas_de_blagues_ = 1")
    tcur.execute(
        "UPDATE plg_arg pa JOIN (SELECT idplgarg, MAX(qte) AS qte FROM aff_plg_lfac GROUP BY idplgarg) a "
        "ON a.idplgarg=pa.idplgarg SET pa.qte=a.qte WHERE pa.qte IS NULL OR pa.qte=0"
    )
    n_qte = tcur.rowcount
    tconn.commit()
    rpt.log(f"Correctif qte : {n_qte} lignes plg_arg.qte alignées sur aff_plg_lfac.qte")

    tcur.close()
    scur.close()
    tconn.close()
    sconn.close()
    return rpt.save()


if __name__ == "__main__":
    run()
