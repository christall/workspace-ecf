---
name: import-logeplan-gp3301-bordeaux
description: "Chantier d'importation de l'export LogePlan ECF CESR 33 dans la base GPLearn gp3301 — livrables, statut, décisions en attente"
metadata:
  node_type: memory
  type: project
  originSessionId: 87576063-51c5-4d02-8071-ab3ca7130a96
  modified: 2026-11-30T10:50:13.944Z
---

# Chantier import LogePlan → gp3301

**Démarrage 30/11/2026.** Export CSV de LogePlan (4D) d'ECF CESR 33 (Gironde, 9 agences, 44 840 élèves,
45 446 contrats, historique depuis 1998) → à importer dans GPLearn gp3301 (Bordeaux, base vierge
recréée le 26/11/2026 depuis gp3701 Tours — cf. [[project_gp3301_base_vierge]]).

## Livrables (30/11/2026)

- `/workspace/Logeplan_CSV/MCD-LOGEPLAN.md` — cartographie complète du modèle LogePlan
  (170 CSV, 209 tables au dictionnaire, relations vérifiées sur données, conventions techniques).
- `/workspace/Logeplan_CSV/PLAN-IMPORT-GPLEARN.md` — plan d'importation détaillé (12 étapes,
  correspondances table à table, points durs, vérifications).
- Données brutes : `/workspace/Logeplan_CSV/Les Tables migration/` (170 CSV, ~2,3 Go, UTF-8-sig, `;`).

## Faits structurants (vérifiés)

- Pas de table « contrat » dans GPLearn (`contrats` = scans signés) ; contrat LogePlan → tiers enrichi + mapping.
- `factures.numero`/`reglts.numero` sont PK GPLearn ; numéros LogePlan non uniques → renumérotation.
- 88/154 codes produits LogePlan font 5 caractères (limite GPLearn = 4) → table de mapping de codes.
- gp3301 = référentiels Tours (agence « 3301 Bordeaux » en conflit avec LogePlan 3301 Carbon Blanc ;
  70 produits Tours à remplacer ; familles=52 B, 61 A1, 65 A2…).
- Champs Image 4D (photos) exclus de l'export ; gestion_document = métadonnées sans fichiers.
- Intégrité référentielle LogePlan bonne ; orphelins = parents supprimés ; FK non renseignées = `0` ;
  hotesse fictive = 99999.
- Recette MySQL accessible (192.168.1.130, proc_stock). Conteneur : pas de pdo_mysql/pymysql →
  programme d'import prévu en **Python 3.11 + venv pymysql durable** dans `Logeplan_CSV/import/.venv`.

## Ticket Jira

**ECT-498** « Import LogePlan ECF CESR 33 → GPLearn gp3301 (Bordeaux) » — projet ECT, Tâche,
Epic ECT-12 « GP LEARN », sprint actif 5449, assigné Christophe Alléon, labels gp3301+logeplan.
Créé le 30/11/2026.

## Décisions 7.1–7.10 actées le 30/11/2026

- 7.1 agences = les 9 agences CSV (ligne gp3301 existante supprimée ; ré-affecter intervt/modeles/user qui pointent 3301).
- 7.2 renumérotation validée ; doublons expliqués (compteur `<<<<` fin 2021→2023, avoirs, compteurs réinitialisés, contrats « argan »).
- 7.3 + 7.10 classeur `Logeplan_CSV/import/correspondances_logeplan_gplearn.xlsx` (8 feuilles) :
  105 produits réutilisés / 49 créés, permis/filières/familles mappés — à soumettre à Guillaume.
- 7.4 mdp initial commun pour les nouveaux users uniquement ; chiffrement = fonction stockée `fencrypt(pwd, length(pwd), 1, 4)` (présente dans gp3301) ; les 4 users existants non touchés.
- 7.5 aucun fichier/photo dans l'export (métadonnées seules) → import métadonnées + liens ; récupération fichiers = export complémentaire éventuel.
- 7.6 exam_idage = agence majoritaire.
- 7.7 pédago RC + conventions FP reportés (échange à prévoir) ; chaîne conventions GPLearn NON fonctionnelle (signalé par Christophe).
- 7.8 on importe : test_code → plg_arg horsfact + plgtiers + res_ex ; ANNULATION_PLANNING → table `z_lp_annulation_planning` ; Relance_eleve → `z_lp_relances_eleve` + mémo `t_mem_relances`.
- 7.9 tables gp3301 en latin1 → conversion UTF-8→latin1 journalisée, galop d'essai puis 2e import ajusté.
- gp3301 recopiée de prod le 30/11 : 17 intervt, 4 users, 58 modeles, 70 produits, 0 tiers/factures.
- reglts.type = lettres : C chèque, E espèces, B CB, V virement, R remboursement, I impayé, H chèque HP.
- Bibliothèques : `Logeplan_CSV/import/vendor/` (openpyxl + pymysql, pip --target durable).

## Prochaines étapes

1. Christophe soumet le classeur Excel à Guillaume (7.10 + produits 7.3).
2. Échange RC/FP avec Christophe (7.7).
3. Écrire le programme d'import (12 étapes + rapports de contrôle).
4. 1ère importation de test dans gp3301, vérifications GPLearn (chiffres + applicatif).
5. Jeu de données actualisé → importation définitive.
