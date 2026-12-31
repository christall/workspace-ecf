---
name: project-ect588-validation-heures-zero
description: "ECT-588 — demande de Bénédicte Brunet : les heures retombent à 0 après validation par le responsable (tableau d'heures)"
metadata:
  node_type: memory
  type: project
  originSessionId: current
  modified: 2026-12-31T09:04:37.671Z
---

Ticket **ECT-588** créé le 31/12/2026 (Bug, High, epic **ECT-21 INTRANET** — pas PlanniFProWeb ni
GPLearn, confirmé par précédent Jira —, sprint 5929 actif, assigné Christophe) à partir d'une
demande mail de Bénédicte Brunet (30/12, objet « Problème validation des heures »).

- **Symptôme rapporté** : plusieurs responsables valident les heures dans le tableau d'heures,
  les valeurs remontent à zéro après validation ; contournement actuel = tout refaire jour par
  jour dans le planning compilé.
- **Confirmé par capture d'écran** (`sources/Echanges_claude_code/8b6bb2ae-a8fe-44ab-92a0-fdd0de50b015.png`) :
  flux à 3 étapes « calcul planning » → « saisie formateur » → « validation responsable » — les
  deux premières étapes reportent bien les heures, la 3e les remet à 0.00/0.
- **Pas encore fait** : aucune investigation de cause — seul le ticket a été créé (demande du
  jour = "fait un ticket", pas l'analyse).
- **Piste technique repérée par grep, non vérifiée** : module probable
  `sources/applisWeb/gestion/serverside/arganClient/` (`tableauDHeures.js`, `saisieHeures.php`) —
  trouvé en grepant les libellés visibles sur la capture ("validation responsable", "saisie
  formateur", "ticket resto").
- **Epic confirmé par précédent réel, pas supposé** : JQL sur "tableau d'heures"/"Argan"/
  "arganClient"/"saisieHeures" remonte ECT-447 (Erreur CORS tableau d'heures, High, ECT-21),
  ECT-214, ECT-306, ECT-163, ECT-568 — tous parentés à **ECT-21 INTRANET**. Le code vit sous
  `applisWeb/gestion/`, pas `applisWeb/intranet/`, mais le regroupement Jira est fonctionnel
  (portail intranet RH/heures), pas calqué sur l'arborescence du dépôt.
- **Piste à vérifier avant de rapprocher les tickets** : **ECT-183** (même epic, ouvert depuis
  06/2026, To Do (Dev), priorité Low, assigné Christophe) — « tableau d'heures, la validation des
  heures va chercher dans un dossier lié symboliquement "serverside" => revoir le chemin ».
  Même étape (validation), même famille de symptôme (chemin/exécution cassée à la validation),
  **mais pas la même formulation** (ECT-183 ne mentionne pas de remise à zéro) — à confirmer
  techniquement avant de fusionner ou lier, pas une conclusion du jour.
- **Priorité High décidée par Claude** (pas demandée explicitement) : plusieurs responsables
  bloqués sur un workflow RH régulier, contournement manuel chronophage ; cohérent avec ECT-447
  (High) sur la même fonctionnalité.

**Why** : évite de reperdre le fil (recherche Epic + repérage ECT-183) si la session reprend
plus tard sans ce contexte.
**How to apply** : reprendre avec « reprends ECT-588 ». Prochaine étape = lire ECT-183 en détail
(description/historique) et tester en recette si la validation du tableau d'heures écrase
réellement les valeurs côté `arganClient`, avant de proposer un correctif.
