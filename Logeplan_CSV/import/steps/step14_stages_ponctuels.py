"""Étape 14 — Stages "ponctuels" pour les créneaux de leçon normaux (hors stages réels de
l'étape 13), signalé critique par Christophe le 02/12/2026.

Cause : l'écran planning (Planning/sql/planning.sql.php) affiche les élèves d'un créneau via
`FListeElevesPlg(idplgarg)`, qui ne lit QUE `plg_stg` JOIN `stg_elv` — jamais `aff_plg_lfac`.
Dans l'appli réelle, chaque enregistrement d'un créneau via l'écran Planning crée
automatiquement un `stage` technique (nom='(ponctuel)', ponctuel=1, debut=fin=date du
créneau) + son `plg_stg` + les `stg_elv` des élèves (cf. Planning/sql/Enregistre.sql.php
lignes 174-274, proc PEnregistrePlg_ctr). Sans ce mécanisme, les créneaux importés (étape 8)
s'affichent SANS élève dans le planning, même quand aff_plg_lfac est correct — vérifié avant/
après sur un vrai créneau via `FListeElevesPlg()`.

Portée : un stage ponctuel par idplgarg DISTINCT ayant au moins une ligne aff_plg_lfac — pas
tous les plg_arg (un créneau sans élève n'a rien à afficher). Les 12 373 plg_arg de l'étape
13 (vrais stages CONDUITE) ont déjà leur propre stage/plg_stg/stg_elv, non concernés ici.

Idempotent/reprenable : chaque phase ne traite que ce qui manque réellement (LEFT JOIN ...
WHERE ... IS NULL / INSERT IGNORE + NOT EXISTS), donc un rerun après interruption ne
duplique rien et complète ce qui manque.

⚠️ Piège critique découvert en l'exécutant (1er run, 02/12/2026) — à ne jamais reproduire :
1. **Jamais de boucle Python ligne-à-ligne ni executemany() par petits lots** pour ce volume
   (1,15M lignes) : même en lots de 5000, ~50-80 lignes/s mesuré (plusieurs heures). La seule
   approche praticable est 100% serveur : les `idstage` sont calculés par fenêtrage SQL
   (ROW_NUMBER) dans une table temporaire, puis des INSERT...SELECT massifs (quelques
   secondes au lieu d'heures pour le volume stage/plg_stg).
2. **Trigger `Tstg_elv_ai` (AFTER INSERT sur stg_elv)** appelle `P_maj_date_eval_()` par
   ligne insérée (recalcul d'une date pédagogique sur `tiers`, cascade coûteuse sur
   plg_arg/produits/res_ex/abspres) — sans précaution, 1,15M lignes prennent ~25-30 minutes
   (le goulot n'est pas l'INSERT lui-même mais ce trigger). **Le trigger a un coupe-circuit
   prévu pour les imports en masse** : `SET @_enrplg_pas_de_blagues_ = 1;` avant tout INSERT
   dans `stg_elv` désactive l'appel à `P_maj_date_eval_()` (l'INSERT lui-même n'est pas
   affecté). Conséquence assumée : `tiers.date_eval` n'est pas recalculé pour les lignes
   importées par ce chemin — cohérent avec la pédagogie différée (décision 7.7 du plan).
3. **Une connexion MySQL tuée côté client (TaskStop) continue côté serveur** (même leçon que
   documentée ailleurs dans ce chantier) : une tentative interrompue peut laisser une
   transaction zombie qui bloque les suivantes (`Lock wait timeout exceeded`) ET continuer à
   écrire après l'arrêt apparent — vérifier `information_schema.innodb_trx`/`KILL` avant de
   rejouer, et **toujours revérifier les compteurs réels après coup**, jamais supposer qu'un
   arrêt a tout annulé. Un essai interrompu a laissé 15 000 `stage`/`plg_stg` en double
   (même idplgarg, 2 idstage) détectés et nettoyés après coup (garder le plus petit idstage).
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lib import db

ETAPE = "14_stages_ponctuels"


def run():
    rpt = db.Report(ETAPE)
    tconn = db.target_conn()
    tcur = tconn.cursor()
    tcur.execute("SET @_enrplg_pas_de_blagues_ = 1")  # coupe-circuit trigger Tstg_elv_ai, cf. docstring
    t0 = time.time()

    rpt.section("Nettoyage préalable (reprise sûre) : liens cassés éventuels d'un run précédent")
    tcur.execute("DELETE ps FROM plg_stg ps WHERE NOT EXISTS (SELECT 1 FROM stage s WHERE s.idstage=ps.idstage)")
    tconn.commit()
    tcur.execute("DELETE se FROM stg_elv se WHERE NOT EXISTS (SELECT 1 FROM stage s WHERE s.idstage=se.idstage)")
    tconn.commit()
    tcur.execute("SELECT idplgarg FROM plg_stg GROUP BY idplgarg HAVING COUNT(*)>1")
    doublons = [r[0] for r in tcur.fetchall()]
    if doublons:
        tcur.execute(
            "CREATE TEMPORARY TABLE tmp_garder AS "
            "SELECT idplgarg, MIN(idstage) AS idstage_garde FROM plg_stg GROUP BY idplgarg"
        )
        tcur.execute(
            "DELETE ps FROM plg_stg ps JOIN tmp_garder g ON g.idplgarg=ps.idplgarg AND ps.idstage<>g.idstage_garde"
        )
        tcur.execute(
            "DELETE s FROM stage s WHERE s.ponctuel=1 AND NOT EXISTS (SELECT 1 FROM plg_stg ps WHERE ps.idstage=s.idstage)"
        )
        tconn.commit()
        tcur.execute("DROP TEMPORARY TABLE tmp_garder")
    rpt.log(f"Nettoyage préalable fait ({time.time()-t0:.1f}s)")

    rpt.section("stage + plg_stg (fenêtrage SQL, sans boucle Python)")
    tcur.execute("SELECT IFNULL(MAX(idstage),0)+1 FROM stage")
    (start_id,) = tcur.fetchone()
    tcur.execute("DROP TEMPORARY TABLE IF EXISTS tmp_stg_ponctuels")
    tcur.execute(
        f"CREATE TEMPORARY TABLE tmp_stg_ponctuels AS "
        f"SELECT a.idplgarg, pa.date, "
        f"{start_id} - 1 + ROW_NUMBER() OVER (ORDER BY a.idplgarg) AS idstage "
        f"FROM (SELECT DISTINCT idplgarg FROM aff_plg_lfac) a "
        f"JOIN plg_arg pa ON pa.idplgarg = a.idplgarg "
        f"LEFT JOIN plg_stg ps ON ps.idplgarg = a.idplgarg "
        f"WHERE ps.idplgarg IS NULL"
    )
    tcur.execute("SELECT COUNT(*) FROM tmp_stg_ponctuels")
    (n_cibles,) = tcur.fetchone()
    tcur.execute(
        "INSERT INTO stage (idstage, nom, debut, fin, ponctuel) "
        "SELECT idstage, '(ponctuel)', date, date, 1 FROM tmp_stg_ponctuels"
    )
    n_stage = tcur.rowcount
    tconn.commit()
    tcur.execute("INSERT INTO plg_stg (idplgarg, idstage) SELECT idplgarg, idstage FROM tmp_stg_ponctuels")
    n_plgstg = tcur.rowcount
    tconn.commit()
    tcur.execute("DROP TEMPORARY TABLE tmp_stg_ponctuels")
    rpt.log(f"{n_cibles} idplgarg à traiter, {n_stage} stage créés, {n_plgstg} plg_stg créés ({time.time()-t0:.1f}s)")

    rpt.section("stg_elv (bypass trigger actif, INSERT massif sans boucle)")
    tcur.execute(
        "INSERT IGNORE INTO stg_elv (idstage, tiers, idguser, base) "
        "SELECT DISTINCT ps.idstage, a.tiers, 0, '' "
        "FROM plg_stg ps JOIN aff_plg_lfac a ON a.idplgarg=ps.idplgarg "
        "WHERE NOT EXISTS (SELECT 1 FROM stg_elv se WHERE se.idstage=ps.idstage AND se.tiers=a.tiers)"
    )
    n_stgelv = tcur.rowcount
    tconn.commit()
    rpt.log(f"{n_stgelv} stg_elv créées ({time.time()-t0:.1f}s total)")

    rpt.section("Vérification d'intégrité finale")
    tcur.execute("SELECT COUNT(*) FROM stg_elv se WHERE NOT EXISTS (SELECT 1 FROM stage s WHERE s.idstage=se.idstage)")
    (orphelins,) = tcur.fetchone()
    tcur.execute("SELECT COUNT(*) FROM plg_stg ps WHERE NOT EXISTS (SELECT 1 FROM stage s WHERE s.idstage=ps.idstage)")
    (casses,) = tcur.fetchone()
    tcur.execute(
        "SELECT COUNT(*) FROM (SELECT DISTINCT idplgarg FROM aff_plg_lfac) a "
        "WHERE NOT EXISTS (SELECT 1 FROM plg_stg ps WHERE ps.idplgarg=a.idplgarg)"
    )
    (non_couverts,) = tcur.fetchone()
    tcur.execute(
        "SELECT COUNT(*) FROM (SELECT DISTINCT ps.idstage, af.tiers FROM plg_stg ps "
        "JOIN aff_plg_lfac af ON af.idplgarg=ps.idplgarg) c "
        "WHERE NOT EXISTS (SELECT 1 FROM stg_elv se WHERE se.idstage=c.idstage AND se.tiers=c.tiers)"
    )
    (manquants,) = tcur.fetchone()
    rpt.log(f"orphelins stg_elv={orphelins}, plg_stg cassés={casses}, "
            f"idplgarg non couverts={non_couverts}, paires manquantes={manquants} "
            f"(les 4 doivent être à 0 — sinon rejouer le script, il est idempotent)")

    tcur.close()
    tconn.close()
    return rpt.save()


if __name__ == "__main__":
    run()
