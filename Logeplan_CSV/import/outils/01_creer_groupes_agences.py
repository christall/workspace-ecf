"""Cree un groupe g_user (idtpgu=1, droits 2111/2211) par agence n'en ayant encore aucun,
lie via g_user_agences. Idempotent : relisible tel quel sur un 2e import (ignore les
agences deja liees a un groupe existant, quel que soit son idguser). Cf. PLAN-IMPORT-
GPLEARN.md §5.2 bis d.
"""
import sys
sys.path.insert(0, "/workspace/Logeplan_CSV/import")
from lib import db

tconn = db.target_conn()
tcur = tconn.cursor()

tcur.execute("SELECT code, nom FROM agences ORDER BY code")
agences = tcur.fetchall()

tcur.execute("SELECT idguser, agence FROM g_user_agences")
deja_lies = {agence for _, agence in tcur.fetchall()}
print(f"Agences déjà liées à un groupe : {deja_lies}")

crees = []
for code, nom in agences:
    if code in deja_lies:
        print(f"  {code} ({nom}) : déjà un groupe existant -> ignoré")
        continue
    nom_groupe = nom.strip()
    tcur.execute("INSERT INTO g_user (idtpgu, nom) VALUES (1, %s)", (nom_groupe,))
    idguser = tcur.lastrowid
    tcur.execute("INSERT INTO g_user_agences (idguser, agence) VALUES (%s, %s)", (idguser, code))
    tcur.executemany("INSERT INTO dts_gu (idguser, iddroit) VALUES (%s, %s)",
                      [(idguser, 2111), (idguser, 2211)])
    tconn.commit()
    crees.append((idguser, code, nom_groupe))
    print(f"  {code} ({nom_groupe}) -> groupe idguser={idguser} créé")

print(f"\n{len(crees)} groupes créés.")
tcur.close()
tconn.close()
