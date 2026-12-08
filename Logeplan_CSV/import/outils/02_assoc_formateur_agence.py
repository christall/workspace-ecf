"""Associe chaque formateur (intervt type=1) importé de LogePlan à son agence, par vote
majoritaire des agenceresp des eleves de son planning (aff_plg_lfac -> tiers.agenceresp),
puis peuple gu_ressplg pour le groupe agence correspondant. Script ponctuel (hors plan
d'import 12 etapes) -- ne touche pas aux 17 moniteurs pre-existants (106-123, groupes
105/107/111 deja en prod avec de vrais utilisateurs).

Conservé le 02/12/2026 comme RÉFÉRENCE, pas blindement rejouable : IDGUSER_PAR_AGENCE est
figé sur les idguser de ce run (recréer via 01_creer_groupes_agences.py puis adapter) et
les fichiers TMP (majority_per_ress.tsv/age_ress_moniteurs.tsv) étaient dans le tmp éphémère
du job — à régénérer en SQL direct (requêtes données dans PLAN-IMPORT-GPLEARN.md §5.2 bis c)
plutôt que de chercher ces fichiers, qui n'existent plus. Exécuter la fusion des doublons
(00_fusion_doublons_formateurs.py, méthode §5.2 bis b) AVANT ce script, pas après comme fait
par erreur ce run-ci (2 corrections manuelles ont été nécessaires pour cette raison).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path("/workspace/Logeplan_CSV/import").resolve()))
from lib import db  # noqa: E402

IDGUSER_PAR_AGENCE = {
    "0000": 113, "3300": 114, "3302": 115, "3308": 116,
    "3309": 117, "3315": 118, "3323": 119, "3324": 120,
}
PLACEHOLDER_NOM = "ANCIEN MONO"
PREEXISTANTS = set(range(106, 124)) - {121}

TMP = Path("/root/.claude/jobs/e7eebc01/tmp")


def charger_tsv_latin1(path, n_champs):
    out = {}
    with open(path, encoding="latin1") as f:
        for line in f:
            parts = line.rstrip("\n").split("\t")
            yield parts


def main():
    conn = db.target_conn()
    cur = conn.cursor()

    cur.execute("SELECT code, nom, prenom, agence_def FROM intervt WHERE !desactive AND type=1")
    intervt = {r[0]: (r[1], r[2], r[3]) for r in cur.fetchall()}

    majority = {}
    for parts in charger_tsv_latin1(TMP / "majority_per_ress.tsv", 5):
        ress, ag, n, tot, conf = parts
        majority[int(ress)] = (ag, float(conf))

    age_ress = {}
    for parts in charger_tsv_latin1(TMP / "age_ress_moniteurs.tsv", 2):
        idress, ag = parts
        age_ress.setdefault(int(idress), set()).add(ag)

    nouveaux = sorted(set(intervt) - PREEXISTANTS)

    placeholders, via_planning, via_age_ress, via_default = [], [], [], []
    rows_insert = []
    faible_confiance = []

    for code in nouveaux:
        nom, prenom, _agdef = intervt[code]
        if nom == PLACEHOLDER_NOM:
            placeholders.append((code, nom, prenom))
            continue

        if code in majority:
            agence, conf = majority[code]
            via_planning.append((code, nom, prenom, agence, conf))
            if conf < 0.65:
                faible_confiance.append((code, nom, prenom, agence, conf, sorted(age_ress.get(code, []))))
        elif code in age_ress:
            candidats = age_ress[code]
            # 3301 n'a pas de groupe propre (cf groupe 105 "EYSINES" mal lie, hors perimetre) :
            # si 3301 est propose avec une autre agence qui a un groupe, on prend l'autre.
            utilisables = [a for a in candidats if a in IDGUSER_PAR_AGENCE]
            agence = sorted(utilisables)[0] if utilisables else None
            if agence is None:
                # uniquement 3301 (ou une agence sans groupe) -> pas de cible fiable, meme traitement que "sans donnee"
                via_default.append((code, nom, prenom, sorted(candidats)))
                agence = "3308"
            else:
                via_age_ress.append((code, nom, prenom, agence, sorted(candidats)))
        else:
            via_default.append((code, nom, prenom, []))
            agence = "3308"

        idguser = IDGUSER_PAR_AGENCE[agence]
        rows_insert.append((idguser, code))

    print(f"Total nouveaux moniteurs (hors 17 pre-existants) : {len(nouveaux)}")
    print(f"  Placeholders exclus (ANCIEN MONO POUR TRANSFERT) : {len(placeholders)}")
    print(f"  Via vote majoritaire planning : {len(via_planning)}")
    print(f"  Via age_ress (fallback, pas de planning) : {len(via_age_ress)}")
    print(f"  Defaut 3308 (aucune donnee) : {len(via_default)}")
    print(f"  -> lignes a inserer dans gu_ressplg : {len(rows_insert)}")
    print()
    print("Placeholders exclus :", [(c, p) for c, n, p in placeholders])
    print()
    print(f"Confiance faible (<65%) parmi le vote majoritaire ({len(faible_confiance)}) :")
    for code, nom, prenom, agence, conf, ages in faible_confiance:
        print(f"  {code} {nom} {prenom} -> {agence} (conf={conf:.2f}, age_ress={ages})")
    print()
    print("Via age_ress (fallback) :")
    for code, nom, prenom, agence, ages in via_age_ress:
        print(f"  {code} {nom} {prenom} -> {agence} (age_ress={ages})")
    print()
    print(f"Defaut 3308 sans aucune donnee ({len(via_default)}) :")
    for code, nom, prenom, ages in via_default:
        print(f"  {code} {nom} {prenom}" + (f" (age_ress={ages}, sans groupe utilisable)" if ages else ""))

    # verification avant ecriture : aucun des 'nouveaux' ne doit deja avoir une ligne gu_ressplg
    cur.execute(
        "SELECT COUNT(*) FROM gu_ressplg WHERE idress IN (%s)" % ",".join(str(c) for c in nouveaux)
    )
    (deja,) = cur.fetchone()
    print(f"\nLignes gu_ressplg deja existantes pour ces {len(nouveaux)} codes avant insertion : {deja}")
    if deja:
        print("ARRET : des lignes existent deja, ne pas ecraser sans revue.")
        return

    cur.executemany("INSERT INTO gu_ressplg (idguser, idress, tri) VALUES (%s,%s,NULL)", rows_insert)
    conn.commit()
    print(f"\n{cur.rowcount if cur.rowcount>=0 else len(rows_insert)} lignes inserees.")

    cur.execute(
        "SELECT COUNT(*) FROM gu_ressplg WHERE idress IN (%s)" % ",".join(str(c) for c in nouveaux)
    )
    (apres,) = cur.fetchone()
    print(f"Verification post-insertion : {apres} lignes gu_ressplg pour ces codes (attendu {len(rows_insert)}).")

    cur.close()
    conn.close()


if __name__ == "__main__":
    main()
