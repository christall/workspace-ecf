---
name: bddtools-ldap-sort-php85
description: "bddTools : fatal ldap_sort() en PHP 8.5 (500 après login sur betarct/betaapplisweb) — corrigé 17/12 sur branche bddTools-ldap-sort-php85 (applisWeb), push/MR à la charge de Christophe"
metadata:
  node_type: memory
  type: project
  modified: 2026-12-17T10:37:19.121Z
  originSessionId: 358a5477-7418-4d9e-9dcc-991c3c96e45b
---

# bddTools — fatal `ldap_sort()` en PHP 8.5 (17/12/2026)

**Symptôme** : 500 après login sur betarct (recette php8.5) et betaapplisweb (prod php8.5),
alors que bddTools fonctionnait sur le WAMP php8.5 de Christophe. Cause :
`bddTools/identifier.php::loginAD()` appelait `ldap_sort($ldap,$result,"sn")` — fonction
supprimée en PHP 8.0. Elle n'est atteinte que quand `ldap_bind()` réussit : avec de faux
identifiants la branche est sautée (curl depuis le conteneur sur betarct → HTTP 200, corps
« niet niet »), avec un vrai compte AD → Fatal « Call to undefined function ldap_sort() » → 500.
Même ligne jumelle dans `Argan/tools/identifier.php` (corrigée aussi).

**Correctif** : ligne retirée (no-op : le filtre `sAMAccountName` ne renvoie qu'0 ou 1 entrée),
remplacée par un commentaire ; `bddTools/CLAUDE.md` complété. Même correctif déjà fait dans
`GPLearn/login.php` et `Intranet/server/login.php`. Testé par Christophe sur WAMP : login OK.

**Livrable** : branche **`bddTools-ldap-sort-php85`** dans `sources/applisWeb`, commit
**7becd4d** (parent `recette-131` local c53e537), construite par plumbing — le working tree
`recette` et ses modifs ECT-534 non commitées n'ont pas été touchés.
- Refs locales du 9/12 (pas de fetch GitLab d'ici) → la branche est en retard sur le remote
  (ECT-534/ECT-546 mergés après le 16/12) ; pas de conflit attendu (mes lignes CLAUDE.md sont en
  fin de fichier, les leurs au milieu).
- **Push/MR à la charge de Christophe** : `git push -u origin bddTools-ldap-sort-php85`, puis MR
  → `recette-131`. Reste à reporter aussi sur **`php8.5_production`** (betaapplisweb).

Cf. [[project_ect546_bddtools_logs]], [[project_recette_recette131_aiguillage]].
