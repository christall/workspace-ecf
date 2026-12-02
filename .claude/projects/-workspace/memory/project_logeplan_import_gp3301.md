---
name: import-logeplan-gp3301-bordeaux
description: "Chantier d'importation de l'export LogePlan ECF CESR 33 dans la base GPLearn gp3301 — livrables, statut final, décisions en attente pour le 2e import"
metadata:
  node_type: memory
  type: project
  originSessionId: 87576063-51c5-4d02-8071-ab3ca7130a96
  modified: 2026-12-02T15:43:02.917Z
---

# Chantier import LogePlan → gp3301

**Démarrage 30/11/2026 ; les 12 étapes du plan écrites et exécutées le 01/12/2026** (galop
d'essai, sur demande explicite de Christophe : « fais-le avec la correspondance que tu as
définie, on utilisera celle revue par Guillaume pour un autre run »). Export CSV de LogePlan
(4D) d'ECF CESR 33 (Gironde, 9 agences, 44 840 élèves, 45 446 contrats, historique depuis 1998)
→ importé dans GPLearn gp3301 (Bordeaux, base vierge recréée le 26/11/2026 depuis gp3701 Tours
— cf. [[project_gp3301_base_vierge]]).

## Livrables

- `/workspace/Logeplan_CSV/MCD-LOGEPLAN.md`, `PLAN-IMPORT-GPLEARN.md` (plan 12 étapes),
  `import/correspondances_logeplan_gplearn.xlsx` (8 feuilles, **toujours à soumettre à
  Guillaume** — ce run utilise la version non validée).
- **`/workspace/Logeplan_CSV/import/`** : programme Python réel (`lib/` : config.py/db.py/
  staging.py/xlsx.py ; `steps/step01..step12_*.py` + `_resume_step08_pass3.py`) — tracké par
  le dépôt workspace-ecf (committé nulle part encore, Christophe valide avant commit).
  Rapports texte dans `import/rapports/*.log` (gitignoré). Staging MySQL jetable
  `import_logeplan` sur la recette (map_*/xref_*/ctrl_* — reset via `lib.staging.reset_staging()`).
- Pas de venv réel : libs (`pymysql`, `openpyxl`) en `pip --target` dans `import/vendor/`
  (gitignoré), chargées via `sys.path.insert` dans `lib/config.py`. `.env` gitignoré
  (identifiants DB + `NEW_USER_PWD` généré, jamais affiché).

## État final au 01/12/2026 — 12/12 étapes exécutées et vérifiées sur gp3301 (recette)

| Étape | Résultat vérifié |
|---|---|
| 1. Référentiels | 9 agences, 113 produits (70+43), xrefs TVA/permis/filières/familles/règlements |
| 2. Eleves→tiers | 44 840/44 840 |
| 3. Moniteur/Admin→intervt/user | 179 intervt, 247 users (4 préservés+243 créés) |
| 4. Devis→devis/ldevis | 1 836 + 42 489 lignes |
| 5. Factures→factures/lfacture | 276 205 + 991 483 lignes |
| 6. Encaissements→reglts | 163 911/167 436 (orphelins journalisés) |
| 7. Examens→examen | 12 893/12 893 |
| 8. Planning→plg_arg/plg_ress | 1 364 187 créneaux (dont 34 447 test_code) + 649 572 ressources |
| 8c. aff_plg_lfac (rattachement élève↔créneau) | 1 443 809/1 475 528 (97,9 %) |
| 9. res_ex + test_code | 50 048 résultats + 34 447/34 753 test_code ; antec_exam SANS OBJET (resultats_agence_exam n'a pas d'id_eleve) |
| 10. Heures_moniteur/km_aac | 22 229/22 404 semaines ; 90 050/90 372 trajets AAC |
| 11. ANTS/documents | 7 361/7 361 ANTS (100%) ; 90 762/90 762 documents (100%, 90 754 rattachés) |
| 12. Contrôles finaux | voir ci-dessous |

Détail complet, décisions d'implémentation et anomalies : commentaires Jira ECT-498 du 01/12/2026
(id 78204, 78209, 78224, 78234) + `import/rapports/*.log`.

## Bug trouvé et corrigé pendant l'étape 12 (contrôles finaux) : montant HT recalculé au taux par défaut

L'écart HT (292 332 €) était bien plus grand que l'écart TTC (1 724 €) sans que les lignes
ignorées (58) ne l'expliquent. **Cause** : le trigger `Tlfacture_bi`/`Tlfacture_bu` recalcule
**toujours** `montht = montttc / (1+taux_tva/100)` via `lfacture.ctva` — jamais renseigné par
l'import (`Lig_facture_contrat` n'a pas de colonne `id_tva`). Sans `ctva`, repli sur un taux
**par défaut de 20%**, faux sur 32% des lignes (317 615/991 483). **Corrigé** : `ctva` rempli
depuis `produits.ctva` (113/113 produits déjà correctement taxés dans gp3301), `montht`
recalculé (trigger suspendu/restauré à l'identique pour la performance, même mécanisme que les
autres triggers de clôture). Écart résiduel 137 583 € (codes produit/TVA non résolus, -53%).
**Leçon pour le 2e import** : si une source de TVA par ligne existe un jour, la renseigner dès
l'INSERT évite ce correctif a posteriori.

## Résumé des 3 catégories de problèmes rencontrés (hors métier LogePlan)

1. **114 fonctions stockées gp3301 en `CHARSET utf8mb4`** au lieu de `latin1` — cause élucidée :
   `applisWeb/bddTools` (action `trt_file`, qui rejoue `scripts-sql/GPLearn/*.sql`) construit sa
   commande `mysql` sans `--default-character-set` ; corrigé dans `bddData.php` (demande
   explicite de Christophe). Détail complet : [[project_gp3301_base_vierge]].
2. **2 triggers de clôture rencontrés** (`Tfactures_bi`/`Taff_plg_lfac_bi`/`Tlfacture_bu`,
   famille `options.autoriser_facturation_avant_date_jour` + `cloture_production`/
   `cloture_facturation`) — basculés pendant les écritures historiques puis remis à l'état
   d'origine à chaque fois, jamais laissés en 'on'.
3. **Erreurs de process corrigées en cours de route** : relance sans revérifier les compteurs
   (258 000 factures dupliquées), mauvaise clé de jointure planning (1 475 528 plg_arg
   individuels au lieu du rattachement collectif), AUTO_INCREMENT qui ne redémarre pas après un
   DELETE (idplgarg individuels mal recalculés une 2e fois). Toutes trouvées et corrigées par
   vérification des compteurs avant de continuer — jamais supposé qu'un script avait fonctionné
   sans recompter.

## Ticket Jira

**ECT-498** « Import LogePlan ECF CESR 33 → GPLearn gp3301 (Bordeaux) » — Epic ECT-12,
sprint actif, assigné Christophe Alléon. 4 commentaires détaillés du 01/12/2026
(id 78204, 78209, 78224, 78234).

## Suite 02/12/2026 — groupes agence + rattachement formateur↔agence (gu_ressplg)

Demande distincte (pas de ticket Jira dédié) : créer un groupe utilisateur par agence et y
rattacher les formateurs pour filtrer les ressources visibles dans le planning
(`gu_ressplg`, lu par `BackOffice/guser_plgress.php` via `sql/params.sql.php:aSqlRess_RessPlg`).

- **9 groupes agence** (`g_user` idtpgu=1) : 8 créés (idguser 113-120, droits 2111/2211,
  liés via `g_user_agences`). Groupe 105 « EYSINES » **relié à 3308** le 02/12 sur confirmation
  explicite de Christophe (était lié par erreur à 3301) — coexiste maintenant avec le groupe
  116 « ECF EYSINES B » sur la même agence, **pas fusionnés entre eux** (non demandé). Groupe
  111 « BUREAU » (sans agence liée) toujours non résolu.
- **Bug PHP8.5 trouvé et corrigé** dans `guser_plgress.php` (fatal "Attempt to assign
  property on null" → erreur 500) — **ticket créé : ECT-508** (Epic ECT-476). Corrigé en
  local, non commité.
- **Rattachement des 162 formateurs importés par LogePlan** : agence dérivée par **vote
  majoritaire** des `tiers.agenceresp` des élèves de leur planning (`aff_plg_lfac`), pas
  depuis `intervt.agence_def` — **ce champ est non significatif pour ces 162** : toujours
  égal à `3308` (repli uniforme `AGENCE_REAFFECTATION_3301`, jamais un vrai id par moniteur
  — `Moniteur.csv.id_agence_defaut` est vide/0 pour tous, LogePlan n'a historiquement jamais
  tracké d'agence par moniteur sur CESR 33 mono-site avant la scission en 9 agences GPLearn).
  Script : `/root/.claude/jobs/e7eebc01/tmp/assoc_formateur_agence.py` (hors `import/steps/`) ;
  rapport : `import/rapports/gu_ressplg_association_agence.log`. **Méthode consignée dans
  `PLAN-IMPORT-GPLEARN.md` § 5.2 bis + étapes 13-14** pour le 2e import (Christophe a demandé
  que toute action de ce type soit documentée pour être rejouée).
  - 113 moniteurs via vote majoritaire planning (confiance moyenne 80%, médiane 84% ;
    18 sous 65%, dont 2 vrais cas limites 53-65% à l'œil si besoin : MULLE Jessica (329),
    LOUTON Matthieu (401)).
  - 8 via repli `age_ress` (`agence_moniteur.csv`, signal LogePlan réel) quand pas de
    planning du tout.
  - 36 sans aucune donnée → défaut 3308, **dont 22 avec nom/prénom totalement vides** et
    1 "ALLA" sans prénom — probablement des fiches creuses, à ignorer ou purger (décision
    Christophe, non supprimées).
  - **Correction du 02/12 : `tri` laissé NULL sur toutes mes lignes `gu_ressplg`** → les
    cochés ne remontaient plus en tête de liste (l'écran trie par `tri` avant `nom`, détecté
    par Christophe sur l'écran Talence). Corrigé : `tri` séquentiel (1000+) assigné par groupe.
  - **Filtre activité sur EYSINES B (116) uniquement**, sur confirmation explicite de
    Christophe : d'abord ≥2025 (129→53), puis resserré à **≥2026** (53→**37**) le même jour.
    **Pas étendu aux 5 autres groupes** — simulé avant d'agir : le même seuil viderait
    Eysines Moto (117, agence **active** 3309) à 0, et réduirait les autres à 0-2 ; décision
    à reprendre séparément si besoin. État final par groupe (02/12, après fusion doublons ET
    filtre) : EYSINES B (116)=**37**, MERIGNAC (115)=6, TALENCE (120)=5, PESSAC (118)=2,
    BLANQUEFORT (119)=2, EYSINES MOTO (117)=1 — 0 sur CESR(113)/SECURITE ROUTIERE(114)/
    CARBON BLANC(pas de groupe). Seuil = `MAX(plg_arg.date)` via `plg_ress`, requête
    reproductible dans le rapport.
  - **Secrétaires/administratifs** : leur planning LogePlan (`admin_produit_plannif`,
    33 772 lignes) **a bien été importé** (100%, `plg_arg.iduser` ← leur `user.iduser`,
    étape 8 pass 2) mais sans `plg_ress` — invisible dans l'écran `guser_plgress.php` qui ne
    filtre que les ressources `intervt`. Cohérent avec la décision du plan (Administratifs →
    `user` seulement, jamais `intervt`), pas un oubli de cette étape-ci.
  - Les 17 moniteurs pré-existants (106-123, groupes 105/107/111) **non touchés**.

### Fusion des doublons de formateurs — faite le 02/12/2026 (sur demande explicite de Christophe)

Scan exhaustif (pas juste les 5 vus en construisant la table d'agence) par
`UPPER(TRIM(nom)),UPPER(TRIM(prenom))` sur les 179 intervt type=1 actifs → **7 clusters réels**
(vs 5 repérés initialement — AISSAOUI MARIE et MOREAUX MARC manquaient) :
ABTROUN MALEK (×3), AISSAOUI MARIE (×2), MILLEPIED KARINE (×2), MOREAUX MARC (×2),
PINAULT-AGNEKETHOM ISABELLE (×3), PORTENGUEN CELINE (×2), THIMOTHEE OLIVIER (×4).
Script : `/root/.claude/jobs/e7eebc01/tmp/fusion_doublons_formateurs.py`. Survivant = code
avec le plus d'activité réelle (`plg_ress` > `age_ress` > rien) — **pas** le premier code du
cluster (MOREAUX et THIMOTHEE avaient chacun 2 codes avec une vraie activité à fusionner, pas
juste un survivant + des coquilles vides). Tables redirigées (trouvées par scan
`information_schema` de toutes les colonnes `idress`/`ress`/`mono` de gp3301 — 27 candidates,
4 avec des lignes réelles) : `age_ress`, `heures_saisies`, `plg_ress`, `plg_ress_x` ;
`gu_ressplg` des perdants supprimé (survivant déjà pourvu) ; `intervt` des 11 perdants
**désactivé** (jamais supprimé), note dans `observations`. Vérifié compteur=0 sous chaque code
perdant après redirection, aucun échec. `intervt` actifs type=1 : 179→168.
**Distinct des ressources non-humaines** (ne pas fusionner, ne pas confondre) : 5 "ANCIEN MONO
POUR TRANSFERT xxxx" (placeholders de transfert, exclus de `gu_ressplg`), 1 "SIMULATEUR HEURE"
(machine, exclu), mais "EVAL"/"TGD <agence>" et "SIMU1"/"SIMU2" sont des **ressources
légitimes** (évaluation/simulateur par agence, vraie activité planning) — laissées telles
quelles, pas fusionnées, pas exclues.

**Scripts ponctuels déplacés dans `import/outils/`** (étaient dans le tmp éphémère du job,
auraient été perdus) : `00_fusion_doublons_formateurs.py`, `01_creer_groupes_agences.py`
(idempotent, rejouable tel quel), `02_assoc_formateur_agence.py` — les 2 derniers ne sont
**pas** blindement rejouables (codes/idguser figés sur ce run), la méthode générique reste
la référence § 5.2 bis. `PLAN-IMPORT-GPLEARN.md` §8 renuméroté : 13=stages, 14=stages
ponctuels (ci-dessous), 15=fusion doublons, 16=groupes/gu_ressplg.

## Bug `lfacture.forfait` — corrigé le 02/12/2026 (signalé par Christophe)

Les 991 483 lignes `lfacture` importées étaient **toutes** restées à `forfait=0` (légende
réelle trouvée dans `module_facturation/divs.php` : 0=Facturation directe, 1=Facturation
d'avance, 2=Facturation de planning) — `step05_factures.py` n'écrivait pas cette colonne.
Corrigé : `forfait=1` sur les **770 349 lignes** ayant un vrai rattachement planning
(`aff_plg_lfac`), `0` conservé sur les 221 134 restantes. Vérifié : somme montht/montttc
identique avant/après (le trigger `Tlfacture_bu` recalcule montht au passage, aucune dérive).
**Correctif reporté dans `step08c_aff_plg_lfac.py`** (seul endroit possible : `aff_plg_lfac`
n'existe pas encore à l'étape 5) — le 2e import n'aura pas besoin d'un correctif a posteriori.

## Étape 13 — Stages (`step13_stages.py`), implémentée le 02/12/2026 (différée au 1er run)

Christophe a demandé d'implémenter la chaîne `plg_arg/plg_stg/stg_elv` restée vide (la vue
`plgtiers` = UNION facturation (`aff_plg_lfac`, alimentée) + stage (`plg_stg`/`stg_elv`, vide
car `stage` n'avait jamais été peuplé — différé décidé le 30/11, pas un oubli).
**Périmètre** : `Formation_base.type_stage='CONDUITE'` = 10 formations sur 132 (STAGE AM,
MOTO ×2, VOITURE/AAC, PASSERELLE A2, POST-PERMIS...) ; les autres (TRADI/MODULE) sont déjà
dans `plg_arg` via `step08_planning.py`, pas concernées.
Résultat vérifié : **4 537 `stage`** (5 sans date exclues), **12 373 `plg_arg`+`plg_stg`**
(1 par jour calendaire du créneau, pas de détail horaire dans la source → hdeb/hfin NULL,
horsfact=1), **6 224 `stg_elv`** (6 437 inscriptions valides dans `resa_form_plannif`, 204
doublons dédupliqués par la clé, 9 élèves non résolus). Vérifié en base : des stages
**futurs** (2027) avec élèves réels existent (pas que de l'historique).
**Simplifications assumées, pas de valeur inventée** : `stage.tarif`/`idmodele` NULL
(tarification `modeles`/`lmodele` différée, aucun prix fiable disponible) ;
`stage.id_type_stage` NULL (pas de mapping fiable catalogue GPLearn ↔ 10 formations
CONDUITE) ; `jour_exclusion` (quasi toujours 0, 25 860/26 050) ignoré.

## Étape 14 — Stages "ponctuels" (`step14_stages_ponctuels.py`) — ⚠️ CRITIQUE, découvert le 02/12/2026

Christophe a repéré qu'un créneau était rattaché à son élève par la facturation (`aff_plg_lfac`)
mais pas par `plg_stg`/`stg_elv`, et a demandé d'explorer le MCD réel (pas la mémoire déjà en
place, insuffisante sur ce point) — [[references/mcd_gplearn]] à enrichir. **Root cause** :
`FListeElevesPlg(idplgarg)` (fonction appelée par l'écran planning réel,
`Planning/sql/planning.sql.php`) lit **uniquement** `plg_stg JOIN stg_elv`, jamais
`aff_plg_lfac`. Dans l'appli, `Planning/sql/Enregistre.sql.php` (proc `PEnregistrePlg_ctr`)
crée un `stage` technique (`ponctuel=1`) + `plg_stg` + `stg_elv` à **chaque** enregistrement
de créneau via cet écran, indépendamment de la facturation. **Sans ce mécanisme, tout le
planning importé (1,36M créneaux) s'affichait sans élève dans l'écran réel**, malgré
`aff_plg_lfac` correct — piège où une décision de la refonte future (`analyse-refonte/
07-mcd-unifie.md` D4 : "stage ponctuel n'a aucune info métier propre, supprimé dans la
cible") a failli me faire conclure à tort que ce n'était pas nécessaire pour l'**existant** —
Christophe a corrigé : D4 parle du futur, l'existant en dépend réellement (confirmé par la
lecture de `FListeElevesPlg`).

**Résultat final vérifié** (intégrité 0 orphelin/0 lien cassé/0 manquant) : **1 156 038
stage(ponctuel=1)** + **1 167 875 plg_stg** + **1 450 003 stg_elv**, couvrant les 1 155 502
idplgarg distincts avec aff_plg_lfac. Vérifié end-to-end sur le créneau 3334896
(initialement signalé) : `FListeElevesPlg()` renvoie maintenant Carlos DOMENECH.

**3 pièges majeurs rencontrés en l'exécutant, documentés dans le script pour ne pas les
reproduire** :
1. `executemany()` Python même en lots de 5000 = ~50-80 lignes/s (des heures pour 1,15M
   lignes). Remplacé par du 100% SQL serveur (`ROW_NUMBER()` dans une table temporaire +
   `INSERT...SELECT` massifs) = quelques secondes à quelques minutes.
2. **Trigger `Tstg_elv_ai`** (AFTER INSERT sur `stg_elv`) appelle `P_maj_date_eval_()` par
   ligne (recalcul pédagogique coûteux) → ~25-30 min sans précaution pour 1,15M lignes.
   **Coupe-circuit prévu par l'appli** : `SET @_enrplg_pas_de_blagues_=1;` avant l'INSERT.
   Conséquence assumée : `tiers.date_eval` non recalculé pour l'import (cohérent avec la
   pédagogie différée, décision 7.7).
3. Une connexion MySQL tuée côté client (`TaskStop`) a continué côté serveur et fini par
   committer en double (15 000 stage/plg_stg dupliqués) — même piège déjà documenté ailleurs
   dans ce chantier pour les écritures historiques longues. Script final rendu idempotent
   (se nettoie et se complète tout seul à chaque rejeu).

## Décisions 7.1–7.10 actées le 30/11/2026 (statut après le run)

- 7.1 agences = les 9 agences CSV ; ré-affectation 3301→3308 **appliquée par défaut**
  (`lib/config.py:AGENCE_REAFFECTATION_3301`), à confirmer.
- 7.2 renumérotation via AUTO_INCREMENT gp3301, numéro LogePlan conservé en libelle `[LP ...]`.
- 7.3 + 7.10 classeur Excel (8 feuilles) : 105 produits réutilisés / 49 créés (43 effectivement
  créés après dédup) — **toujours à soumettre à Guillaume, ce run utilise la version non
  validée**. 2 écarts trouvés : code `MSRE` proposé en réutilisation mais absent de gp3301 ;
  mapping TVA incomplet (id_tva=5/20% absent du classeur, complété depuis `famille_tva.csv`).
- 7.4 mdp initial commun (généré, dans `.env` gitignoré, jamais affiché) ; 4 users existants
  détectés par nom+prénom (piège : nom seul insuffisant, 2 « ABDALLAH CORNET » distinctes).
- 7.5 documents : métadonnées seules importées (décision actée), aucun fichier réel disponible.
- 7.6 exam_idage = agence majoritaire (implémenté).
- 7.7 pédago RC + conventions FP — **toujours reportés, échange à prévoir avec Christophe**.
- 7.8 test_code/ANNULATION_PLANNING/Relance_eleve : test_code fait (étape 9) ;
  ANNULATION_PLANNING et Relance_eleve **non traités** (hors périmètre de ce run).
- 7.9 conversion UTF-8→latin1 journalisée (`lib/db.py:clean_latin1`, staging `ctrl_encodage`).
- reglts.type : mapping réel reconstruit via `reglement_agence.id_reglement` →
  `Reglement.libelle_reglement` → classeur 08-Reglements (chaîne à 2 niveaux, pas documentée
  dans le plan initial).

## Différé, hors périmètre de ce galop d'essai (sans impact sur les montants déjà importés)

Lettrage factures↔reglts, `reglts.banque`, `modeles`/`lmodele`/`tarifs_apf`, `previ_exam`,
`ANNULATION_PLANNING`, `produit_plannif`→`stage`, table `contrats` (pas de signataire
identifiable dans l'export), `Relance_eleve`, pédagogie RC, conventions FP.

## Prochaines étapes

1. **Vérification applicative par Christophe dans GPLearn** (connexion gp3301, dossiers
   élèves, planning, factures, remise en banque) — n'a pas encore eu lieu.
2. Christophe soumet le classeur Excel à Guillaume (7.3/7.10) ; échange RC/FP (7.7).
3. **2e import définitif** : rejouer le même programme (`Logeplan_CSV/import/steps/`) avec
   le classeur corrigé par Guillaume, après sauvegarde de gp3301 et purge du staging
   (`lib.staging.reset_staging()` + TRUNCATE des tables métier — la rejouabilité complète
   n'a pas été testée dans ce run, à vérifier avant le 2e passage).
4. Groupe 105 « EYSINES » relié à 3308 (02/12, fait) ; groupe 111 « BUREAU » (sans agence)
   **toujours non résolu**, 2 vrais utilisateurs dessus, décision Christophe en attente.
5. Doublons de formateurs : les 7 clusters trouvés ont été fusionnés (02/12). Reste la
   décision sur les ~23 fiches moniteur creuses/non-humaines (noms vides, "ALLA") — purger
   ou laisser, décision Christophe.
6. ECT-508 (bug PHP8.5 `guser_plgress.php`) : correctif en local à committer/déployer.
