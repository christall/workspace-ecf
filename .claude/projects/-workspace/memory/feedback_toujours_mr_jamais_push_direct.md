---
name: feedback-toujours-mr-jamais-push-direct
description: "sur les dépôts sources/* GitLab, tout changement vers recette/production passe par une Merge Request, jamais un push direct même en fast-forward"
metadata:
  node_type: memory
  type: feedback
  originSessionId: 9433072e-1905-40e1-a809-ac23e24bab7f
  modified: 2026-12-01T14:06:03.354Z
---

Ne jamais pousser directement vers `recette`/`production` avec un refspec du type
`git push origin <branche>:recette` — même quand c'est un fast-forward propre et le
contenu vérifié. Toujours pousser la branche sous son propre nom et laisser
Christophe ouvrir la Merge Request sur GitLab.

**Why:** corrigé le 01/12/2026 après l'avoir fait une fois sur `PlanniFProWeb` — « j'aurais
préféré que ça passe par une MR ». Rétrospectivement cohérent avec l'historique du dépôt :
chaque commit observé sur `recette` dans cette investigation était un commit de merge
(`Merge branch 'X' into 'recette'`), jamais un commit nu — la MR est la convention de
l'équipe (traçabilité, revue), même quand GitLab ne la force pas techniquement
(le push direct n'a pas été rejeté par une règle de branche protégée, il a juste été
jugé non désirable). Voir [[project_cors_plannifproweb]] pour l'incident complet.

**How to apply:** avant tout `git push` vers `sources/*` qui toucherait `recette` ou
`production`, pousser sous le nom de la branche de travail (jamais avec `:recette`/
`:production` en cible) et proposer la MR — y compris pour un correctif urgent ou une
annulation de commit (comme pour défaire ce même incident, qui a quand même été poussé
en direct sur `recette` une seconde fois, mais explicitement comme un rollback hors MR,
pas comme le correctif lui-même).
