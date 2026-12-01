---
name: gp3301_base_vierge
description: "Base de travail vierge gp3301 (Bordeaux) — RECRÉÉE le 26/11/2026 depuis gp3701 (TOURS) en même temps que gp2804, via le script unique clone_gp3701_vers_base_vierge.sh"
metadata:
  node_type: memory
  type: project
  originSessionId: 03461894-b3b0-4e0a-ad81-5c52cdf22e7a
  modified: 2026-11-26T15:06:01.123Z
---

**État courant (26/11/2026)** : gp3301 a été supprimée puis recréée depuis **gp3701** (copie
prod TOURS restaurée en recette le 26/11/2026), en même temps que gp2804 — les deux bases
sont désormais construites directement depuis gp3701 par le même script paramétré :
`sources/scripts-sql/GPLearn/OperationsPonctuelles/clone_gp3701_vers_base_vierge.sh gp3301|gp2804 [--force]`
(remplace clone_gp3101_vers_gp3301.sh, dossier_gp3301.sh, groupes_generiques_gp3301.sh et
clone_gp3301_vers_gp2804.sh, conservés pour historique).

Contenu livré (vérifié en base) : **242 tables / 28 vues / 387 routines / 157 triggers**
(structure gp3701 de 266 tables moins 24 tables de sauvegarde/travail), 40 tables
référentielles copiées, agence unique `3301` « Bordeaux », 70 produits sans prix, options 52
(secrets filtrés), `dossier` « ECF BORDEAUX » v537 agence_pri 3301, 5 groupes génériques
(Bordeaux 2, Responsable 75, Secrétaire 68, Moniteur 20, GP_Support 96 = 261 dts_gu),
`trace` purgée, production à zéro.

Écarts vs la création du 19/11 depuis gp3101 : gp3701 n'a pas le module CRM/FPLearn (tables
statuts_opportunites_sto / type_de_lien_tdl / type_de_rdv_trv absentes, pas seulement vides),
+2 référentiels (docx_modele_orig_pros 254, pdg_quizz_valid 48), 1 vue invalide de la source
exclue (vd_robot_email_agence), groupes relus par id (Responsable 2, Secrétaire 4, Moniteur 3,
GP_Support 104) → effectifs différents des 92/48/22/96 d'avant.

Restent valides (décisions 19/11) : 5 groupes génériques, Moniteur resserré hors catégories
« (modifier) », catalogue `droits` copié mais affectations vides, `dossier` obligatoire pour
le login AD, clôtures `0000-00-00` par défaut, repli `g_user_agences` de `PLogin_`.
L'utilisateur de test qui existait dans l'ancienne gp3301 a été détruit avec elle (à recréer
par connexion AD).

**Why** : demande Christophe du 26/11/2026 — « tu supprimeras gp3301 et gp2804 existantes et
les recréeras à partir de gp3701 » (source plus fraîche que gp3101).
**How to apply** : pour une 3e base vierge, ajouter une branche `case` dans
`clone_gp3701_vers_base_vierge.sh` (code/nom/codep/ville d'agence + nom du groupe Agence).
Détail et pièges : `sources/scripts-sql/GPLearn/CLAUDE.md` § Base vierge gp3301 ;
cf. [[project_gp2804_base_vierge]].
