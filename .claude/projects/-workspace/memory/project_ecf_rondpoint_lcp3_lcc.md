---
name: ecf_rondpoint_lcp3_lcc
description: "Email Eve Michel (ECF Rond-Point, gp1301) 08/12 — prix LCP3 facturé 85€ au lieu de 54/48€, mécanisme produit_facturation confirmé, décision de réponse en attente de Christophe"
metadata:
  node_type: memory
  type: project
  originSessionId: 75770a7a-b240-493e-8ff6-41fa6e508be7
  modified: 2026-12-10T13:51:31.619Z
---

Eve Michel, directrice ECF Rond-Point (base logique `gp1301`, fusionnée dans `gp1302` depuis le
01/11/2026, cf [[project_gplearn_fusion_gp1301_gp1302]]), signale par mail le 08/12/2026
(`sources/Echanges_claude_code/ECF ROND POINT.eml`) que le produit `LCP3` se facture 85€ au lieu
de 54€ (48€ nord) affichés sur sa fiche, et demande si c'est lié au champ "Produit générique/
facturation" = `LCC` qu'elle a repérée elle-même (capture annotée à la main dans la pièce jointe
`produits.pdf`, qui pointe aussi `LCP2` avec le même lien et demande si on peut le supprimer).

**Mécanisme confirmé en code** (pas une supposition) : détail et références file:line dans
`sources/GPLearn/CLAUDE.md` § « Produits "réservation" (LCPx) et `produit_facturation` ». En
résumé, le lien `LCP3→LCC` fait consommer à une leçon `LCP3` un forfait acheté sous le code
générique `LCC` à son tarif figé — la fiche `LCP3` affiche son propre `prixu`, jamais recalculé
pour ce cas. Donc : Eve n'est pas dans l'erreur, elle a identifié le bon champ ; l'écart 85€/54€
n'est a priori pas un bug mais le effet attendu de ce lien — **non confirmé en revanche sur ses
données réelles** (pas d'accès direct à l'agence gp1301/gp1302 avec les vrais tarifs au moment de
l'analyse, cf mécanisme vérifié sur gp1302 recette avec des produits à prixu=0).

**Risque à ne pas occulter si on répond "oui, supprime le lien"** : ce lien est aussi ce qui permet
à une leçon `LCP3`/`LCP2` de s'imputer sur un forfait générique `LCC` déjà vendu et non soldé — le
retirer fait cesser cette mutualisation, avec un risque de blocage ("produit non facturé (ou solde
insuffisant)") sur des leçons déjà engagées contre un tel forfait. Pas une suppression anodine.

**How to apply** : Christophe hésitait à transmettre tel quel à Guillaume en pensant qu'Eve ne
comprenait pas le système — le mécanisme est réel et correspond à son hypothèse, mais la question
d'Eve était déjà précise (elle a trouvé le champ) ; ce qui reste à trancher est une décision
métier (retirer le lien oui/non, et que faire des forfaits génériques déjà vendus), pas un
malentendu à corriger par de la pédagogie seule. Statut : en attente de la décision/réponse de
Christophe à Eve/Guillaume, rien d'exécuté.
