"""Version générique de l'association formateur -> agence / peuplement gu_ressplg (remplace
02_assoc_formateur_agence.py, qui dépendait de fichiers TMP d'un job disparu et d'un mapping
IDGUSER_PAR_AGENCE figé sur les idguser du 1er run). Méthode PLAN-IMPORT-GPLEARN.md §5.2 bis
(c), calculée en direct par SQL à chaque exécution :
1. Vote majoritaire planning (plg_ress + aff_plg_lfac + tiers.agenceresp) par ress.
2. Repli age_ress (agence_moniteur réel) si pas de planning, uniquement vers une agence qui a
   un groupe (3301 n'en a pas -> ignoré comme signal).
3. Défaut 3308 (EYSINES B) si aucun signal.
4. Exclut les ressources non-humaines de bookkeeping (ANCIEN MONO POUR TRANSFERT, SIMULATEUR/
   HEURE) -- jamais insérées dans gu_ressplg. EVAL/TGD/SIMU1/SIMU2 restent (ressources légitimes).
5. N'écrit jamais pour un `ress` qui a déjà une ligne gu_ressplg (couvre les moniteurs
   pré-existants 106-123/groupes 105/107/111, sans dépendre d'une plage de codes figée).
6. `tri` toujours renseigné (séquentiel 1000+ par groupe) -- le bug `tri` NULL du 1er run
   (corrigé a posteriori le 02/12) est directement évité ici, pas besoin de correctif séparé.
7. Filtre d'activité >=2026 sur le seul groupe EYSINES B (agence 3308), décision confirmée par
   Christophe le 02/12/2026 pour ce groupe spécifiquement (volume) -- pas étendu aux autres.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lib import db  # noqa: E402

PLACEHOLDER_NOM = "ANCIEN MONO"
AGENCE_EYSINES_B = "3308"
# Seuil resserré le 08/12/2026 (Christophe, après vérification applicative en direct dans
# GPLearn : "beaucoup de formateurs sans planning" dans le groupe) -- 2026-01-01 (1er run)
# laissait passer des formateurs sans aucune activité après début 2026. 12 des 37 retenus par
# le seuil précédent ont été retirés a posteriori le 08/12 (dernière activité <= 2026-08-31),
# sans toucher aux 17 moniteurs pré-existants (jamais filtrés par activité, décision inchangée).
SEUIL_ACTIVITE_EYSINES_B = "2026-09-01"  # strictement après le 31/08 (comparaison >= ci-dessous)


def main():
    conn = db.target_conn()
    cur = conn.cursor()

    cur.execute("SELECT agence, idguser FROM g_user_agences")
    idguser_par_agence = dict(cur.fetchall())
    print(f"Groupes agence disponibles : {idguser_par_agence}")

    cur.execute(
        "SELECT code, nom, prenom FROM intervt WHERE !desactive AND type=1 "
        "AND code NOT IN (SELECT idress FROM gu_ressplg)"
    )
    candidats = {r[0]: (r[1], r[2]) for r in cur.fetchall()}
    print(f"\nCandidats sans gu_ressplg existant : {len(candidats)}")

    placeholders = {c for c, (nom, prenom) in candidats.items()
                    if nom == PLACEHOLDER_NOM or (nom == "SIMULATEUR" and prenom == "HEURE")}
    print(f"Ressources non-humaines exclues : {[(c, candidats[c]) for c in placeholders]}")
    for c in placeholders:
        del candidats[c]

    cur.execute(
        "SELECT pr.ress, t.agenceresp, COUNT(*) AS n "
        "FROM plg_ress pr JOIN aff_plg_lfac a ON a.idplgarg=pr.idplgarg "
        "JOIN tiers t ON t.code=a.tiers "
        "WHERE pr.ress IN (%s) GROUP BY pr.ress, t.agenceresp"
        % ",".join(str(c) for c in candidats)
    )
    vote_rows = cur.fetchall()
    par_ress = {}
    for ress, agence, n in vote_rows:
        par_ress.setdefault(ress, []).append((agence, n))

    majority, confiances_faibles = {}, []
    for ress, votes in par_ress.items():
        votes.sort(key=lambda t: -t[1])
        agence, n = votes[0]
        total = sum(v[1] for v in votes)
        conf = n / total
        if agence in idguser_par_agence:
            majority[ress] = agence
            if conf < 0.65:
                confiances_faibles.append((ress, candidats.get(ress), agence, conf))

    cur.execute("SELECT idress, agence FROM age_ress")
    age_ress = {}
    for idress, agence in cur.fetchall():
        age_ress.setdefault(idress, set()).add(agence)

    rows_insert, via_planning, via_age_ress, via_default = [], 0, 0, 0
    for code in sorted(candidats):
        if code in majority:
            agence = majority[code]
            via_planning += 1
        else:
            utilisables = sorted(a for a in age_ress.get(code, set()) if a in idguser_par_agence)
            if utilisables:
                agence = utilisables[0]
                via_age_ress += 1
            else:
                agence = AGENCE_EYSINES_B
                via_default += 1
        rows_insert.append((code, agence))

    print(f"\nTotal à insérer : {len(rows_insert)} "
          f"(planning={via_planning}, age_ress={via_age_ress}, défaut={via_default})")
    print(f"Confiance <65% parmi le vote majoritaire ({len(confiances_faibles)}) :")
    for ress, nomprenom, agence, conf in confiances_faibles:
        print(f"  {ress} {nomprenom} -> {agence} (conf={conf:.2f})")

    # Filtre d'activité EYSINES B (décision Christophe du 02/12/2026, ce groupe seulement)
    eysines_b_codes = [c for c, a in rows_insert if a == AGENCE_EYSINES_B]
    if eysines_b_codes:
        cur.execute(
            "SELECT pr.ress, MAX(pa.date) FROM plg_ress pr JOIN plg_arg pa ON pa.idplgarg=pr.idplgarg "
            "WHERE pr.ress IN (%s) GROUP BY pr.ress" % ",".join(str(c) for c in eysines_b_codes)
        )
        derniere_activite = dict(cur.fetchall())
        avant = len(eysines_b_codes)
        rows_insert = [
            (c, a) for c, a in rows_insert
            if a != AGENCE_EYSINES_B
            or (derniere_activite.get(c) and str(derniere_activite[c]) >= SEUIL_ACTIVITE_EYSINES_B)
        ]
        apres = sum(1 for c, a in rows_insert if a == AGENCE_EYSINES_B)
        print(f"\nFiltre activité EYSINES B (>= {SEUIL_ACTIVITE_EYSINES_B}) : {avant} -> {apres} "
              "(décision confirmée du 02/12/2026, ce groupe uniquement)")

    # tri séquentiel par groupe (évite le bug `tri` NULL du 1er run)
    tri_par_groupe = {}
    final_rows = []
    for code, agence in rows_insert:
        idguser = idguser_par_agence[agence]
        tri_par_groupe[idguser] = tri_par_groupe.get(idguser, 999) + 1
        final_rows.append((idguser, code, tri_par_groupe[idguser]))

    cur.executemany("INSERT INTO gu_ressplg (idguser, idress, tri) VALUES (%s,%s,%s)", final_rows)
    conn.commit()
    print(f"\n{len(final_rows)} lignes gu_ressplg insérées (tri renseigné).")

    for agence, idguser in idguser_par_agence.items():
        cur.execute("SELECT COUNT(*) FROM gu_ressplg WHERE idguser=%s", (idguser,))
        (n,) = cur.fetchone()
        print(f"  groupe {idguser} (agence {agence}) : {n} ressources cochées au total")

    cur.close()
    conn.close()


if __name__ == "__main__":
    main()
