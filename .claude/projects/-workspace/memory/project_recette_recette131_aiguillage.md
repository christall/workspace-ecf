---
name: project_recette_recette131_aiguillage
description: Confusion de nommage recette/recette-131 (php7.4 vs php8.5) sur les repos GitLab sous sources/ — état confirmé par repo au 14/12/2026
metadata:
  node_type: memory
  type: project
  originSessionId: 3d56753c-23bb-421d-8f2b-3fdb754bc9f6
  modified: 2026-12-14T11:18:58.039Z
---

Le 14/12/2026, Christophe signale une « boulette » : après renommage des branches recette/production
sur les repos GitLab (`kapela/ecf-cerca`), il croit que `recette`=PHP8.5 et `recette-131`=PHP7.4.
Recensement en lecture seule demandé (« sans rien faire ») sur les 10 dépôts sous `sources/` +
`applisWeb/pdo_4d` imbriqué. Méthode : `git merge-base --is-ancestor` contre des commits connus du
chantier php8.5 (jamais le nom des branches). Pas d'accès SSH GitLab depuis le conteneur
(`ls-remote` → « Host key verification failed ») : tout est un instantané local, daté par repo via
`.git/FETCH_HEAD`.

**Confirmé par ascendance de commits + CI, sur les 2 repos où le split existe et où le fetch local
est frais (10/12) : c'est l'INVERSE de sa croyance.**
- `recette-131` = la vraie lignée PHP8.5 (contient `php8.5_corrigée` comme ancêtre ; sur GPLearn
  aussi les commits connus `cf56cf1e`/`e2d09401`/`fb880a3b`/`43233122`).
- `recette` = la lignée PHP7.4 restée figée (GPLearn : tip 04/11 ; applisWeb : tip 02/10).
- CI (`.gitlab-ci.yml`) : le tag runner `gp_recette` (LE runner recette historique, documenté dans
  `sources/CLAUDE.md`) a été réaffecté au job déclenché par `recette-131` ; la branche `recette`
  route maintenant vers un nouveau tag `rct-app-new`. Le vrai serveur recette tourne donc aujourd'hui
  sur ce qui est poussé via `recette-131`, pas `recette`. Identique sur GPLearn et applisWeb.
- Pour `applisWeb`, Christophe avait LUI-MÊME déjà noté la bonne correspondance le 09/12/2026 dans
  `applisWeb/CLAUDE.md` (« php8.5_corrigée a été remplacée par recette-131 ») — 5 jours avant
  d'énoncer la croyance inverse le 14/12.
- Auteur des merges qui alimentent `recette-131` sur les deux repos : Alexis Andrieu (pas
  Christophe) — la pratique de fusion réelle vise donc déjà `recette-131` comme cible vivante ;
  c'est la croyance/communication de Christophe qui est inversée, pas le flux de travail réel.
- Pas de `production-131` dans GPLearn ni applisWeb : côté prod, le pendant s'appelle
  `php8.5_production`, pas de symétrie de nommage avec le côté recette.

**Pas de split recette/recette-131 constaté ou vérifiable ailleurs :**
- `PlanniFProWeb` : schéma différent (branches `ECT-447`/`ECT-447-php85`). Incident de contamination
  du 01/12 déjà connu ([[project_cors_plannifproweb]]) confirmé root-causé : `ECT-447` a été
  construite sur une base contenant déjà l'historique php8.5. Point neuf : `recette` (tip 01/10) ne
  contient toujours ni la contamination ni le correctif propre au 10/12 — MR !127 probablement pas
  encore mergée, cohérent avec le statut « ouverte » déjà noté.
- `ecfcoach_back` : pas de `recette-131` visible, fetch du 18/11 (26j) ; `recette`=PHP7.4 confirmé
  via `.env` suivi (désindexé sur la lignée php8.5 depuis le 14/04).
- `ecfcoach_front`, `webservices` : pas de `recette-131` visible, fetch du 30/10 (45j, périmé) —
  indéterminé, pas une preuve d'absence.
- `myroad_back`, `myroad_front` : fetch local du 30/10 (45j), largement antérieur à tout l'épisode —
  aucune conclusion possible depuis ce conteneur, à vérifier depuis un poste avec accès GitLab.
- `scripts-sql`, `ecfcerca_ecom` : confirmés hors périmètre php8.5 (pas de branche php8.5 du tout /
  pas de remote).
- `applisWeb/pdo_4d` (repo imbriqué séparé) : un seul `master`, pas concerné.

**Why** : des actions (push, déploiement, validation de ticket, demande de test) fondées sur la
croyance inversée risqueraient de cibler le mauvais environnement physique, au moins pour GPLearn
et applisWeb où c'est confirmé.

**How to apply** : avant toute action touchant `recette`/`recette-131` sur GPLearn ou applisWeb,
vérifier par `git merge-base --is-ancestor`, jamais par le nom de la branche. Pour
myroad_back/myroad_front/ecfcoach_back/ecfcoach_front/webservices, demander d'abord un fetch frais
depuis un poste Windows avant de conclure quoi que ce soit sur leur état recette/recette-131.
Étape 2 (décision/correction) non démarrée — recensement seul demandé le 14/12.

**Piste ouverte, non résolue, trouvée le 14/12 en marge de [[project_gp3301_base_vierge]]** :
côté prod GPLearn, `origin/production` et `origin/php8.5_production` ont **divergé** (aucune
n'est ancêtre de l'autre, `git merge-base --is-ancestor` négatif dans les deux sens) — pas la
même relation simple que `recette-131 ⊃ php8.5_corrigée` côté recette. Tip `production` :
27/11 (merge depuis `recette`, la lignée figée php7.4) ; tip `php8.5_production` : 03/12
(merge depuis `php8.5_corrigée`). Les deux ont pourtant le tag runner `gp_prod` dans leur
`.gitlab-ci.yml` — même ambiguïté de façade que `recette`/`recette-131` avant vérification.
**Donnée concrète qui tranche pour l'instant** : `sqlConnect.php::error()` diffère entre les deux
— `production` a `mysql_error()` commenté (retourne littéralement `"[! Erreur sql RBH!]"`,
sans aucun détail) ; `php8.5_production` renvoie le vrai message. Le message exact rapporté par
Christophe en prod (`[erreur sql RBH!]`) ne peut venir que de `production` — donc **à ce jour,
c'est bien `production` qui sert le trafic réel**, pas `php8.5_production`, malgré son tip plus
ancien et son dernier merge venant de la lignée php7.4 figée. Pas vérifié plus loin (CI réelle,
raison de la divergence) — à creuser seulement si ça redevient pertinent.

**Confirmé par Christophe le 14/12 pour applisWeb (pas seulement GPLearn)** : « pour l'instant
on est toujours sur php7.4 en prod pour applisWeb » — donc côté applisWeb aussi, `production`
(php7.4) est la branche réellement déployée en prod, `php8.5_production` n'est pas encore
promue, malgré le même motif de merge-commits en parallèle (09/12, `recette`→`production` et
`recette-131`→`php8.5_production` à 3 secondes d'intervalle) qui aurait pu laisser croire à une
bascule déjà faite. **Ne pas déduire l'état de prod du seul motif des merges** — demander/
confirmer directement avec Christophe, qui a la visibilité réelle sur ce qui est déployé.
Conséquence pratique (ECT-534, correctif `bddTools/bddData.php::trt_file`) : Christophe a
explicitement choisi de ne committer que sur les **recettes des deux lignées** (`recette` ET
`recette-131`), pas sur `production`/`php8.5_production` — la bascule prod reste une décision
séparée, pas incluse dans ce correctif.
