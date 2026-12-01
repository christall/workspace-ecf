---
name: project-cors-plannifproweb
description: "Correctif CORS des endpoints XHR planningsCompiles (ECT-447) — commité sur 2 branches locales le 30/11, push/MR à la charge de Christophe"
metadata:
  node_type: memory
  type: project
  originSessionId: ed20069c-2c3b-4c64-b5c4-64a2d1328d15
  modified: 2026-11-30T15:47:54.524Z
---

« Erreur CORS » (HTTP 200 mais réponse bloquée) sur recette-php8.5 et prod php8.5 : la page `applisWeb/gestion` appelle les endpoints `planningsCompiles` en XHR cross-origin (`INTRANET_PLANNIFPROWEB_URL` absolue, hôte différent), sans en-tête ACAO côté PlanniFProWeb. Localhost OK car env absente → repli relatif même origine.

Corrigé le 30/11/2026 — bloc ACAO `*` + court-circuit OPTIONS en tête de 4 fichiers : `parametres_saisies.php`, `saisies_heures_compilees_beta.php`, `saisies_heures_compilees.php`, `enregistrement_heures.php` + section dans `PlanniFProWeb/CLAUDE.md` § CORS. **Commité le 30/11 dans `sources/PlanniFProWeb`** (à la demande explicite de Christophe, identité passée en env) sur 2 branches locales basées sur a77e9a1 (le commit ECT-359, mergé dans recette ET php8.5_corrigée le 27/11) : `ECT-447` (36011d7, pour MR → recette) et `ECT-447-php85` (3ccdc81, pour MR → php8.5_corrigée). Ticket Jira = ECT-447 « Erreur CORS tableau d'heures » (statut « Terminé(e) » au 30/11, à rouvrir éventuellement).

**Why:** le push passe par Windows (pas de SSH GitLab depuis le conteneur) — tant que Christophe n'a pas pushé et fait les MR, le symptôme persiste sur recette/prod.

**How to apply:** reprise = vérifier `git log --oneline ECT-447 ECT-447-php85` dans `sources/PlanniFProWeb` et l'état des MR sur GitLab. Piège du dépôt : la branche locale `recette` est figée au 01/10/2026 — toujours baser les branches sur a77e9a1 ou sur origin/* après fetch Windows, jamais sur `recette` locale. Changer `INTRANET_PLANNIFPROWEB_URL` n'est PAS une alternative (l'URL est déjà la bonne — cf. [[feedback_sources_edits_not_deployed]]).
