---
name: project-cors-plannifproweb
description: "Correctif CORS endpoints XHR planningsCompiles (ECT-447) — poussé en MR vers recette le 01/12 après un incident de contamination php8.5 corrigé le même jour"
metadata:
  node_type: memory
  type: project
  originSessionId: ed20069c-2c3b-4c64-b5c4-64a2d1328d15
  modified: 2026-12-01T15:10:15.367Z
---

« Erreur CORS » (HTTP 200 mais réponse bloquée) sur recette-php8.5 et prod php8.5 : la page `applisWeb/gestion` appelle les endpoints `planningsCompiles` en XHR cross-origin (`INTRANET_PLANNIFPROWEB_URL` absolue, hôte différent), sans en-tête ACAO côté PlanniFProWeb. Localhost OK car env absente → repli relatif même origine.

Corrigé le 30/11/2026 — bloc ACAO `*` + court-circuit OPTIONS en tête de 4 fichiers : `parametres_saisies.php`, `saisies_heures_compilees_beta.php`, `saisies_heures_compilees.php`, `enregistrement_heures.php` + section dans `PlanniFProWeb/CLAUDE.md` § CORS. Commité le 30/11 sur 2 branches locales basées sur `a77e9a1` (le commit ECT-359 côté fork) : `ECT-447` (36011d7, pour recette) et `ECT-447-php85` (3ccdc81, pour php8.5_corrigée). Ticket Jira ECT-447 « Erreur CORS tableau d'heures ».

**Incident du 01/12/2026 — contamination de `recette` par le merge `ECT-447`, détecté et corrigé le même jour.** La branche `ECT-447` avait été créée depuis `a77e9a1` (lignée du fork) au lieu de `recette` — son merge (`1d5f936`, 07:50 UTC) a importé toute la généalogie php8.5 dans `recette` (139 fichiers vs les 4 attendus : `tcpdf.php`, plusieurs `PHPExcel/*`, 3 copies de `php7.php`, plusieurs `sqlConnect*.php`). Détecté sur simple inquiétude de Christophe (« gros écart recette/production »), confirmé par analyse de généalogie git (`git merge-base --is-ancestor`), pas par supposition. Corrigé par `git revert -m 1` du merge contaminé + réapplication manuelle du contenu réel du ticket (42 lignes, vérifié identique bit à bit au commit original) — zéro réécriture d'historique public.

**Rebond : le correctif avait d'abord été poussé directement sur `recette`** (`git push origin <branche>:recette`) plutôt que via MR — cf. [[feedback_toujours_mr_jamais_push_direct]]. Annulé proprement (nouveau `git revert`, pas de `--force`) à la demande de Christophe, puis repoussé sous forme de branche `fix-ect447-recette-contamination` destinée à une MR.

**Why:** push/MR GitLab = toujours à la charge de Christophe (pas de SSH GitLab depuis le conteneur).

**How to apply:** reprise = vérifier l'état de la MR `fix-ect447-recette-contamination → recette` (MR !127, confirmée ouverte le 01/12 sur GitLab, mentionnée automatiquement sur ECT-447) et si `ECT-447-php85` (3ccdc81, MR !124 → `php8.5_corrigée`) a aussi été mergée. Piège généralisable : avant de créer une branche destinée à `recette`, vérifier avec `git log -1 --format=%H` que le point de départ est bien un ancêtre de `recette`/`origin/recette`, pas d'une autre lignée (fork) — un simple partage de HEAD entre deux `git checkout -b` consécutifs suffit à reproduire l'incident.

**Jira** : incident + résolution commentés sur ECT-447 le 01/12 (commentId 78237, en français, résume le mécanisme et renvoie vers la MR !127 déjà liée automatiquement par l'intégration GitLab). Les mentions automatiques de commits/MR étaient déjà présentes sur le ticket (bot Rémy BACH) mais sans narration du pourquoi — c'est ce que le commentaire ajoute.

**Point ouvert, non résolu, pas de risque prod (documentation seulement), trackée sur ECT-506** : en réparant, découverte que le `CLAUDE.md` de `recette` faisait 2101 lignes avant la contamination (fusion pph, incidents Nevea détaillés) contre 296 sur le fork — le merge contaminé l'a réduit à 377 lignes, et un collègue (Alexis, branche `features_alexis`) a construit par-dessus cette version déjà appauvrie. Pas restauré (risque de conflit avec son travail, pas un risque de prod) — ticket ECT-506 créé (Tâche, epic ECT-210 PLANNIFPROWEB, sprint actif 5929) pour arbitrage par Christophe. Détail dans `sources/PlanniFProWeb/CLAUDE.md`.
