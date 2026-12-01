---
name: gp2804_base_vierge
description: "Base vierge gp2804 — RECRÉÉE le 26/11/2026 directement depuis gp3701 (TOURS) avec gp3301, plus par copie de gp3301 ; nom d'agence par défaut à ajuster"
metadata:
  node_type: memory
  type: project
  originSessionId: 03461894-b3b0-4e0a-ad81-5c52cdf22e7a
  modified: 2026-11-26T15:06:03.473Z
---

**État courant (26/11/2026)** : gp2804 a été supprimée puis recréée **directement depuis
gp3701** (copie prod TOURS restaurée en recette le 26/11/2026), en même temps que gp3301 —
la variante « copie d'une base vierge » (clone_gp3301_vers_gp2804.sh) n'est plus utilisée.
Script commun paramétré :
`sources/scripts-sql/GPLearn/OperationsPonctuelles/clone_gp3701_vers_base_vierge.sh gp2804 --force`.

Contenu livré (vérifié en base) : 242 tables / 28 vues / 387 routines / 157 triggers ;
40 référentiels ; agence `2804` « ECF 2804 » (codep '28000', ville vide) ; 70 produits sans
prix ; `dossier` « ECF 2804 » v537 agence_pri 2804 ; 5 groupes génériques (groupe Agence
nommé `2804`) ; 0 utilisateur ; `trace` purgée ; `subdir_robot_etats`→gp2804 ; déclarée dans
bases_serveurs (type `GP-Learn`).

**À ajuster par Christophe** : nom officiel de l'agence 2804 (posé « ECF 2804 » faute
d'information).

**Why** : demande du 26/11/2026 de tout recréer depuis gp3701 (et non plus gp2804 ← gp3301 ←
gp3101, chaîne de copies successive).

**How to apply** : idem gp3301 — pour une nouvelle base, ajouter une branche `case` dans
`clone_gp3701_vers_base_vierge.sh`. Le 26/11 a aussi montré que l'ancienne méthode en 3 scripts
séparés (clonage / dossier / groupes) exposait à l'oubli de `dossier` (login impossible) —
le script unique les réunit. Cf. [[project_gp3301_base_vierge]] et
`sources/scripts-sql/GPLearn/CLAUDE.md` § Bases vierges.
