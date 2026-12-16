---
name: check-precedent-before-building
description: Avant d'écrire du SQL/outillage pour une opération récurrente sur GPLearn (recodage, fusion, migration), chercher l'existant d'abord — confirmé par Christophe le 16/12/2026
metadata:
  type: feedback
  originSessionId: unknown
  modified: 2026-12-16T09:03:07.364Z
---

Avant de construire un script bespoke pour une opération qui ressemble à quelque chose de
"déjà fait ailleurs" dans l'écosystème GPLearn (recodage de produits, fusion de bases, migration
de structure...), chercher d'abord l'existant : `grep -rl <mot-clé>` dans `sources/scripts-sql/
GPLearn/` et lire `sources/scripts-sql/GPLearn/CLAUDE.md` (section "Pièges" de l'opération
concernée). Les patterns déjà rodés (fonctions stockées comme `FRecodeProduit`/
`FRecode1ProduitL`, scripts `OperationsPonctuelles/recode_produits_<base>.sql`, lanceurs
`applisWeb/bddTools/run_recode_produits.php`) encodent des leçons chèrement apprises
(couverture de tables, gestion des 22 triggers, stratégie de collision) qu'un script écrit from
scratch ne couvre pas forcément.

**Why** : en recodifiant les produits de gp3301 le 15-16/12/2026 (ECT-498), j'ai écrit mes
propres requêtes SQL (grep exhaustif de colonnes `produit*`, gestion ad hoc des collisions par
fusion-somme) sans savoir que `FRecodeProduit` existait déjà, éprouvé sur gp1702/gp4102/gp1301/
gp1302/gp1306/gp6202, avec sa propre doc de pièges dans `scripts-sql/GPLearn/CLAUDE.md` §
"Recodification produits gp1301/gp1302/gp1306/gp6202". Je l'ai découvert par hasard (log de
push bddTools de Christophe mentionnant un autre script), pas par une recherche préalable.
Christophe : « bien d'avoir retrouvé les travaux précédentes... tu aurais pu commencer par ça,
next time. » Dans ce cas précis, aucune donnée n'a été perdue (vérifié après coup : les tables
couvertes par `FRecodeProduit` et absentes de ma propre recherche étaient toutes à 0 ligne pour
les codes concernés) — mais ça a coûté plusieurs itérations évitables, et l'approche de
collision (fusion par somme) a divergé de la convention établie (`UPDATE IGNORE` + purge des
orphelines, perte assumée) sans que ce soit un choix délibéré au départ.

**How to apply** : pour toute tâche GPLearn qui sent le "déjà fait" (recodage, fusion d'agences,
migration de référentiel, purge...), passer 2 minutes à chercher l'existant avant d'écrire quoi
que ce soit — même si l'investigation directe (grep information_schema, tests sur recette)
reste nécessaire ensuite pour vérifier que le cas précis est bien couvert. Voir aussi
[[project_logeplan_import_gp3301]] pour le détail de cet épisode, et
[[reference_memoire_emplacement_durable]] pour le fonctionnement de ce banc mémoire.
