---
name: ect546-bddtools-logs
description: "ECT-546 bddTools « Exécuter scripts cochés » : un log par exécution + case Conserver le log — implémenté le 16/12/2026, committé sur 2 branches applisWeb, push/MR à la charge de Christophe"
metadata:
  node_type: memory
  type: project
  originSessionId: b2f91e84-a86d-48cb-88eb-40ca6e25e9e3
  modified: 2026-12-17T07:51:47.781Z
---

# ECT-546 — bddTools : un log par exécution + case « Conserver le log »

**Demande Christophe du 16/12/2026** (après les 3 lock timeouts gp3301 illisibles en rafale) :
option 2 du ticket (un log par exécution + historique) **+ case à cocher « Conserver le log »,
décochée par défaut**. Ticket : ECT-546 (Evolution, epic INTRANET ECT-21, sprint 5929, assigné
Christophe).

**Implémenté le 16/12/2026, non déployé** (cycle déploiement Christophe) :
- `bddData.php` `trt_file` : troncature du log à chaque exécution (DEBUT écrit sans
  `FILE_APPEND`, le `>>` de mysql reste un append après DEBUT) ; `keep_log=1` archive le run
  précédent (`bdd_trtfile_<base>.log.<Ymd-His>`) avant remplacement ; réponse enrichie
  `history` (archives, plus récent en premier) + `output` vide (supprime l'ancien double
  affichage). Nouvelle action **`what=log_read`** (`base`+`name`, regex + realpath dans
  `sys_get_temp_dir()`, 404 sinon).
- `bdd.php` : case « Conserver le log » (panneau Exécution de scripts, x-model `keepLog`) +
  bloc « Logs archivés » repliable par opération.
- `js/bdd.js` : état `keepLog`, param `keep_log` sur l'URL, `history` stockée par job, méthode
  `viewLog(op, name)`.
- `bddTools/CLAUDE.md` : bullet remplaçant l'ancien « Log jamais tronqué ».

**Commits (dépôt applisWeb, code.fabrick.io — push/MR par Christophe)** :
- `ECT-546-recette-131` (issue de recette-131, php8.5) : commit `6352922`
- `ECT-546-recette` (issue de recette locale, php7.4) : commit `535d46f` (cherry-pick)
- **Le fix charset ECT-534 est volontairement EXCLU de ces commits** (il a ses propres branches
  `ECT-534-recette`/`ECT-534-recette-131`/`ECT-534-doc-bddtools` en attente de MR — l'inclure
  créerait des conflits à la fusion). Il reste non commité dans l'arbre de `recette-131`
  (état pré-existant). Séparation faite par patch filtré (`git apply --cached` en excluant les
  hunks/lignes contenant `default-character-set=latin1` / le bullet « Charset du client »).
- ⚠️ La branche locale `recette` de Christophe était en retard de 2 commits sur origin/recette
  (merge nevea ECT-507) — `ECT-546-recette` est basée sur cet état local ; pas de conflit
  attendu (fichiers disjoints).
- Vérifié avant livraison : `php -l` (2 fichiers), `node --check`, test fonctionnel de la
  logique d'archivage (run factice : log courant = dernier run seul, historique trié).
- **Déploiement** : après merge, `systemctl reload php7.4-fpm` sur gp-app (OPcache) sinon
  `bddData.php` n'est pas servi — déjà consigné dans `bddTools/CLAUDE.md`.

**Why** : les logs de « Exécuter scripts cochés » s'accumulaient (jamais tronqués) — en rafale,
l'affichage cumulé rendait les échecs impossibles à attribuer à leur run (vécu le 16/12 sur
gp3301).
**How to apply** : ne pas retoucher au mécanisme sans relire `bddTools/CLAUDE.md` (le log de
`recuperer_en_recette`, `bdd_recette_<base>.log`, reste en accumulation — hors périmètre ECT-546).
Cf. [[project_logeplan_import_gp3301]] (contexte gp3301), [[feedback_check_precedent_before_building]].

**16/12 17h : mergé sur `recette` et `recette-131`** (MR 128/129, applisWeb) — plus seulement
commité sur les branches ECT-546-*. Statut Jira encore "To Do (Dev)" (pas transitionné). Reste
pour la suite : vérification fonctionnelle en recette (UI bddTools, case Conserver le log +
archives) + confirmer le reload OPcache sur gp-app avant un passage prod.
