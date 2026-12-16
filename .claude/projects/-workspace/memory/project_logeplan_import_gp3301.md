---
name: import-logeplan-gp3301-bordeaux
description: "Chantier d'importation de l'export LogePlan ECF CESR 33 dans la base GPLearn gp3301 — livrables, statut final, décisions en attente pour le 2e import"
metadata:
  node_type: memory
  type: project
  originSessionId: 87576063-51c5-4d02-8071-ab3ca7130a96
  modified: 2026-12-16T10:56:56.637Z
---

# Chantier import LogePlan → gp3301

**Démarrage 30/11/2026 ; les 12 étapes du plan écrites et exécutées le 01/12/2026** (galop
d'essai, sur demande explicite de Christophe : « fais-le avec la correspondance que tu as
définie, on utilisera celle revue par Guillaume pour un autre run »). Export CSV de LogePlan
(4D) d'ECF CESR 33 (Gironde, 9 agences, 44 840 élèves, 45 446 contrats, historique depuis 1998)
→ importé dans GPLearn gp3301 (Bordeaux, base vierge recréée le 26/11/2026 depuis gp3701 Tours
— cf. [[project_gp3301_base_vierge]]).

## Vérification applicative du 08/12/2026 (Christophe, dans GPLearn) — plusieurs fils

- **Base partagée `gp_services_cerca`** : `gp3301.options.cle='base_planning_resa'` (valeur
  `gp_services_cerca`) fait basculer plusieurs écrans Stages (`places_stage_resa.sql.php`,
  `eleves_stage_resa.sql.php`, `options_stage_resa.sql.php`, `charger1stage_resa.php`,
  `Stages/sql/recherche.sql.php` — donc la recherche de stage elle-même) vers une base
  **partagée entre agences CERCA**, totalement indépendante de `gp3301` (ses propres
  `stage`/`plc_stg`/`g_user`, idstage dans les 100 millions, AUTO_INCREMENT=100006367 au
  08/12 — système actif réseau-wide). Le groupe "Classes virtuelles" (`idguser=19,
  idtpgu=2 'Fonction'`) que Christophe voyait n'est **pas** quelque chose créé par cet
  import — c'est une donnée préexistante de `gp_services_cerca`, utilisée par 144/149
  `plc_stg` de cette base (quasi le défaut universel). **Jamais modifié** `gp_services_cerca`
  (consigne explicite de Christophe : on ne touche pas à ce partage) — seule `gp3301.options`
  est éditable pour couper le lien si besoin (pas encore fait, décision en attente).
- **Erreur JS `stages.js:272` (`Cannot read properties of undefined (reading 'descript')`)**
  en ouvrant un stage "resa" (idstage 100005817) — piste identifiée mais pas creusée jusqu'au
  bout : `window.charger1Stage()` a un mécanisme `idstage` préfixé `"resa:"` pour router vers
  les bons endpoints `_resa` ; si ce préfixe n'est pas posé au bon moment (ex. depuis la liste
  de recherche fusionnée gp3301+gp_services_cerca), le chargement interroge gp3301 pour un
  stage qui vit dans gp_services_cerca → résultat vide → crash sur `data[0]["descript"]`.
  **Hypothèse plausible pour le tout premier symptôme signalé** ("GPLearn ne me permet pas de
  créer/modifier des stages") : si ce crash survient, `window.setStgFormEnabledState(true)`
  (ligne 460, pourtant appelée avant l'AJAX) pourrait être annulé par un rechargement ultérieur
  qui plante — **pas vérifié jusqu'au bout**, à reprendre si le symptôme persiste sur un vrai
  stage gp3301 (pas un stage resa).
- ✅ **Corrigé et exécuté — `plc_stg` manquant sur les vrais stages gp3301** : les 4 537 vrais
  stages (ponctuel=0) avaient bien leurs élèves (stg_elv/plg_stg, correctif du 07/12) mais
  aucune "place de stage" — jamais dans le périmètre de l'étape 13 (capacité/tarification
  différée). Nouveau script **`outils/03_places_stage.py`** (étape 17, PLAN §8) : 4 537
  `plc_stg` créées (idguser = groupe agence de `stage.agence`, nplaces = `MAX(plg_arg.
  nb_places)`), **6 224 `stg_elv.idguser`**
  mis à jour de 0 vers le groupe agence (nécessaire pour que `ninscr` compte réellement,
  jointure `stg_elv.idguser=plc_stg.idguser`). Vérifié sur stage 2 (EYSINES, 28 places, 2
  élèves) : `ninscr=2, NDispo=26` — exact. **Ne concerne pas** les stages ponctuels de
  l'étape 14 (1,15M, pas de notion de capacité pour un mécanisme d'affichage planning).
  ⚠️ **Correction du 08/12 (Christophe a eu raison de douter)** : 362 sessions sont sorties
  à `nplaces=NULL` au premier passage ; j'avais conclu trop vite "aucune capacité dans la
  source" en ne vérifiant que `capacite_eleve`. Le CSV a 3 autres colonnes de capacité
  (`capacite_eleve_prevue`, `capacite_fp`, `capacite_inscrit_eleve`) — `capacite_eleve_prevue`
  est non nulle et plausible (1-20) pour **183 des 362**. Corrigé : `plg_arg.nb_places`
  backfillé (380 lignes) + `plc_stg.nplaces` recalculé pour ces 183 ; `step13_stages.py` prend
  maintenant `capacite_eleve_prevue` en repli (jamais l'inverse — les deux diffèrent dans
  18,6 % des sessions où elles sont toutes deux renseignées, `capacite_eleve` reste
  prioritaire). **179 restent réellement sans capacité** (les 4 colonnes à 0) — vrai trou
  LogePlan, vérifié cette fois sur les 4 colonnes avant de conclure.
- **Décision en attente** : couper `base_planning_resa` (gp3301.options) temporairement pour
  travailler sur les vrais stages sans la confusion avec gp_services_cerca — proposé par
  Christophe, mécanisme identifié, pas encore exécuté (à confirmer si toujours utile
  maintenant que `plc_stg` existe pour les vrais stages).
- **Correction du même jour sur `capacite_eleve_prevue`** (Christophe a douté à raison de mon
  premier constat « aucune capacité dans la source ») : 183 des 362 sessions à `nplaces=NULL`
  récupérées (colonne CSV distincte, jamais lue initialement), `step13_stages.py` corrigé en
  repli. 179 restent un vrai trou (4 colonnes de capacité à 0, vérifié cette fois). Détail
  complet §5.2bis(i) de `PLAN-IMPORT-GPLEARN.md`.
- **Bug PHP8 sans rapport avec cet import, trouvé en test applicatif** : `$jdbgSql` initialisé
  à `null` puis écriture de propriété, régression propre à `php8.5_corrigée` (pas sur
  `recette`, vérifié) introduite par sa campagne de compat PHP8 du 24/10. 14 fichiers, même
  motif. **Ticket Jira ECT-520** (Epic ECT-476 PHP shell, sprint actif, assigné Christophe).
  **Résolu sans commit** : `recette-131` n'était pas un nom à choisir pour une branche forkée
  de `php8.5_corrigée` (ma première erreur) mais une branche EXISTANTE (la recette du fork
  php8.5) — après `git fetch origin` par Christophe, `origin/recette-131` s'est révélée déjà
  porteuse du correctif sur les 14 fichiers via son propre historique. `recette` n'a pas le
  bug et n'en a pas besoin (décision Christophe : fork PHP 7.4 en voie d'extinction). 2
  branches locales créées par erreur, supprimées, rien poussé. Reste à Christophe : faire
  récupérer le correctif par `php8.5-ECT-486` (merge/rebase depuis `recette-131`, pas un
  commit). Détail : `sources/GPLearn/CLAUDE.md` § Bug PHP8 `$jdbgSql = null`.

## Livrables

- `/workspace/Logeplan_CSV/MCD-LOGEPLAN.md`, `PLAN-IMPORT-GPLEARN.md` (plan 12 étapes),
  `import/correspondances_logeplan_gplearn.xlsx` (8 feuilles, **toujours à soumettre à
  Guillaume** — ce run utilise la version non validée).
  **15/12/2026** : `import/correspondances_logeplan_gplearn_v2_20261215.xlsx` créé à côté (original
  intact) — même 8 feuilles, + 4 colonnes sur 02-Produits (code/libellé CERCA proposé, confiance,
  justification) pour les 49 lignes `CRÉER` (43 codes distincts) qui n'avaient qu'un nouveau code
  sans correspondance proposée. Détail des propositions : famille IFP (12 codes, facturation interne,
  aucune correspondance réseau) et famille MOD1-6/TMOD/fractionnés (11 codes, programme pédagogique
  propre à ce centre) → `aucun` en bloc plutôt que du cas par cas ; `EVAB` → `EI` en confiance
  `fort` (incohérence probable du 1er passage : toutes les autres variantes d'évaluation initiale
  réutilisent déjà EI) ; `ENVE` → `EP` confirmé fort ; le reste en confiance `moyen`/`faible` avec
  justification. Toujours **non validé par Guillaume**, ne pas appliquer en base avant son retour.

  **EVAB/ENVE corrigés à la source le 15/12** (les 2 seuls en confiance `fort`) directement dans
  `correspondances_logeplan_gplearn.xlsx` (décision RÉUTILISER, code EI/EP) — c'est ce fichier
  original que `step01_referentiels.py` relit réellement (`xlsx.read_sheet`), pas `xref_produits`
  (peuplée en miroir mais jamais relue par aucune étape, confirmé par grep). Original sauvegardé
  avant édition : `correspondances_logeplan_gplearn_avant_correction_20261215.xlsx`. v2 resynchro.
  **Correction SQL de l'état déjà importé** : `outils/05_correction_produits_evab_enve.sql`,
  préparée et testée sur recette dans une transaction jamais commitée (ROLLBACK auto à la
  déconnexion, revérifié après coup : rien n'a persisté). Portée trouvée par grep exhaustif des
  colonnes `produit*` de gp3301 : 6 tables réelles sur 22 candidates (ldevis, lfacture, plg_arg,
  cloturefac, clotureprd, hprod), 3 avec fusion par somme nécessaire (collisions réelles :
  clotureprd/cloturefac 148 tiers, hprod 4 regroupements — les 3 autres n'ont pas de collision).
  **Piège découvert en testant** : `lfacture` a un trigger de clôture (`Tlfacture_bu`) qui bloque
  tout UPDATE si `dossier.cloture_facturation` (2026-10-31 au 15/12) est postérieure ou égale à la
  date de la facture — `options.autoriser_facturation_avant_date_jour='on'` seul ne suffit PAS
  (testé, erreur persiste) : il faut aussi reculer temporairement `cloture_facturation` avant la
  plus ancienne facture concernée (2000-01-01 dans le script), exécuter, puis restaurer les 2
  valeurs d'origine (sauvegardées en variables de session, pas en dur — `cloture_facturation`
  avance avec le temps). C'est un bascule **base entière**, pas ligne à ligne : fenêtre à garder
  courte, encore plus sensible si exécuté sur un système avec activité concurrente réelle.
  **Exécuté et commité sur recette le 15/12/2026** (Christophe : « je jouerai la prod sur bddTools
  une fois ok en recette ») — vérifié après coup : flag et cloture_facturation bien restaurés
  (off/2026-10-31), lfacture toujours à 991 483 lignes (EI 32811, EP 39795 après fusion), produits
  EVAB/ENVE supprimés.
  **Mécanisme retenu pour `Tlfacture_bu`, validé par Christophe** : bascule
  `options.autoriser_facturation_avant_date_jour` + `dossier.cloture_facturation` (restaurés dans
  la même transaction avant le COMMIT) — PAS la convention `DROP TRIGGER`/`CREATE TRIGGER` du
  dépôt scripts-sql (`OperationsPonctuelles/Triggers_facturation.sql`, fusion gp4101/4102), que
  j'avais appliquée par erreur après avoir découvert ce pattern. **Leçon** : Christophe a dû
  corriger (« si tu avais une solution meilleure que le drop ça m'allait, c'est juste quel commit
  dans quel repo ») — sa question « tout dans scripts-sql ? » portait sur l'**emplacement du
  commit**, pas sur la méthode SQL ; j'avais réaligné les 2 en même temps sans qu'il le demande.
  Vérifier ce qui est réellement demandé avant de réaligner sur une convention découverte en cours
  de route, surtout sur une question courte.
  **Emplacement final (après nettoyage demandé par Christophe, « fais le ménage »)** : les 2
  scripts SQL vivent dans le dépôt **scripts-sql** (séparé, `git@code.fabrick.io:kapela/ecf-cerca/
  scripts-sql.git`), `GPLearn/OperationsPonctuelles/gp3301_recodification_agences.sql` +
  `gp3301_correction_produits_evab_enve.sql`, branche `ECT-498-correction-produits-agences-gp3301`
  (1 commit propre `dbc97e7`). Le classeur Excel + v2 restent sur **workspace-ecf**, branche
  `ECT-498-corrections-agences-produits` (1 commit propre `63cad7f`). Les 2 branches recréées de
  zéro une fois (1er jet trop touffu : plusieurs commits, fichier `restaurer_trigger` devenu
  inutile) — aucune des 2 n'avait été poussée avant la réécriture. Push à la charge de Christophe
  sur les 2 dépôts (pas d'accès SSH GitLab depuis ce conteneur pour vérifier l'état distant de
  scripts-sql).
  ✅ **Exécuté sur recette le 16/12/2026** : 9 agences → 1 (3301 EYSINES). 2 trouvailles en
  testant (absentes de l'analyse du 15/12) : `factures` a aussi un trigger de clôture
  (`Tfactures_bu`, même famille que `Tlfacture_bu`, même bascule flag+date) ; la date de
  contournement doit être antérieure à 1997-03-31 (facture la plus ancienne), portée à
  1901-01-01 sur demande de Christophe (pas 1900). Commit `cb56f0f` sur la branche scripts-sql.

  **Référentiel réel confirmé le 16/12** : `gp_services_cerca.produits` (70 lignes) est LE
  catalogue central partagé — gp3701/gp1702 n'en sont que des copies locales déployées par un
  script réseau (`MaJ_Structures`, `V_601`/`V_602`/`V_604`), sujettes à dérive. 2 codes présents
  dans `gp_services_cerca` mais absents de gp3701/gp3301 : `PM` (Pack Métiers), `Verf` (Vérifes
  intérieures extérieures) — pas de correspondance évidente trouvée avec les orphelins restants,
  mais à garder en tête si Guillaume en recroise un.
  **Convention établie pour ce type d'opération, découverte après coup** : fonctions natives
  `FRecodeProduit`/`FRecode1ProduitL` (déjà utilisées gp1702/gp4102/gp1301/gp1302/gp1306/gp6202,
  doc complète `scripts-sql/GPLearn/CLAUDE.md` § "Recodification produits gp1301/gp1302/gp1306/
  gp6202") — `UPDATE IGNORE` en cas de collision (ligne orpheline laissée inerte puis purgée,
  perte de l'ancienne ligne acceptée), pas une fusion par somme comme ce que j'ai fait ici.
  Vérifié après coup sur gp3301 : aucune donnée réelle perdue par mon approche maison (les
  tables couvertes par `FRecodeProduit` et absentes de ma propre recherche - tarifs, lmodele,
  produit_appli, produits_resa, produits_pedago, mopl_plg_arg, file_attente_export - sont toutes
  à 0 ligne pour les codes concernés dans gp3301). Cf. [[feedback_check_precedent_before_building]].
  **Christophe (16/12) : travail "sans filet" explicitement autorisé sur ces données** — le
  LogePlan sera réimporté de toute façon (données source qui bougent), donc la recodification
  produits d'aujourd'hui est sur une grille provisoire, pas de souci de réversibilité parfaite.
  **Run final planifié** : conserver le backoffice de la gp3301 actuelle, ne réimporter que les
  opérations (planning/factures/encaissements/examens/remises en banque) — les corrections de
  backoffice d'aujourd'hui (agences, produits) sont donc durables, pas jetables.
  ✅ **Exécuté sur la prod "de tests" (mysql-learn.ecf-cerca.fr) le 16/12/2026**, les 4 scripts
  passés un par un via bddTools : EVAB/ENVE→EI/EP, FRBQ/FRRE/LMAX→DIV/EP, 9 codes moyens/faibles,
  et fusion agences → 1 seule (3301 EYSINES). Prod = recette désormais (1 agence, 99 produits,
  lfacture.agence/famille vides). **Piège prod rencontré** : 4 scripts lancés en rafale (10:22-
  10:24) → 3 lock wait timeout en cascade — cause probable : chaque script fait le bascule
  `UPDATE options`/`UPDATE dossier` sur les MÊMES lignes dans sa transaction ; le 1er (mort
  côté réseau "Failed to fetch", transaction peut-être restée ouverte côté serveur) a tenu ces
  verrous. Résolu en tuant une vieille transaction orpheline (innodb_trx thread 5061352, sans
  verrou de ligne — data_locks vide) puis en rejouant SÉQUENTIELLEMENT. Leçon : ces scripts
  doivent toujours être rejoués un par un, jamais en parallèle.
  ⚠️ **À surveiller** : l'agence 3301 s'appelle EYSINES mais porte encore l'adresse de Carbon
  Blanc (PARC LA FONTAINE, 33560 CARBON BLANC) au lieu de DOMAINE DU PINSAN, 33320 EYSINES —
  signalé à Christophe le 16/12, réponse « tout bon » ; ensuite signalé aussi par email à
  Guillaume/Babette (supervision) — ne pas re-signaler sans besoin.
  **Clôture administrative du 16/12/2026** : commentaire Jira ECT-498 (id 79373, résumé recodage
  + attente supervision) ; email de Christophe à Guillaume/Babette avec le v2 joint ; Tempo :
  16/12 = 4h (08:00) sur ECT-498, 15/12 déjà rempli à 9h par Christophe (dont 3h ECT-498) — une
  double imputation de ma part le 15/12 a été détectée par l'agrégation de vérification et
  supprimée aussitôt (14272/14273) ; ticket **ECT-546** créé (Evolution, epic INTRANET ECT-21,
  sprint actif 5929, assigné Christophe) : bddTools « Exécuter scripts cochés » — un log par
  exécution + historique repliable + case « Conserver le log » décochée par défaut (décidée avec
  Christophe, spéc dans la description). Détail de l'incident MCP (déconnexion, échecs CLI,
  re-auth /mcp) : CLAUDE.md racine § Jira & Tempo.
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

## ⚠️ Import rejoué intégralement à zéro le 07/12/2026 (demande explicite : « refais l'import à
zéro avec le correctif ») — ce run remplace celui du 01-02/12 ci-dessus comme état courant

Déclenché par la découverte du bug stages (ci-dessous § Étape 13). Séquence : sauvegarde
mysqldump de gp3301 (305 Mo, `$CLAUDE_JOB_DIR/tmp`, non durable — à refaire si besoin futur) →
purge chirurgicale (socle Tours préservé : 17 intervt via `map_monos`, 4 users via le mot de
passe commun chiffré — **pas** via `map_administratifs`, lui-même corrompu par le bug `user`,
cf. plus bas —, 70 produits via `xref_produits.decision`, groupes agence 105/107/109/111 via
plage `idguser` connue 113-120 + `dts_gu` associé — **oublié puis rattrapé en cours de route** :
`age_ress` n'était dans aucune liste de vérification initiale, 179 lignes orphelines
retrouvées et purgées après coup, leçon = toujours établir la liste des tables cibles par grep
exhaustif `INSERT INTO` sur tout `steps/*.py` + `outils/*.py`, pas à la mémoire) → TRUNCATE des
tables 100 % créées par l'import → `reset_staging()` → rejeu complet étapes 1-16.

**Résultat (vérifié table par table contre le 01/12, écarts expliqués, aucun non expliqué)** :
identique au chiffre près sur 1-12 (9 agences, 44840 tiers, 276205+991483 factures/lfacture,
163911 reglts, 12893 examen, 1364187→**1376560** plg_arg — l'écart vient uniquement de l'ajout
net du bug stages résolu —, 649572 plg_ress, 1443809 aff_plg_lfac identique, écart HT 137583,44 €
identique). **Bug stages résolu** : `map_stages` 4537 lignes/4537 distincts/**0 hors plage**
(contre 4074 distincts/998 hors plage avant) ; sur les 4537 stages réels, **2231 ont ≥1 élève**
(1791 avant), **2306 sont vides** (2746 avant, tous légitimement — confirmé `inscrits=0` côté
source) ; `stg_elv` sur stages réels = **6224** (jamais atteint au 1er run, qui plafonnait à
4931 à cause du bug). `intervt` actifs type=1 après dédup : 168 (identique). Détail technique
complet (cause exacte, 2 bugs analogues trouvés en cours de route dans
`step08c_aff_plg_lfac.py`/`step09_resultats.py`, 2 nouveaux scripts `outils/*_generique.py`) :
`PLAN-IMPORT-GPLEARN.md` § 5.2 bis (f)(g)(h).

**3 scripts corrigés pour ce rejeu (tous committables, Christophe valide)** :
`step13_stages.py`, `step03_personnel.py` (même bug `lastrowid`/`executemany` que les stages,
trouvé sur l'INSERT `user` en préparant le rejeu — impact réel plus large qu'estimé au
07/12 matin : `map_administratifs` lui-même était corrompu, pas seulement « 6 collisions » —
0 collision après correctif, vérifié), `step05_factures.py` (ctva renseigné dès l'INSERT +
bascule de clôture ajoutée — les deux étaient faits à la main lors du 1er run, jamais reportés
dans le script). **2 bugs analogues (même cause, constantes d'ancrage figées sur l'AUTO_INCREMENT
du 1er run) trouvés et corrigés en cours de rejeu** dans `step08c_aff_plg_lfac.py` et
`step09_resultats.py` — les deux ont planté avec un `AssertionError` propre avant toute écriture
(aucune donnée corrompue), corrigés en calculant les bornes dynamiquement.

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
    CARBON BLANC(pas de groupe). **Resserré une 3e fois le 08/12/2026** (après le rejeu du
    07/12, Christophe en vérification applicative directe dans GPLearn : « beaucoup de
    formateurs sans planning » dans le groupe) : seuil final **> 2026-08-31** — 12 formateurs
    importés retirés du groupe (restent 25 importés + 17 préexistants, jamais touchés par ce
    filtre). Constante mise à jour dans `outils/02_assoc_formateur_agence_generique.py`
    (`SEUIL_ACTIVITE_EYSINES_B`). Seuil = `MAX(plg_arg.date)` via `plg_ress`, requête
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

## Bug `plg_arg.qte` — corrigé le 03/12/2026 (signalé par Christophe)

Beaucoup de créneaux collectifs restaient à `qte=0`. **Pas un bug d'import** : vérifié en
source, `moniteur_produit_plannif.qte` (step08 pass 1) est à `'0'` pour **61% des 596 691
lignes dans LogePlan lui-même**. `aff_plg_lfac.qte` (alimenté depuis `Produits_plannif_eleve.
qte_fact`, fiable à 99,7%) est la bonne source une fois le rattachement élève fait — même
contrainte d'ordre que `forfait` ci-dessus. Corrigé : **254 467 lignes** `plg_arg.qte`
alignées sur `MAX(aff_plg_lfac.qte)` par `idplgarg` (0,16% des créneaux collectifs ont des
`qte` différents entre élèves — `MAX()` pris sans creuser, négligeable). 5 671 créneaux
restent légitimement à 0 (leur `aff_plg_lfac.qte` l'est aussi). **Correctif reporté dans
`step08c_aff_plg_lfac.py`** (même bypass trigger `@_enrplg_pas_de_blagues_` que `stg_elv`/
étape 14 — `Tplg_arg_au` appelle aussi `P_maj_date_eval_()`). 2 279 créneaux ont un `qte`
non-nul mais différent de `aff_plg_lfac` — non touchés, hors périmètre du signalement.

## Bug `agences.comptable` — corrigé le 03/12/2026 (signalé par Christophe)

Les 9 agences restaient à `comptable=0` (colonne absente de l'INSERT de
`step01_referentiels.py`). Toutes les agences doivent être comptables. Corrigé en base
(9/9 → 1) et dans le script (colonne ajoutée, valeur 1 systématique).

## Étape 13 — Stages (`step13_stages.py`), implémentée le 02/12/2026 (différée au 1er run)

Christophe a demandé d'implémenter la chaîne `plg_arg/plg_stg/stg_elv` restée vide (la vue
`plgtiers` = UNION facturation (`aff_plg_lfac`, alimentée) + stage (`plg_stg`/`stg_elv`, vide
car `stage` n'avait jamais été peuplé — différé décidé le 30/11, pas un oubli).
**Périmètre** : `Formation_base.type_stage='CONDUITE'` = 10 formations sur 132 (STAGE AM,
MOTO ×2, VOITURE/AAC, PASSERELLE A2, POST-PERMIS...) ; les autres (TRADI/MODULE) sont déjà
dans `plg_arg` via `step08_planning.py`, pas concernées.
Résultat annoncé par le script : **4 537 `stage`** (5 sans date exclues), **12 373
`plg_arg`+`plg_stg`** (1 par jour calendaire du créneau, pas de détail horaire dans la source →
hdeb/hfin NULL, horsfact=1), 6 437 inscriptions valides tentées dans `resa_form_plannif` → stg_elv.
Vérifié en base : des stages **futurs** (2027) avec élèves réels existent (pas que de
l'historique).
⚠️ **Correction du 07/12/2026 : le chiffre « 6 224 stg_elv » ci-dessus n'a jamais été revérifié
contre la base réelle — il était faux.** Le vrai total live est **4 931**, et surtout **~440 des
4 537 stages réels (≈10 %) ont perdu la totalité de leurs élèves** à cause d'un bug distinct
trouvé ce jour-là (signalement Christophe : « aucun élève inscrit dans les stages ? ») — détail
complet, cause et correctif dans `PLAN-IMPORT-GPLEARN.md` § 5.2 bis (f). Court résumé : le
pattern `first_id = tcur.lastrowid` après `executemany()` suppose une réécriture bulk par
pymysql qui n'a lieu que si la clause VALUES est 100 % `%s` — celle de l'INSERT `stage` mélange
des `NULL`/`0` littéraux, donc pymysql exécute ligne à ligne et `lastrowid` renvoie l'id de la
**dernière** ligne du lot, pas la première. Conséquence : 998/4537 `id_planning_base` (22 %)
pointent vers un `idstage` inexistant ; les `plg_stg`/`stg_elv` qui en résultaient ont été
silencieusement supprimés quelques heures plus tard par le nettoyage préalable de
`step14_stages_ponctuels.py` (non scopé à ses propres lignes) — d'où zéro trace aujourd'hui.
**Sur les 4 537 stages réels** : 1 791 (39 %) ont ≥1 élève, 2 310 (51 %) sont légitimement vides
(confirmé par le compteur `inscrits` de LogePlan lui-même dans la source — pas un bug), ~440
(≈10 %) ont perdu ~1 293 inscriptions réelles par ce bug. **Même bug trouvé aussi dans
`step03_personnel.py`** (insert `user`, `Fencrypt(...)` casse la même regex) : 6/251
`map_administratifs` collisionnés. Les 10 autres `INSERT...VALUES` du programme utilisant ce
motif `lastrowid+i` ont été testés contre la regex pymysql et sont sains. **Non corrigé sur
gp3301 à ce stade** (recette, pas prod) — récupérable sans refaire l'import (ordre d'insertion
= ordre d'auto-increment, reconstructible). Ne touche pas les 1 156 038 stages ponctuels de
l'étape 14 (SQL serveur pur, pas de `lastrowid` Python).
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
2. Christophe soumet le classeur Excel à Guillaume (7.3/7.10) ; échange RC/FP (7.7). **Le rejeu
   du 07/12 utilise toujours la version non validée** — refaire tourner le programme (rejouabilité
   maintenant vérifiée, cf. point 3) une fois le classeur de Guillaume disponible.
3. ✅ **Rejouabilité complète du programme vérifiée le 07/12/2026** (plus un simple « à vérifier ») :
   sauvegarde + purge chirurgicale + `reset_staging()` + rejeu intégral des 16 étapes, chiffres
   identiques au 1er run à l'exception du bug stages corrigé. Pour le **2e import définitif**
   (classeur Guillaume) : rejouer la même séquence, méthode de purge chirurgicale documentée
   dans ce fichier (section 07/12) et dans `PLAN-IMPORT-GPLEARN.md` § 5.2 bis (g).
4. Groupe 105 « EYSINES » relié à 3308 (02/12, fait, confirmé intact après le rejeu du 07/12) ;
   groupe 111 « BUREAU » (sans agence) **toujours non résolu**, 2 vrais utilisateurs dessus,
   décision Christophe en attente.
5. Doublons de formateurs : les 7 clusters sont refusionnés à chaque rejeu (script générique
   désormais, `outils/00_fusion_doublons_formateurs_generique.py`). Reste la décision sur les
   fiches moniteur creuses/non-humaines (noms vides, "ANCIEN MONO...", "SIMULATEUR HEURE") —
   purger ou laisser, décision Christophe, inchangée depuis le 02/12.
6. ECT-508 (bug PHP8.5 `guser_plgress.php`) : correctif en local à committer/déployer.
7. ✅ **Bug `lastrowid` résolu et déployé sur gp3301 (recette) le 07/12/2026** — plus en attente :
   import rejoué à zéro avec les scripts corrigés (`step13_stages.py`, `step03_personnel.py`,
   `step05_factures.py`, et 2 bugs analogues trouvés et corrigés en route dans
   `step08c_aff_plg_lfac.py`/`step09_resultats.py`). Les ~1 293 inscriptions stages et les
   comptes `user` sont maintenant corrects nativement, pas de reconstruction a posteriori.
8. **Vérification « totaux comptables fiche élève » (07/12, demande Christophe : « je n'ai pas
   de totaux comptables dans les fiches élèves, formats numériques corrects ? »)** — testée et
   fermée côté données/code, rien trouvé d'anormal au-delà du connu : types de colonnes corrects
   (`decimal(12,2)`/`bigint`, pas de virgule-string), `Eleves/sql/charger1soldes.sql.php`
   (enc_tot/fac_tot) ET les procs `PReleveEleve`/`PReleveEleve_soldes` (qui alimentent réellement
   la grille « Pièces » du dossier, cf. `Eleves/js/dossier_cptgest.js` — **pas**
   `charger1soldes.sql.php`, dont les totaux ne nourrissent qu'un formulaire caché pour
   `solder_eleve.php`) renvoient des montants réels corrects sur 6 tiers testés (1 gros + 5 au
   hasard) ; correspondance factures↔tiers vérifiée saine à grande échelle (37786/37791 élèves
   source avec facture retrouvés en base, 99,99 %). **Seul point systématiquement à 0** :
   `trsAConsommer`/`trsAFacturer` (`FFacturationDAvance`/`FTravauxEnCours`, liés au forfait) —
   cohérent avec la décision déjà actée de différer `modeles`/`lmodele`/`tarifs_apf` (pas un bug
   nouveau). **Si Christophe revoit un cas à 0 ailleurs** : redemander le code/fiche élève précis
   (non reproduit sur l'échantillon aléatoire) plutôt que ré-ouvrir toute l'enquête.
