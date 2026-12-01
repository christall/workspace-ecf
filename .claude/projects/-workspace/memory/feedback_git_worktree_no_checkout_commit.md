---
name: feedback-git-worktree-no-checkout-commit
description: "git worktree add --no-checkout laisse l'index vide → un commit dans ce worktree supprime tout l'arbre du dépôt ; toujours read-tree/checkout avant de committer"
metadata:
  node_type: memory
  type: feedback
  modified: 2026-11-30T16:36:51.836Z
  originSessionId: f31ba417-3f97-4940-9c2f-2c6e9b4b250b
---

**Piège vécu le 30/11/2026** (commit pdo_4d sur la branche ECT-494 du dépôt `sources/applisWeb`) :
`git worktree add --no-checkout -b <branche> <chemin>` crée le worktree sans peupler le working
tree **ni l'index**. Un `git add <nouveaux-fichiers>` + `git commit` produit alors un commit qui
**supprime tout l'arbre** (25 393 fichiers) sauf les fichiers ajoutés — l'index vide est
interprété comme « tout le contenu de HEAD a disparu ».

**Why:** le commit photographie l'index ; avec `--no-checkout`, l'index n'a jamais reçu l'arbre
de la branche de base. C'est exactement ce qui s'est produit (commit de suppression massive,
rattrapé car jamais poussé : reset --soft + read-tree + re-commit).

**How to apply:** dans un worktree créé avec `--no-checkout`, avant tout commit :
`git read-tree <base>` (peuple l'index sans toucher le working tree sparse), ou créer le
worktree AVEC checkout. Après tout commit, toujours vérifier la portée :
`git diff --stat <base> HEAD` et `git diff --name-only <base> HEAD | grep -v '<dossier>'`.
