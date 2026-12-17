---
name: project-ect547-ect548-suppression-agence
description: "ECT-547/548 — supprimer une agence GPLearn laisse ses offres publiées sur l'eShop ; faits vérifiés code+BDD 17/12, réponse métier de Christophe en attente"
metadata:
  node_type: memory
  type: project
  originSessionId: b373d473-4730-48b1-a4b5-c066a6519b12
  modified: 2026-12-17T10:14:35.665Z
---

Vérifié le 17/12/2026 (code + bases recette gp8602/gp8620 restaurées par Christophe) : toutes les affirmations du mail d'Alexis (ECT-548) sont exactes — `supprimer1agence.sql.php` ne supprime que `agences` ; un modèle publié d'agence supprimée reste en vente sur l'eShop mais invisible dans GPLearn ; les stages restent visibles et publiés. Détails et chemins : `sources/GPLearn/CLAUDE.md` § « Suppression d'agence et restes d'offres/stages ».

Données recette : gp8602 = 8611 absente d'`agences`, 54 modèles à 8611 (12 publiés : 206, 207, 208, 210, 218, 219, 256, 257, 259, 261, 263, 334), ZALA orpheline aussi (60 modèles, 1 publié = 273) ; gp8620 = base groupée de 7 agences dont 8611 NAINTRE, 0 modèle orphelin, 6 stages à 8611 non publiés. Reco : supprimer les offres avec l'agence (oui, y compris non publiées + `lmodele`), conserver les stages mais les dépublier du site, pas de suppression en masse des stages (gardes existantes contournées). Restauration gp8602 = **état prod** (confirmé par Christophe le 17/12). Rattachement sessions↔offres BC = **par type de stage, pas `stage.idmodele`** (0 rempli sur les 12 offres) : les 28 sessions de l'offre 210 = stages AM de Montmorillon (agence 8602, id_type_stage 2) publiés à venir, 28 comptés exactement. Modèle 210 : `site_prod='ZALA'` (code absent d'`agences`), et `site_prod` est poussé en BC (`source_site_prod`). Mail de réponse à Alexis rédigé le 17/12 ; suite = dev ECT-548 + dépublication prod ECT-547.
