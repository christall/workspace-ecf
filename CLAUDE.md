# Workspace /workspace — périmètre ECF

## Convention CLAUDE.md

Ces fichiers sont un outil pour Claude, pas de la documentation pour l'équipe.

**Mettre** : contexte métier non évident, pièges, contraintes inter-apps, décisions
architecturales avec leur raison, bugs connus.
**Ne pas mettre** : ce que le code dit déjà, documentation technique générique, structure de
fichiers.

**Mise à jour en continu** : consigner immédiatement toute découverte non évidente dans le
CLAUDE.md du sous-projet concerné — ou ici si c'est transverse.

**Vérification avant livraison** : vérifier la syntaxe du code modifié. Pour PHP : `php -l
fichier.php` sur chaque fichier touché. Une suppression de ligne peut casser une structure de
blocs (accolade orpheline, `else` sans `if`…) — ne pas supposer que la logique est correcte
parce que le diff semble propre. Pour les scripts shell : `bash -n`.

**Pas d'approximation** : avant de produire un chiffre, une analyse ou une conclusion, vérifier
les hypothèses dans les sources primaires (code exécuté, données réelles, config effective).

**Jamais d'URL inventée** : décrire la navigation en mots ou demander le lien.

---

## Scission du 26/11/2026 — ce workspace est ECF uniquement

- Ici : travail ECF/CERCA — `sources/`, `analyse-refonte/`, `erp/`, `nevea_scan_production/`,
  `sources/Echanges_claude_code/`, `ops/`.
- Les projets perso/lab (vdb, zest, forum/labo, Relaiflow/FactiFlow, tra/tra-lab/tra-crazy,
  iptv, voice-bridge) sont dans un **autre workspace physique**. Ne pas les réintroduire ici.
- `routeur/` est un **outil partagé** assumé (proxy multi-modèles pour les seconds avis), pas un
  projet métier : s'il est présent, son `.env` reste hors git.
- La config Claude (settings, MCP, mémoire) de ce workspace est alignée ECF.

---

## Exécution — conteneur Docker

- **Image** : `node:22-slim` (Debian 12), PHP 8.2 CLI (`php -l` pour du code 7.4), python3,
  mysql-client, sqlite3, openssh-client ; locale `fr_FR.UTF-8` ; **2 Go** ; `--cap-drop ALL` ;
  port 3000.
- **`claude.bat`** : conteneur `claude-ecf-<session>`, image `mon-claude-ecf`, monte
  `/workspace` et `C:\pnpm-store`. Pas de montage des credentials, des clés SSH Windows ni des
  certs Tailscale (retirés le 26/11/2026).
- **apt dans le conteneur en cours** : `--cap-drop ALL` empêche apt de basculer vers `_apt`
  (`setgroups`/`seteuid` refusés) → `apt-get install` échoue. Contournement ponctuel :
  `apt-get -o APT::Sandbox::User=root -o Dir::State::lists=/tmp/apt-lists -o
  Dir::Cache::archives=/tmp/apt-archives update/install` (créer les deux dossiers avant).
  L'installation est éphémère : ajouter le paquet au `Dockerfile` pour qu'il survive au rebuild.
- **`Dockerfile` racine** = recette Claude (tmux, ttyd, claude-code, pnpm 12.15.0). Les
  `Dockerfile.codex` / `Dockerfile.opencode` sont des recettes séparées : ne jamais écraser le
  `Dockerfile` racine avec.
- `docker-entrypoint.sh` et `entrypoint.sh` sont des vestiges non utilisés par l'image ; ne pas
  les recâbler sans raison.
- `/workspace` est un bind mount 9p d'un dossier Windows local (plus de Google Drive depuis le
  02/11/2026). Le 9p est ~48x plus lent que le disque du conteneur sur les métadonnées : limiter
  `git status` / `git diff` à des pathspecs ciblés, surtout dans les dépôts `sources/*`.
- **pnpm 12** est épinglé dans l'image. Seul `sources/applisWeb/debordement-app` utilise pnpm
  (`packageManager: pnpm@10.34.3`). `--store-dir /pnpm-store` est obligatoire (pnpm 12 ignore
  `PNPM_STORE_DIR` et les clés `.npmrc`), et purger `/workspace/.pnpm-store` s'il réapparaît.
  `erp/` utilise npm via son `install.sh` et n'est pas dans `install-deps.sh`.

---

## Dépôt git du workspace

- Dépôt local `/workspace`, branche `master`, remote `origin` =
  `git@github.com:christall/workspace-ecf.git` (privé, compte perso de Christophe — ce n'est pas
  un dépôt d'entreprise).
- Clé SSH dédiée : `/workspace/.secrets-ssh/workspace-ecf_ed25519` (deploy key en écriture sur
  `workspace-ecf`, jamais dans git). Un hook `SessionStart` la recopie vers `/root/.ssh-github/`
  avec `chmod 600` ; `core.sshCommand` du dépôt pointe dessus. `/root` étant volatil, sans ce
  hook un push échoue après rebuild.
- L'ancien remote `git-claude-code` est le dépôt **perso** : ne jamais pousser ce workspace
  dessus.
- **`sources/` est gitignoré dans ce dépôt** : le code ECF n'est pas versionné ici, chaque app a
  son propre `.git` (voir `sources/CLAUDE.md`).
- **Règle de commit** : Christophe valide avant tout commit ou push. Dans `sources/` (dépôts
  GitLab `code.fabrick.io`, pro), Claude committe **sur demande explicite** de Christophe (jamais
  de sa propre initiative) ; le push reste **toujours fait par Christophe**. Règle clarifiée le
  08/12/2026. **Précisé le 15/12/2026** : ceci ne s'applique qu'aux dépôts `sources/` (pro,
  code.fabrick.io) — `workspace-ecf` (GitHub, perso, pas un dépôt d'entreprise) est géré
  **intégralement par Claude, push compris**, une fois le commit demandé/validé par Christophe.
  Distinction de Christophe : « le repo workspace-ecf n'appartient pas aux repos code.fabrick,
  donc c'est toi qui gères ce repo jusqu'au push. Les repos de sources pro sont chez code.fabrick,
  et ça, c'est moi qui push. »
- **CLAUDE.md : périmètre dépôt vs workspace (clarifié le 14/12/2026)** — tout `CLAUDE.md` situé
  **dans le dossier d'une app** sous `sources/` (`sources/GPLearn/CLAUDE.md`,
  `sources/applisWeb/bddTools/CLAUDE.md`, etc.) **fait partie du dépôt GitLab de cette app** :
  même règle que le code, **jamais de commit direct sur la branche courante** — toujours une
  petite branche dédiée (plumbing git conseillé, cf. `sources/GPLearn/CLAUDE.md` § Fusion
  php8.5 pour la méthode, évite le commit lent sur le montage 9p) + MR. À l'inverse,
  `/workspace/CLAUDE.md` (racine), `sources/CLAUDE.md` (à la racine de `sources/`, hors du
  dossier de toute app précise) et tout ce qui est hors des dépôts d'app (mémoire comprise) se
  committent directement dans le dépôt `workspace-ecf` (branche `main`).

---

## Périmètre — dossiers

- `sources/` — ~20 apps PHP/MySQL legacy en production. Vue d'ensemble, carte des apps, chantier
  PHP 8 et Jira/Tempo : `sources/CLAUDE.md` (source de vérité). Journal du chantier :
  `sources/CHANTIER-PHP8-WAMP.md` et `sources/RECENSEMENT-PHP8.5.md`.
- `analyse-refonte/` — gouvernance de la refonte (`11-tableau-gouvernance.md` : décisions G1-G10,
  D1-D23 ; `07-mcd-unifie.md` : MCD cible). Sources de vérité.
- `erp/` — refonte Next.js 15 App Router + TypeScript ; aujourd'hui SQLite/libSQL
  (`db/erp.db`, SQL direct), cible PostgreSQL avec 1 schéma par franchise + RLS non migrée.
- `nevea_scan_production/` — scans HTML de production Nevea (matière d'analyse).
- `sources/Echanges_claude_code/` — échanges et accès API (Jira, Tempo).
- `ops/` — scripts d'exploitation, dont `php2shell-protect.sh` (pile Apache/PHP 7.4 legacy).

---

## Architecture CERCA — points critiques

- **Multi-tenant GPLearn** : une base MySQL par agence (`gp****`) + `gpcontrolserveurs` (auth
  centrale — si down, tout est down).
- **Routage des connexions MySQL** : aucune app ne code en dur un serveur cible — la résolution
  passe par `gpcontrolserveurs.bases_serveurs` (base logique → serveur physique). Depuis ce
  conteneur, cette table route systématiquement vers la **recette**, jamais la prod (confirmé
  par Christophe le 08/12/2026). Christophe y restaure les bases nécessaires au fur et à mesure
  des besoins de l'analyse en cours (ex. `compilcerca`/`intranet` le 07/12/2026 pour ECT-507).
  **Piège vécu le 03/12/2026** : une reproduction via le WAMP de Christophe (qui route vers
  `mysql-fp:3309`, un autre environnement) avait donné des chiffres très différents de ceux
  obtenus ici sur `compilcerca`/`gp-mysql-rct` (192.168.1.130) — pris à tort pour une anomalie
  de méthode ("tout doit être revérifié", commentaire Jira ECT-507 du 03/12). Ce n'en est pas
  une : les deux environnements sont routés différemment par conception. Ne pas réinterpréter un
  écart entre une requête faite ici et une requête/reproduction faite ailleurs (WAMP, prod) comme
  un bug avant d'avoir vérifié quel serveur physique répond des deux côtés (`@@hostname`,
  `@@port`, `@@server_uuid`).
- **Couplage direct** : la plupart des apps accèdent à MySQL sans API intermédiaire.
- **ECFCoach sync** (`synchro.php` / `synchro_retours.php`) : protocole offline-first avec IDs
  temporaires négatifs, à maintenir pendant toute la transition ERP (~3-6 mois).
- **Drupal Intranet** (`applisWeb/intranet/`) : fin de vie depuis 2016, risque sécurité élevé —
  ne pas y toucher sauf urgence.
- **Déploiement** : CI/CD GitLab `code.fabrick.io`, push sur `recette`/`production` → runners
  `gp_recette`/`gp_prod` → `git reset --hard` dans `/var/www/html/<app>`. Les symlinks manuels
  sur le serveur sont détruits à chaque déploiement. Christophe committe/pushe depuis Windows.
- **MySQL recette** accessible depuis le conteneur : `gp-mysql-rct.cerca-ecf.lan` =
  192.168.1.130, user `proc_stock` (identifiants dans `sources/CLAUDE.md`). Prod hors d'atteinte.
- Le **DNS interne CERCA ne résout pas** depuis le conteneur : utiliser l'IP. Pas d'accès SSH à
  GitLab depuis le conteneur (clé non autorisée).
- **`sources/` n'est jamais déployé par rsync sur la VM OVH** : le circuit recette/prod est
  GitLab.

---

## ERP refonte

- Sources de vérité : `analyse-refonte/11-tableau-gouvernance.md` et `07-mcd-unifie.md`.
- Stack cible : PostgreSQL + Next.js/TypeScript, 1 schéma PostgreSQL par franchise avec Row Level
  Security. Activité = discriminant métier (décision D23).

---

## Pièges git / .gitignore

- Un motif sans `/` de tête matche à **toute profondeur** : `plugins/` avait bloqué du code
  applicatif dans `sources/*/src/plugins/`. Corrigé en `/plugins/` (ancré racine).
- `./config.js` ne matche rien : la forme ancrée est `/config.js`. Une règle d'ignore ne
  s'applique **jamais** à un fichier déjà suivi — vérifier `git check-ignore -v <chemin>` **et**
  `git ls-files -- <chemin>`.
- Dans les dépôts `sources/*` (partagés avec Windows), ne jamais écrire `user.name` /
  `user.email` dans `.git/config` : Christophe committe avec sa config globale Windows. Pour un
  commit demandé explicitement, passer l'identité par variables d'environnement ponctuelles.

---

## Jira & Tempo

- Jira via MCP Atlassian : `.mcp.json` (portée projet, sans secret) + OAuth
  (`claude mcp login atlassian --no-browser`). `enableAllProjectMcpServers: true` et permissions
  `mcp__atlassian__*` (avec `ask` sur `executeDestructive`) dans `.claude/settings.json`.
- Détail des pièges Jira (sprint/Epic, cloudId, accès REST) dans `sources/CLAUDE.md` § Jira &
  Tempo. Emplacement réel des tokens OAuth et mécanique de refresh : voir plus bas (« Login
  Claude OAuth », « Flux OAuth in-chat Jira ») — pas `~/.claude.json`.
- Tempo : env `TEMPO_TOKEN_FILE` / `TEMPO_API_BASE` / `TEMPO_AUTHOR_ACCOUNT_ID` dans
  `settings.json` et chaque variante ; token dans
  `sources/Echanges_claude_code/api key-tempo jira.txt`.
- **Variantes de settings** : `.natif`, `.natif_`, `.deepseek` (et `.routeur` si l'outil est
  utilisé). Toute variante doit reprendre le bloc MCP + les 3 env Tempo, sinon la bascule coupe
  Jira. La bascule se fait à la main (pas de script dédié).
- **Aucune clé API dans un fichier suivi par git** : `.claude/settings.local.json` est **non
  suivi** (local à la machine : `autoMemoryDirectory` + hooks + surcharges locales) ; `.deepseek`
  et `.routeur` sont gitignorés ; **depuis le 01/12/2026, `.claude/settings.json` est lui aussi
  hors git** (retiré du suivi + gitignoré après que la bascule de variante y a fait entrer
  `ANTHROPIC_AUTH_TOKEN` le 30/11 — clé déplacée vers `settings.local.json` avant commit, jamais
  entrée dans l'historique). Seule `.mcp.json` (portée projet, sans secret) reste suivi côté
  config. Ne jamais committer une clé, quel que soit le fichier.
- **`settings.local.json` est chargé en permanence, quelle que soit la variante active** : il ne
  doit **jamais** porter d'env de variante (`ANTHROPIC_AUTH_TOKEN`, `ANTHROPIC_BASE_URL`,
  `ANTHROPIC_MODEL`…). Incident du 01/12 : la clé DeepSeek déplacée dedans s'injectait aussi dans
  la variante `.natif_` → auth rejetée par api.anthropic.com (« login perdu »). Une clé de
  variante ne vit que dans le fichier de cette variante (`.deepseek`, gitignoré) et dans le
  `settings.json` actif (gitignoré).
- **Hooks** : le bloc `SessionStart` vit dans `.claude/settings.local.json` (gitignoré, jamais
  écrasé par les bascules de variantes) et restaure : (1) la clé SSH GitHub depuis
  `/workspace/.secrets-ssh/` ; (2) le login Claude/MCP depuis `/workspace/.claude/.credentials.json`
  vers `/root/.claude/.credentials.json`. Ne pas mettre les hooks dans `settings.json` ni dans les
  variantes : ils disparaîtraient à la bascule ou se déclencheraient deux fois.
- **Login Claude OAuth** : vit dans `/root/.claude/.credentials.json` (volatil ; access token
  ~24 h, refresh token limité). Copie durable : `/workspace/.claude/.credentials.json`
  (gitignorée), rafraîchie le 01/12/2026, refresh valable jusqu'au 25/12/2026. Si la variante
  natif n'a pas servi d'ici là : refaire `claude login`, puis recopier
  `/root/.claude/.credentials.json` → `/workspace/.claude/.credentials.json`.
- **Sessions parallèles et login** : un jeton OAuth vit par **processus** (en mémoire). Les refresh
  tokens tournent : une session dont le jeton mémoire est antérieur à un login/refresh d'une autre
  peut être déclarée « Login expired » et **vider** le fichier partagé (`expiresAt: 0`, constaté le
  01/12). Le login est coûteux (code par email, délai d'arrivée, validité courte du code). Règles :
  (1) si une **ancienne** session réclame un login alors que la copie durable est bonne → **ouvrir
  une session neuve** (elle lit le fichier), pas de `/login` ; (2) `/login` seulement si une session
  neuve échoue aussi ; (3) après **tout** `/login`, resynchroniser immédiatement la copie durable
  (`cp /root/.claude/.credentials.json /workspace/.claude/.credentials.json`) — jamais l'inverse.
  Reconfirmé le 14/12 en pleine tâche, creusé plus loin : `/proc/uptime` montrait 22h30 sans
  interruption ce jour-là, donc pas un redémarrage de conteneur. Cause réelle : 5 process
  `claude` en parallèle dans ce même conteneur (panes tmux/ttyd, tous via `go-claude.sh`), sous le
  même compte Anthropic — chaque réauth de l'un invalide le jeton mémoire des autres. Explique
  sans doute pourquoi les collègues (session unique ?) n'ont pas le problème — à confirmer. Ne pas
  boucler `/login` côté perdant : vérifier l'état du jeton (métadonnées seulement, jamais le token
  en clair) avant de réessayer, et privilégier la session qui a déjà un jeton valide.
- **Flux OAuth in-chat Jira** (`mcp__atlassian__authenticate` / `complete_authentication`,
  déclenché quand le serveur MCP atlassian refuse la session en cours) : distinct du `claude mcp
  login` CLI ci-dessus. Fenêtre de validité courte — a échoué 2 fois de suite le 07/12 (« no
  OAuth flow is in progress ») avant de passer au 3ᵉ essai, y compris une fois où l'utilisateur
  avait fait l'enchaînement sans délai perceptible ; pas de cause confirmée (peut-être une
  reconnexion automatique du harness en arrière-plan qui invalide le flux en cours). Pas de
  contournement connu : prévenir l'utilisateur de faire tout l'enchaînement (ouvrir le lien,
  valider sur Atlassian, coller le callback) sans pause, et s'attendre à devoir réessayer. Après
  succès, resynchroniser `/root/.claude/.credentials.json` → copie durable comme pour un `/login`
  classique.
- **`/login` Anthropic quasi-quotidien** : le daemon de refresh proactif meurt sans log propre à
  chaque arrêt du conteneur (Docker Desktop fermé le soir) et ne retrouve pas de token valide au
  redémarrage à froid. Rupture nette le 03/12 (avant cette date, le daemon survivait même à un
  week-end de 3 jours) ; cause exacte non identifiable depuis ce conteneur (pas de visibilité
  côté serveur Anthropic). Fix tenté le 10/12 — `claude setup-token` → `CLAUDE_CODE_OAUTH_TOKEN`
  dans le bloc `env` de `.claude/settings.local.json` (token dupliqué dans
  `.secrets-ssh/anthropic-setup-token`) — **n'a pas réglé le problème** : re-`/login` encore
  nécessaire le 14/12, plusieurs fois dans la même session. À vérifier : est-ce que le bloc `env`
  de `settings.json` alimente réellement l'auth de la CLI elle-même, ou seulement ses
  sous-process (Bash) — sinon ce token n'a jamais pu servir pour l'auth principale.
- **Resynchro après `/login` : vérifier, ne pas supposer** — trouvé le 14/12 : la copie durable
  n'avait pas été resynchronisée depuis le 10/12 (4 jours, plusieurs `/login` entre-temps), donc
  chaque redémarrage de conteneur restaurait un token déjà mort. Corrigé le 14/12. En cas de
  doute, `stat` les deux fichiers plutôt que de supposer que l'étape a eu lieu.
- **Flux in-chat Atlassian** : « No OAuth flow is in progress » récurrent (07/12, 09/12), pas de
  correctif connu ; enchaîner lien → validation → callback sans pause, réessayer si échec. Pas
  d'expiry trackée côté `mcpOAuth` (`expiresAt: null`, vérifié 14/12) — ce n'est donc pas un
  problème d'expiration. Piste non testée : `claude mcp login atlassian --no-browser` (CLI) au
  lieu du flow in-chat. **Piste testée le 16/12/2026, verdict : ne PAS utiliser.** Le CLI exige
  un TTY (relayé via un PTY maison, ça tourne) mais son échange de code échoue systématiquement
  « authorization_code is invalid », même avec un code frais de 41 s — et un échange manuel
  direct (`auth.atlassian.com/oauth/token`, métadonnées de l'issuer
  `auth.atlassian.com/VCeDsk8ZHncYF1g234fKtc4lNipbBhu3`, PKCE maison) échoue pareil ; la
  passerelle `mcp.atlassian.com/*/token` répond Cloudflare 1010 (réservée au client officiel).
  L'échange/refresh ne passe que par la passerelle avec les secrets du client officiel — seul
  le flow intégré de l'application peut le faire. **Le `/mcp` de la session a fonctionné du
  premier coup** (« Signed in and connected ») : c'est LA voie à demander à Christophe quand le
  MCP se déconnecte, puis resynchroniser `/root/.claude/.credentials.json` → copie durable.
  Attention : les tentatives CLI échouées **vident l'entrée mcpOAuth atlassian du fichier**
  (`/root` d'abord ; la copie durable n'est pas touchée par le CLI — vérifié).
- **Token longue durée câblé le 14/12** : `/root/.bashrc` (et le `Dockerfile`, pour survivre au
  rebuild — bloc juste avant `WORKDIR`) exporte `CLAUDE_CODE_OAUTH_TOKEN` depuis
  `/workspace/.secrets-ssh/anthropic-setup-token` au démarrage du shell, avant tout lancement de
  `claude`. La valeur ne vit jamais dans l'image, seule la lecture conditionnelle y est backée —
  donc une rotation du token ne demande pas de rebuild, juste réécrire ce fichier. Retiré en même
  temps : l'entrée `CLAUDE_CODE_OAUTH_TOKEN` du bloc `env` de `settings.local.json` (n'atteint
  que les sous-process, pas l'auth de la CLI elle-même — probablement la vraie cause du
  "login à chaque session"). Le fichier contient encore le token du 10/12, exposé par erreur
  dans un transcript le 14/12 : **à régénérer par Christophe** (`claude setup-token` dans un
  bash séparé — `claude.bat <session> bash` — jamais collé dans le chat), puis écraser le même
  fichier. Testé le 14/12 après remplacement du token par Christophe : **toujours pas pris en
  compte** — cause réelle trouvée le soir même, pas juste un parent shell périmé : `go-claude.sh`
  tourne en `bash go-claude.sh` (script non-interactif), qui ne source **jamais** `.bashrc`, même
  des heures après l'édition (vérifié via `/proc` sur une session démarrée à 17h55, après
  l'édition de 09h36 — variable absente). `.bashrc`/`Dockerfile` ne peuvent donc jamais atteindre
  une session lancée par ce chemin. Fix : le même export vit maintenant directement dans
  `go-claude.sh`, le vrai point d'entrée de toutes les sessions. Reste à vérifier : un restart
  complet du conteneur.

---

## Mémoire et après rebuild

- Banc durable : `/workspace/.claude/projects/-workspace/memory/`, configuré par
  `autoMemoryDirectory` dans `.claude/settings.local.json` (fichier non suivi par git). ⚠️
  cette clé est ignorée si elle est écrite dans `.claude/settings.json`.
- `/root` est volatil : après `claude.bat … build`, le hook `SessionStart` (dans
  `settings.local.json`) restaure la clé SSH **et** les credentials OAuth Claude/MCP
  (`claudeAiOauth` + `mcpOAuth`). Si Jira MCP reste déconnecté malgré le hook, refaire le login
  MCP Atlassian et recopier `/root/.claude/.credentials.json` vers la copie durable.
- Plusieurs sessions/conteneurs et plusieurs outils (Claude, Codex, OpenCode) peuvent écrire le
  même `/workspace` : relire avant d'éditer, ne jamais lancer `git add -A`, `git reset --hard`
  ou `git clean -fd` sur l'arbre, ne pas supprimer un fichier qu'on n'a pas créé.
- Ne jamais afficher un secret réel dans la conversation (les transcripts sont sur disque) :
  écrire la valeur directement dans un fichier sans la faire passer par la sortie. Piège vécu le
  14/12 : un `grep` sur `.bash_history` et un `Read` de `settings.local.json` ont chacun affiché
  `CLAUDE_CODE_OAUTH_TOKEN` en clair dans le transcript — passer par `jq`/`python3` pour
  n'extraire que les clés/métadonnées avant d'inspecter un fichier qui peut contenir un secret.

---

## Vérification avant livraison

- `php -l` sur chaque fichier PHP touché ; `bash -n` sur les scripts shell.
- Vérifier les hypothèses dans les sources primaires avant tout chiffre ou conclusion.
- Ne jamais générer d'URL : décrire la navigation ou demander le lien.
