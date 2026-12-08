"""Version générique du script de fusion des doublons formateurs (cf. l'ancien
00_fusion_doublons_formateurs.py, qui documentait lui-même ne pas être rejouable tel quel :
ses CLUSTERS étaient figés sur les codes intervt du 1er run). Détecte les clusters et choisit
le survivant dynamiquement à chaque exécution, selon la méthode générique de
PLAN-IMPORT-GPLEARN.md §5.2 bis (b) : survivant = le code avec le plus d'activité réelle
(plg_ress > age_ress > rien), code le plus petit en cas d'égalité stricte. Exclut les
ressources non-humaines et les doublons de nom/prénom vides (bookkeeping, pas des doublons de
personne — vérifié manuellement avant toute fusion, jamais fusionné automatiquement).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "vendor"))
import pymysql

CONN = dict(host="192.168.1.130", port=3306, user="proc_stock", password="cXA6UI8QuEb8n48",
            database="gp3301", charset="latin1")

TABLES = [
    ("age_ress", "idress", ["agence"]),
    ("heures_saisies", "idress", ["date", "agence", "famille", "elem_paye"]),
    ("plg_ress", "ress", ["idplgarg"]),
    ("plg_ress_x", "idress", ["idplgarg"]),
]


def detect_clusters(cur):
    cur.execute(
        "SELECT UPPER(TRIM(nom)) n, UPPER(TRIM(IFNULL(prenom,''))) p, GROUP_CONCAT(code) codes "
        "FROM intervt WHERE !desactive AND type=1 AND TRIM(IFNULL(nom,''))<>'' "
        "GROUP BY 1,2 HAVING COUNT(*)>1"
    )
    clusters = []
    for nom, prenom, codes_csv in cur.fetchall():
        codes = [int(c) for c in codes_csv.split(",")]
        clusters.append((nom, prenom, codes))
    return clusters


def choisir_survivant(cur, codes):
    scored = []
    for code in codes:
        cur.execute("SELECT COUNT(*) FROM plg_ress WHERE ress=%s", (code,))
        (n_plg,) = cur.fetchone()
        cur.execute("SELECT COUNT(*) FROM age_ress WHERE idress=%s", (code,))
        (n_age,) = cur.fetchone()
        scored.append((code, n_plg, n_age))
    # priorité : plg_ress desc, age_ress desc, code asc (plus petit en cas d'égalité stricte)
    scored.sort(key=lambda t: (-t[1], -t[2], t[0]))
    return scored[0][0], [c for c, _, _ in scored[1:]], scored


def main():
    conn = pymysql.connect(**CONN)
    cur = conn.cursor()

    clusters_bruts = detect_clusters(cur)
    print(f"{len(clusters_bruts)} clusters détectés (hors noms vides).")

    for nom, prenom, codes in clusters_bruts:
        survivor, losers, scored = choisir_survivant(cur, codes)
        print(f"\n=== {nom} {prenom} : codes={codes} -> survivant={survivor} perdants={losers} "
              f"(scores plg_ress/age_ress : {scored}) ===")

        for table, rescol, keycols in TABLES:
            keyjoin = " AND ".join(f"a.{k}=b.{k}" for k in keycols)
            for loser in losers:
                cur.execute(f"SELECT COUNT(*) FROM {table} WHERE {rescol}=%s", (loser,))
                (avant,) = cur.fetchone()
                if avant == 0:
                    continue
                cur.execute(
                    f"DELETE a FROM {table} a JOIN {table} b ON {keyjoin} "
                    f"WHERE a.{rescol}=%s AND b.{rescol}=%s",
                    (loser, survivor),
                )
                supprimees = cur.rowcount
                cur.execute(f"UPDATE {table} SET {rescol}=%s WHERE {rescol}=%s", (survivor, loser))
                redirigees = cur.rowcount
                cur.execute(f"SELECT COUNT(*) FROM {table} WHERE {rescol}=%s", (loser,))
                (apres,) = cur.fetchone()
                print(f"  {table} : {loser}->{survivor} : {avant} lignes "
                      f"({supprimees} doublons supprimés, {redirigees} redirigées), reste {apres} (attendu 0)")
                assert apres == 0, "redirection incomplète"

        if losers:
            cur.execute(
                f"DELETE FROM gu_ressplg WHERE idress IN ({','.join(str(l) for l in losers)})"
            )
            print(f"  gu_ressplg : {cur.rowcount} lignes des perdants supprimées")

            for loser in losers:
                cur.execute(
                    "UPDATE intervt SET desactive=1, "
                    "observations=CONCAT(COALESCE(observations,''), "
                    "'\\nFusionné vers code %s le 2026-12-07 (doublon import LogePlan, rejeu).') "
                    "WHERE code=%s",
                    (survivor, loser),
                )
            print(f"  intervt : {len(losers)} codes désactivés ({losers})")

    conn.commit()
    print("\nCommit effectué.")
    cur.close()
    conn.close()


if __name__ == "__main__":
    main()
