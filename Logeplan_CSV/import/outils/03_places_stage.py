"""Étape 17 — Places de stage (plc_stg) pour les vrais stages (ponctuel=0), PLAN §8.

Signalé par Christophe le 08/12/2026 en vérification applicative : les vrais stages gp3301
ont bien leurs élèves (stg_elv/plg_stg corrects depuis le correctif du 07/12), mais aucune
"place de stage" (plc_stg) -- écran vide côté capacité/groupe, même si le planning lui-même
est correct. `plc_stg` n'a jamais fait partie du périmètre de step13_stages.py (tarification/
capacité différée, décision 7.3/§5.3) ; ce script la peuple a posteriori à partir des données
réellement disponibles (pas de valeur inventée) :

- idguser : le groupe agence de `stage.agence` (g_user_agences, créé par l'étape 16/
  01_creer_groupes_agences.py -- doit avoir tourné avant ce script).
- nplaces : MAX(plg_arg.nb_places) sur les créneaux du stage (seule source de capacité
  réelle importée, portée par moniteur_produit_plannif.Nb_place_collectif via step13).
- dtdeverr : laissé NULL (aucune source fiable de date limite d'inscription).

Met aussi à jour stg_elv.idguser (laissé à 0 par step13_stages.py, cf PLAN §5.2bis) vers ce
même idguser, sinon `ninscr` (compteur d'inscrits par place, jointure stg_elv.idguser=
plc_stg.idguser) resterait à 0 même avec des élèves réels -- cf. Stages/sql/places_stage.sql.php.

Scope volontairement limité à ponctuel=0 (4 537 vrais stages) : les stages "ponctuel=1" de
l'étape 14 sont un mécanisme technique d'affichage planning (pas de notion de capacité/place),
pas de vraie gestion de stage -- ne pas leur créer de plc_stg.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lib import db  # noqa: E402


def main():
    conn = db.target_conn()
    cur = conn.cursor()

    cur.execute("SELECT agence, idguser FROM g_user_agences")
    idguser_par_agence = dict(cur.fetchall())
    print(f"Groupes agence : {idguser_par_agence}")

    cur.execute(
        "SELECT st.idstage, st.agence, MAX(pa.nb_places) "
        "FROM stage st "
        "JOIN plg_stg ps ON ps.idstage=st.idstage "
        "JOIN plg_arg pa ON pa.idplgarg=ps.idplgarg "
        "WHERE st.ponctuel='0' "
        "GROUP BY st.idstage"
    )
    stages = cur.fetchall()
    print(f"{len(stages)} vrais stages (ponctuel=0) avec au moins un créneau")

    cur.execute("SELECT COUNT(*) FROM plc_stg")
    (deja,) = cur.fetchone()
    if deja:
        print(f"ARRET : plc_stg contient déjà {deja} ligne(s) -- ne pas écraser sans revue.")
        return

    rows, sans_agence, sans_place = [], [], 0
    idstage_par_idguser = {}
    for idstage, agence, nplaces in stages:
        idguser = idguser_par_agence.get(agence)
        if idguser is None:
            sans_agence.append((idstage, agence))
            continue
        rows.append((idstage, idguser, nplaces))
        idstage_par_idguser.setdefault(idguser, []).append(idstage)
        if nplaces is None:
            sans_place += 1

    print(f"{len(rows)} plc_stg à créer, {len(sans_agence)} sans agence résolue "
          f"(devrait être 0, vérifié avant lancement), {sans_place} avec nplaces NULL "
          "(aucun créneau n'avait de nb_places renseigné)")
    if sans_agence:
        print("Agences non résolues :", sans_agence[:20])

    cur.executemany("INSERT INTO plc_stg (idstage, idguser, nplaces) VALUES (%s,%s,%s)", rows)
    conn.commit()
    print(f"{len(rows)} plc_stg créées.")

    n_maj_total = 0
    for idguser, idstages in idstage_par_idguser.items():
        for i in range(0, len(idstages), 2000):
            chunk = idstages[i:i + 2000]
            cur.execute(
                "UPDATE stg_elv SET idguser=%s WHERE idstage IN (%s) AND idguser=0"
                % ("%s", ",".join(str(s) for s in chunk)),
                (idguser,),
            )
            n_maj_total += cur.rowcount
    conn.commit()
    print(f"{n_maj_total} lignes stg_elv mises à jour (idguser 0 -> groupe agence du stage).")

    cur.execute(
        "SELECT COUNT(*) FROM stg_elv se JOIN stage st ON st.idstage=se.idstage "
        "WHERE st.ponctuel='0' AND se.idguser=0"
    )
    (restant,) = cur.fetchone()
    print(f"Vérification : {restant} stg_elv de vrais stages encore à idguser=0 (doit être 0).")

    cur.close()
    conn.close()


if __name__ == "__main__":
    main()
