"""Fusionne les formateurs en doublon detectes dans l'import LogePlan (meme nom+prenom,
plusieurs id_moniteur source -> plusieurs intervt.code). Redirige les tables a donnees
reelles (age_ress, heures_saisies, plg_ress, plg_ress_x), nettoie gu_ressplg (le survivant
a deja sa propre ligne issue du vote majoritaire), desactive les intervt perdants (pas de
suppression). Verification compteurs avant/apres sur chaque table touchee.

Conserve le 02/12/2026 comme REFERENCE : le dict CLUSTERS/les codes intervt sont ceux du
1er run, pas regeneres dynamiquement -> ne pas relancer tel quel sur un 2e import (les codes
seront differents). La methode generique (requete de detection, regle de survivant, scan
information_schema des tables a rediriger) est documentee dans PLAN-IMPORT-GPLEARN.md
§5.2 bis b, a reappliquer avec les vrais codes du nouveau run.
"""
import pymysql

CONN = dict(host="192.168.1.130", port=3306, user="proc_stock", password="cXA6UI8QuEb8n48",
            database="gp3301", charset="latin1")

# (survivant, [perdants...]) -- survivant = code avec le plus d'activite reelle (plg_ress/age_ress)
CLUSTERS = [
    (363, [361, 362]),        # ABTROUN MALEK
    (383, [381]),             # AISSAOUI MARIE
    (404, [403]),             # MILLEPIED KARINE
    (357, [331]),             # MOREAUX MARC
    (366, [367, 368]),        # PINAULT-AGNEKETHOM ISABELLE
    (342, [343]),             # PORTENGUEN CELINE
    (322, [317, 341, 370]),   # THIMOTHEE OLIVIER
]

# table, colonne ressource, colonnes formant la cle (hors la colonne ressource elle-meme)
TABLES = [
    ("age_ress", "idress", ["agence"]),
    ("heures_saisies", "idress", ["date", "agence", "famille", "elem_paye"]),
    ("plg_ress", "ress", ["idplgarg"]),
    ("plg_ress_x", "idress", ["idplgarg"]),
]


def main():
    conn = pymysql.connect(**CONN)
    cur = conn.cursor()

    for survivor, losers in CLUSTERS:
        print(f"=== cluster survivant={survivor} perdants={losers} ===")
        for table, rescol, keycols in TABLES:
            keyjoin = " AND ".join(f"a.{k}=b.{k}" for k in keycols)
            for loser in losers:
                cur.execute(f"SELECT COUNT(*) FROM {table} WHERE {rescol}=%s", (loser,))
                (avant,) = cur.fetchone()
                if avant == 0:
                    continue
                # 1) supprimer les lignes du perdant qui collisionneraient avec le survivant (meme cle)
                cur.execute(
                    f"DELETE a FROM {table} a JOIN {table} b ON {keyjoin} "
                    f"WHERE a.{rescol}=%s AND b.{rescol}=%s",
                    (loser, survivor),
                )
                supprimees = cur.rowcount
                # 2) rediriger le reste
                cur.execute(f"UPDATE {table} SET {rescol}=%s WHERE {rescol}=%s", (survivor, loser))
                redirigees = cur.rowcount
                cur.execute(f"SELECT COUNT(*) FROM {table} WHERE {rescol}=%s", (loser,))
                (apres,) = cur.fetchone()
                print(f"  {table} : {loser}->{survivor} : {avant} lignes "
                      f"({supprimees} doublons supprimes, {redirigees} redirigees), reste {apres} (attendu 0)")
                assert apres == 0, "redirection incomplete"

        # gu_ressplg : le survivant a deja sa propre ligne (vote majoritaire) -> on supprime juste les perdants
        cur.execute(
            f"DELETE FROM gu_ressplg WHERE idress IN ({','.join(str(l) for l in losers)})"
        )
        print(f"  gu_ressplg : {cur.rowcount} lignes des perdants supprimees")

        # desactivation des intervt perdants (pas de suppression), note dans observations
        for loser in losers:
            cur.execute(
                "UPDATE intervt SET desactive=1, "
                "observations=CONCAT(COALESCE(observations,''), "
                "'\\nFusionne vers code %s le 2026-12-02 (doublon import LogePlan).') "
                "WHERE code=%s",
                (survivor, loser),
            )
        print(f"  intervt : {len(losers)} codes desactives ({losers})")

    conn.commit()
    print("\nCommit effectue.")

    # verification finale globale
    cur.execute(
        "SELECT code, desactive FROM intervt WHERE code IN (%s)"
        % ",".join(str(l) for pair in CLUSTERS for l in pair[1])
    )
    print("Etat final desactive des perdants :", cur.fetchall())

    cur.close()
    conn.close()


if __name__ == "__main__":
    main()
