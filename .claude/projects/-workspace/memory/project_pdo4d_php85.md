---
name: project-pdo4d-php85
description: "Portage pdo_4d (PECL 4D) vers PHP 8.5 pour betarct + prod — arbre patché dans sources/Echanges_claude_code/pdo_4d-php85/ (30/11/2026), build et tests à la charge de Christophe ; ticket ECT-494"
metadata:
  node_type: memory
  type: project
  modified: 2026-11-30T16:36:41.082Z
  originSessionId: f31ba417-3f97-4940-9c2f-2c6e9b4b250b
---

Contexte : l'upgrade PHP 7.4→8.5 casse `pdo_4d` (extension PECL compilée par ABI, comme
sqlsrv — cf. [[project-lien-sage-php85]]). **Pas d'accès à l'API REST 4D** (confirmé par
Christophe le 30/11) : le fallback `rest` de `TDbConnector4D` (4 copies de `sqlConnect.php`)
ne peut pas servir → il faut bien le driver natif.

**État au 30/11/2026** :
- Fork source : `emulienfou/pdo_4d` (GitHub, **archivé**, dernier push 2016, époque PHP 5/7 ;
  aucun fork maintenu). Le build historique 7.4 (notes `svnCERCA/apt install*.txt`) commentait
  2 conversions `php_mb_convert_encoding` dans `4d_statement.c`.
- **Livré via git (pas de scp — règle Christophe 30/11)** : branche **`ECT-494`** du dépôt
  **applisWeb**, commit **80a40e8** (parent = origin/recette bde7754, portée 100 % `pdo_4d/`).
  `origin/recette` contenait déjà `pdo_4d/` = le fork 2016 tel quel → le commit le REMPLACE
  par le portage (19 fichiers, LICENSE conservé). Push + MR recette à la charge de Christophe
  (le conteneur n'a pas d'accès SSH GitLab) ; la CI déploiera dans
  `/var/www/html/applisWeb/pdo_4d`. Copie de travail conservée hors git :
  `sources/Echanges_claude_code/pdo_4d-php85/` (la branche est la source de vérité).
  Modifs du portage : signatures PDO 8.5 (closer→void, preparer/doer→zend_string*,
  quoter→retour zend_string*, get_col→écrit un zval + enum pdo_param_type*, structs en
  initialiseurs désignés 17+11 champs), TSRMLS_* → macros vides, pdo_parse_params nouvelle
  signature, constantes PDO::FOURD_ATTR_* plus enregistrées (php_pdo_get_dbh_ce supprimé
  en 8, comme firebird), dépendance mbstring retirée, fixes de bugs historiques
  (dbh->driver_data posé avant pdo_4d_error dans le factory ; LOB jamais rempli).
- **Conversions mbstring neutralisées** (plus d'API `php_mb_convert_encoding` en PHP 8) :
  données brutes. Le 7.4 de prod tournait déjà avec les conversions de lecture commentées.
  **Point de test : caractères accentués** en lecture/écriture ; repli = 2 petites fonctions
  UTF-8⇄UTF-16LE maison dans `4d_statement.c`.
- La lib `lib4d_sql` (protocole 4D, pur C, shim sprintf_s dans fourd_int.h) est copiée telle
  quelle ; `fourd_bind_param` COPIE les valeurs (pointeurs zval bruts sûrs) ;
  `fourd_field_to_string` malloc → free après ZVAL_STRINGL.

**Build (serveur)** : `phpize8.5 && ./configure --with-php-config=/usr/bin/php-config8.5
--with-pdo-4d && make -j$(nproc) && sudo make install` + ini `/etc/php/8.5/mods-available/
pdo_4d.ini` + symlinks cli/fpm + `systemctl restart php8.5-fpm`. Test connexion : DSN
`4D:host=<IP>;port=19812;dbname=...;charset=UTF-8`.

**Reste** : push + MR (Christophe) → déploiement CI recette → boucle de compilation sur
betarct (erreurs à corriger au fil de l'eau), tests fonctionnels (accents !), reproduction
sur prod, clôture **ECT-494** (analyse en commentaire 78138, branche/commit en commentaire).
Fichier de suivi : `pdo_4d/README.md` dans la branche ECT-494.
