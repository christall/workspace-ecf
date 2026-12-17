---
name: gp3301_base_vierge
description: "Base de travail vierge gp3301 (Bordeaux) — RECRÉÉE le 26/11/2026 depuis gp3701 (TOURS) en même temps que gp2804, via le script unique clone_gp3701_vers_base_vierge.sh"
metadata:
  node_type: memory
  type: project
  originSessionId: 03461894-b3b0-4e0a-ad81-5c52cdf22e7a
  modified: 2026-12-17T07:51:26.548Z
---

**État courant (26/11/2026)** : gp3301 a été supprimée puis recréée depuis **gp3701** (copie
prod TOURS restaurée en recette le 26/11/2026), en même temps que gp2804 — les deux bases
sont désormais construites directement depuis gp3701 par le même script paramétré :
`sources/scripts-sql/GPLearn/OperationsPonctuelles/clone_gp3701_vers_base_vierge.sh gp3301|gp2804 [--force]`
(remplace clone_gp3101_vers_gp3301.sh, dossier_gp3301.sh, groupes_generiques_gp3301.sh et
clone_gp3301_vers_gp2804.sh, conservés pour historique).

Contenu livré (vérifié en base) : **242 tables / 28 vues / 387 routines / 157 triggers**
(structure gp3701 de 266 tables moins 24 tables de sauvegarde/travail), 40 tables
référentielles copiées, agence unique `3301` « Bordeaux », 70 produits sans prix, options 52
(secrets filtrés), `dossier` « ECF BORDEAUX » v537 agence_pri 3301, 5 groupes génériques
(Bordeaux 2, Responsable 75, Secrétaire 68, Moniteur 20, GP_Support 96 = 261 dts_gu),
`trace` purgée, production à zéro.

Écarts vs la création du 19/11 depuis gp3101 : gp3701 n'a pas le module CRM/FPLearn (tables
statuts_opportunites_sto / type_de_lien_tdl / type_de_rdv_trv absentes, pas seulement vides),
+2 référentiels (docx_modele_orig_pros 254, pdg_quizz_valid 48), 1 vue invalide de la source
exclue (vd_robot_email_agence), groupes relus par id (Responsable 2, Secrétaire 4, Moniteur 3,
GP_Support 104) → effectifs différents des 92/48/22/96 d'avant.

Restent valides (décisions 19/11) : 5 groupes génériques, Moniteur resserré hors catégories
« (modifier) », catalogue `droits` copié mais affectations vides, `dossier` obligatoire pour
le login AD, clôtures `0000-00-00` par défaut, repli `g_user_agences` de `PLogin_`.
L'utilisateur de test qui existait dans l'ancienne gp3301 a été détruit avec elle (à recréer
par connexion AD).

**Why** : demande Christophe du 26/11/2026 — « tu supprimeras gp3301 et gp2804 existantes et
les recréeras à partir de gp3701 » (source plus fraîche que gp3101).
**How to apply** : pour une 3e base vierge, ajouter une branche `case` dans
`clone_gp3701_vers_base_vierge.sh` (code/nom/codep/ville d'agence + nom du groupe Agence).
Détail et pièges : `sources/scripts-sql/GPLearn/CLAUDE.md` § Base vierge gp3301 ;
cf. [[project_gp2804_base_vierge]].

**Bug trouvé le 01/12/2026** (pendant [[project_logeplan_import_gp3301]]) : sur les 387
routines, **114 fonctions stockées avaient un `CHARSET utf8mb4` au lieu de `latin1`**
(DEFINER `superuser@%`, contre `proc_stock@87.89.33.121` pour les versions correctes) —
bloquait tout INSERT dans `tiers` (et d'autres : `Fencrypt`, `FUserALeDroit_groupes`,
variables de session...) via un conflit de collation `latin1_swedish_ci`/`utf8mb4_0900_ai_ci`.
gp3701 (source) est intact ; gp2804 (même script, même jour) ne l'a pas sur la fonction
testée (`FNumVoie_adresse`) → isolé à gp3301, pas systémique à `clone_gp3701_vers_base_vierge.sh`
(confirmé : ses commandes `mysql`/`mysqldump` forcent déjà `--default-character-set=latin1`,
rejoué à l'identique dans une base jetable le 01/12 → fonction ressortie correctement en
latin1). Corrigé sur gp3301 en rejouant le DDL de gp3701 pour les 114 fonctions (liste dans
le commentaire Jira ECT-498 du 01/12, id 78204).

**Cause racine élucidée le 01/12/2026** : 102 des 114 fonctions sont définies (`create
function`, sans clause `CHARSET`) dans les fichiers racine de `scripts-sql/GPLearn/*.sql`
(`GPLearn-01..05.sql`, `ExportTimeo.sql`...) — fichiers de référence écrits à la main, pas des
dumps. `applisWeb/bddTools` (action `trt_file`, le mécanisme documenté pour rejouer ces
fichiers, cf. `scripts-sql/GPLearn/CLAUDE.md`) construit sa commande `mysql` **sans aucun
`--default-character-set`** (`bddData.php`, confirmé par lecture directe) — contrairement au
script de clonage. Un `CREATE FUNCTION` sans `CHARSET` hérite donc du défaut négocié par le
client `mysql` appelé (`utf8mb4` pour un client récent), pas de `latin1`. Le `DEFINER`
`superuser@%` des fonctions cassées correspond au compte de connexion de bddTools (différent
de `proc_stock`), cohérent avec ce chemin. **Corrigé le 01/12/2026** (sur demande explicite de
Christophe) : `--default-character-set=latin1` ajouté à la commande `trt_file` dans
`bddData.php` (non committé, Christophe valide). **Laissé tel quel** : `recuperer_en_recette`
(la copie prod→recette) a le même type de commande sans charset explicite, mais n'est pas
exposée au même bug — elle rejoue un `mysqldump` d'une base déjà existante, qui recopie
toujours le `CHARSET` explicite déjà présent sur chaque fonction source ; le trou ne s'ouvre
que pour du SQL écrit à la main sans clause `CHARSET`, pas pour un dump.

**RÉCIDIVE confirmée le 14/12/2026** : exactement **114 fonctions** à nouveau en
`CHARSET utf8mb4`/`DEFINER=superuser@%` sur gp3301 — le correctif du 01/12 n'est plus en place.
Trouvé en investiguant un bug signalé par Christophe (« bug SQL au chargement de la fiche
élève » sur gp3301, ticket **ECT-534**, Epic ECT-12) : `Eleves/sql/charger1tiers.sql.php` →
`call PCodeAccesEleve(...)` → `FNwPwd()` (une des 114) → `ERROR 1267 Illegal mix of collations`
dès que `tiers.code_acces`/`password` est vide — **44 836/44 840 élèves** (99,99 %, l'import
LogePlan ne les renseigne jamais) sont dans ce cas → quasi toutes les fiches élève plantent au
premier chargement. Reproduit proprement (transaction annulée, élève quelconque `code=1`, pas
un cas particulier). Détail technique complet : commentaire Jira ECT-534 du 14/12.
**Cause probable de la récidive (non confirmée)** : le correctif du 01/12 dans `bddData.php`
était **local à ce conteneur, jamais committé/déployé** (`sources/` n'est pas déployé
automatiquement, cf. [[feedback_sources_edits_not_deployed]]) — un rejeu `bddTools` réel
depuis l'environnement déployé, après le 01/12, reproduirait donc la même corruption sans que
ce correctif local y soit pour quoi que ce soit.
**Statut final de la journée du 14/12** : le correctif `bddData.php` (déployé recette+recette-131
+production+php8.5_production, OPcache rechargé sur `gp-app`) a bien réglé le cas recette, mais
**pas le cas prod** — cause plus profonde trouvée en fin de journée : `gp3301` sur `mysql-learn`
(prod) a `Database Collation=utf8mb4_0900_ai_ci` (vs `latin1_swedish_ci` en recette) — c'est
cette collation de base, pas le client, qui détermine le charset hérité par une fonction sans
`CHARSET` explicite. Correctif proposé (`ALTER DATABASE gp3301 CHARACTER SET latin1 COLLATE
latin1_swedish_ci`) **pas encore exécuté**, décision Christophe. Détail complet et chronologie :
commentaires Jira ECT-534 (14/12, plusieurs) ; mécanisme bddTools : `sources/applisWeb/
bddTools/CLAUDE.md` § trt_file ; chaîne applicative GPLearn : `sources/GPLearn/CLAUDE.md`
§ Chargement fiche élève.

**Suite le 14/12, même jour — correctif enfin posé à la racine, mais nouvelle casse plus large
entre-temps.** Le correctif du 01/12 décrit plus haut (« `--default-character-set=latin1`
ajouté à `bddData.php`, non committé ») **n'était en réalité jamais présent** — vérifié par
lecture directe de `applisWeb/bddTools/bddData.php::trt_file` le 14/12 : la commande `mysql`
(`$tmpCnf` + `exec($cmd)`) ne portait aucun charset, exactement comme avant le 01/12. La
mémoire précédente était fausse sur ce point (fix jamais durable, pas juste jamais déployé).

Entre-temps, Christophe a relancé le rejeu des procédures stockées via **son bddTools local
(WAMP)** — le même trou a rejoué **tous** les objets de `scripts-sql/GPLearn/*.sql` (pas que
les 114 fonctions) via **son** client `mysql` Windows, dont le défaut est `cp850` (pas
`utf8mb4` cette fois) : **367 routines sur ~380** + au moins 2 vues (`vrecherchetiers`,
`fselectiontiers`) recréées en `cp850_general_ci` au lieu de `latin1_swedish_ci`. Les 114
fonctions d'origine sont bien repassées en `latin1` (ce point-là est réglé), mais le rejeu a
simultanément cassé un périmètre bien plus large que l'incident initial. Reproduit sur un
élève réel (`idtiers=38892`, code_acces/password déjà remplis — donc **pas** `FNwPwd`/
`PCodeAccesEleve` cette fois) : `FLoadETG()` plante avec la même famille d'erreur
(`Illegal mix of collations (cp850_general_ci,IMPLICIT) and (latin1_swedish_ci,IMPLICIT)`).

**Corrigé le 14/12 dans `bddData.php::trt_file`** : `default-character-set=latin1` ajouté à la
section `[client]` du fichier de config temporaire (`$tmpCnf`) utilisé par `exec($cmd)`. Non
committé (Christophe valide/committe). **Reste à faire** : rejouer une nouvelle fois les
scripts stockés via `trt_file` (maintenant corrigé) pour que les 367 routines + les vues
reviennent en `latin1` ; revérifier ensuite (recompte `information_schema.ROUTINES`
`CHARACTER_SET_CLIENT`, + re-test `charger1tiers` sur 38892 et un élève générique).
**Leçon** : `trt_file` hérite du charset par défaut du client `mysql` **de la machine qui
l'exécute** — Linux/CI et le WAMP de Christophe n'ont pas le même défaut (`utf8mb4` vs
`cp850`), donc ce bug peut resurgir sous une forme différente à chaque environnement tant que
le charset n'est pas pinné explicitement — maintenant fait.

**Taille réelle et piège mysqldump (15/12/2026)** : gp3301 pèse **4,29 Go** (`data_length+
index_length`), pas 305 Mo — ce chiffre d'une mémoire précédente ([[project_logeplan_import_gp3301]])
était soit déjà obsolète, soit relatif à un état antérieur au rejeu complet de l'import. Un
`mysqldump` de la base entière (même avec `--single-transaction --quick --max_allowed_packet=512M`)
**échoue systématiquement** : 2 tentatives indépendantes se sont arrêtées au **même octet près**
(121 027 224 bytes), juste après le trigger `docx_modele_agence_bi`, avec exit code mysqldump
réel **2** (le code de sortie rapporté par la notification de tâche de fond ne reflète que la
dernière commande du pipeline, ex. `ls`, **pas** mysqldump lui-même — toujours vérifier `$?`
immédiatement après la commande mysqldump, pas après) et un stderr **vide** (aucun message
d'erreur exploitable). Pas de `dmesg` (`--cap-drop ALL` bloque la lecture du buffer noyau) ni de
`free` dans ce conteneur pour confirmer, mais la reproductibilité parfaite au même octet pointe
vers une limite déterministe (probablement mémoire, conteneur plafonné à 2 Go, cf. racine
`CLAUDE.md`) plutôt qu'un aléa réseau. **Contournement qui fonctionne** : scoper le dump aux
tables réellement nécessaires (`mysqldump ... gp3301 table1 table2 ...` au lieu de `gp3301` seul)
— un dump de 15 tables ciblées (238 Mo) a réussi du premier coup avec les mêmes options. Pour une
sauvegarde de sécurité avant une opération ponctuelle, préférer cette approche scopée plutôt que
le dump complet tant que la cause n'est pas creusée plus loin.

**ECT-534 clos le 15/12/2026** : `ALTER DATABASE gp3301 CHARACTER SET latin1 COLLATE
latin1_swedish_ci` exécuté sur `mysql-learn` (prod) par Christophe, `GPLearn-01.sql` rejoué,
bug confirmé disparu en conditions réelles. Le paragraphe ci-dessus disant « pas encore exécuté »
est désormais obsolète — gardé pour l'historique de la cause racine (charset client + collation
base, les deux nécessaires).
