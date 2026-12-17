---
name: project_ect540_gp3101_facturation_bugs
description: "ECT-540 — 4 symptômes facturation GPLearn ECF SUD OUEST (gp3101) : 2 bugs corrigés, 1 fausse piste écartée, 1 résolu par rafraîchissement"
metadata:
  node_type: memory
  type: project
  originSessionId: da34976c-2f01-4ea8-9927-ae5398921c23
  modified: 2026-12-17T09:20:08.161Z
---

Diagnostic posé et traité le 17/12/2026 sur gp3101 (base ECF SUD OUEST, rapatriée en recette
par Christophe le jour même). Diagnostic + corrections commentés sur ECT-540 (comments 79435,
79436). Les 4 symptômes de Julie (financement SUD OUEST) n'ont PAS de cause commune :

- **Clôture élève sans effet (mode Conso/"C") — CORRIGÉ en source, pas committé.**
  `PSoldeComptePD` (`scripts-sql/GPLearn/SolderComptes.sql`) testait la même garde
  `Venc-Vfact-Vdiff` pour les 3 modes E/F/C ; le mode C a maintenant sa propre garde
  `Vconso-Vfact-Vdiff` / `Vconso-Venc`. Déployé et testé sur gp3101 (`CREATE PROCEDURE` sans
  erreur).
- **Facturation à 0€, produit pas affecté — CORRIGÉ en source, pas committé.** `PEtablirFacture`
  (même fichier) committait l'entête `factures` + l'allocation `aff_plg_lfac` AVANT une
  jointure stricte sur `produits` qui pouvait échouer en silence (code produit historique
  absent du catalogue — gp3101 a des milliers de lignes `plg_arg` avec des codes du type
  `_RPO`/`5LCP`/`RLP3`, PAS un problème de `produit_facturation`/LCPx comme supposé au départ :
  vérifié que LCP1-4/PPHx ont bien leur propre ligne `produits` avec prix, donc jamais concernés
  par ce bug précis). Passé en LEFT JOIN + repli de prix à 0€. Confirmé sur facture réelle
  n°228413 (86038, créée 08/12 — jour du mail de Julie) : entête committé, zéro ligne.
- **Écart de quantité (leçon collective) — PAS UN BUG, code non touché.** Piste initiale
  (mémoire 222j + fork) : `PFacAutoPlgAFactFromTiersStage` facture `pa.qte` (durée totale du
  créneau) sans diviser par élève. **Infirmée par la donnée réelle** : sur la leçon collective
  du 15/09 (962375/962376, 7 élèves), les 5 élèves NON cités par Julie (86032, 87282, 87294,
  87295, 87297) passent par ce même mécanisme et leurs factures sont correctes — diviser la
  qte casserait ce fonctionnement pour tout le parc GPLearn. Leçon : une mémoire de 222 jours
  non reverifiée contre des données réelles peut décrire un comportement voulu comme un bug.
- **Solde dû 139€ résiduel (86038/86327) — RÉSOLU, pas un bug de code.** `clotureprd` affichait
  exactement 2× le montant facturé (139→278, 119→238) pour ces 2 fiches SEULEMENT parmi les 7
  de la même leçon. Rejouer manuellement `PrepareVplg_conso`→`PrepareVplg_conso_tiersprod` sur
  tables temporaires (sans toucher les tables réelles) avec une `SelTiersFacture` propre a
  produit directement la bonne valeur (139/119) — la logique de calcul est saine, c'était un
  instantané `clotureprd`/`cloturefac` figé et faux hérité d'un run antérieur anormal
  (mécanisme exact non reconstituable, tables de travail non persistantes). **Corrigé en
  exécutant `CALL ReDoCloture()` sur gp3101** (mécanisme officiel et routinier, 34 exécutions
  historiques avant celle-ci) : 356 140 lignes clotureprd/cloturefac rafraîchies pour 69 136
  élèves, dates de clôture (`dossier`) inchangées (31/10/2026), 86038/86327 affichent
  maintenant 139€/119€. Hypothèse ouverte non vérifiée : le symptôme "qté 10 vs 5" (fiche non
  précisée par Julie) pourrait être la même classe d'instantané périmé, donc déjà résolu par
  ce même rafraîchissement.

**Commits (dépôt `sources/scripts-sql`, push/MR par Christophe)** : branche `ECT-540` créée
par plumbing depuis `origin/recette` (working tree laissé sur `ECT-487` car d'autres
modifications non commitées y traînent — `CLAUDE.md`/`METHODE-BASE-VIERGE.md`, pas à nous).
- `8f38e5a` — `GPLearn/SolderComptes.sql` (les 2 correctifs), commit `7dbb638` — note
  `GPLearn/CLAUDE.md` (ajoutée par plumbing sur la base de origin/recette, pas la copie
  disque). `git diff origin/recette ECT-540` = 2 fichiers, +28/-7. Pas encore poussée.
  Le fichier `SolderComptes.sql` du working tree a été normalisé en LF (les autres .sql du
  dépôt restent en CRLF sur disque : drift CRLF cosmétique connu, `git diff --ignore-cr-at-eol`).

**Reste à faire** : push + MR de la branche `ECT-540` par Christophe ; déploiement recette/prod
à sa charge habituelle ; confirmation de Julie que les 3 fiches sont propres ; surveiller si
l'écart de quantité réapparaît sur une fiche précise (symptôme encore non rattaché).

**Why** : Christophe a rapatrié gp3101 en recette spécifiquement pour ce diagnostic (ticket
ECT-540, priorité High, sprint actif #2611) ; Julie est bloquée pour sa clôture comptable.

**How to apply** : reprendre avec « reprends l'audit ECT-540 ». `SolderComptes.sql` est
partagé par TOUTES les bases GPLearn — fort rayon d'impact, MR obligatoire (jamais de commit
direct), cf. [[feedback_toujours_mr_jamais_push_direct]]. `ReDoCloture()` est safe à relancer
sur une base recette pour rafraîchir un instantané suspect (ne fait que relire/réécrire les
dates de clôture à l'identique).
