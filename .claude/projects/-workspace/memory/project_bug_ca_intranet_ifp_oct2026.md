---
name: project_bug_ca_intranet_ifp_oct2026
description: "CA Intranet IFP octobre 2026 instable — confirmé 100% côté Nevea (JSON=DB parfait), plus un sujet de code/DB ; ticket ECT-507"
metadata:
  node_type: memory
  type: project
  originSessionId: 9451ce2e-24bf-4084-b56c-49ef6c1d6428
  modified: 2026-12-07T09:13:14.368Z
---

**Statut** : cause racine identifiée et documentée dans **ECT-507** (épic ECT-21 INTRANET,
sprint actif #2611-202612, priorité High) le 01/12/2026. Pas encore corrigé — correctif à la
charge de l'équipe (ticket non assigné).

## Signalement initial

Thomas COEURET (Resp. Activité FP / DGD) signale le 01/12/2026 12h10 (transmis par Florent Babin
14h30, cc Sébastien Pouzineau) : le rapport Intranet « Total par Agences du 10/2026 (agences
responsables) » — `sources/applisWeb/Etude_CA_Gestion/Chiffre_affaire.php` — donne un total
différent selon le jour de tirage pour un mois pourtant clos : **902 966,50 €** tiré vendredi
27/11 vs **684 735,98 €** tiré mardi 01/12 (écart -218 230 €). L'agence **4913 Ifp Cholet**
(9 650,45 € le 27/11) disparaît complètement du 2e tirage (16 lignes au lieu de 17). Email
source : `sources/Echanges_claude_code/TR_ BUG INTRANET CA.eml` (>256 Ko, captures PNG en
base64 — lire par sections, pas d'un coup).

## Cause racine (confirmée, chaîne vérifiée bout en bout le 01/12)

Le rapport lit `compilcerca.stats_agences.CAFacHT` (table choisie par `xtypeage=R`, cf.
`Chiffre_affaire.sql.php:50`). **Cette table n'est pas un historique figé** : elle est réécrite
en DELETE+INSERT à chaque exécution de `sources/applisWeb/nevea/production_nevea_sage.php::
EnregistrerCANevea()` (lignes 585-611), avec la valeur brute remontée en LIVE depuis le
webservice NEVEA (case « Forcer la lecture depuis le Webservice Nevea » **cochée par défaut**,
boucle lignes 52-58 qui relit tous les mois de janvier au mois demandé, sans notion de clôture).

Or le `mttproduit` NEVEA (valorisation « production ») d'un mois continue de se construire
plusieurs semaines après coup : au 01/12, total octobre toutes agences = 702 649,55 € de
production pour 2 599 446,05 € de facturation (rapport inversé par rapport à novembre : 2,02M
produit pour 1,45M facturé). Relancer l'import début décembre pour « voir octobre » écrase donc
les anciens chiffres par une valorisation encore très incomplète.

**Preuve chiffrée bout-en-bout** (requête directe recette, 01/12) :
- 4105 Ifp Blois, base='nevea', fam=70 : CAFacHT=**48,00 €** = montant affiché sur le tirage de
  mardi 14h30 = `mttproduit` du jour même dans `nevea_json/2026-10.json` pour « ECF CERCA
  BLOIS ». Trois sources indépendantes, même chiffre.
- 4913 Ifp Cholet, base='nevea', 6 familles (50/52/56/70/75/76) : CAFacHT=**0,00 €** partout,
  cohérent avec `mttproduit`=0 sur les 9 lignes « ECF CERCA CHOLET » et les 9 lignes « ECF COA
  CHOLET » du même JSON — alors que leur facturation NEVEA du même mois totalise 143 620,95 €.
  Les bases `plgfpro` (heures, sans incidence CA) et `sage` ne contribuent rien pour ces 2
  agences.

Autres sites constatés dans le même état le 01/12 (production quasi nulle vs facturation
significative) : Saligny, Limoges, Parigne-le-Polin, COA Blois — **pas un cas isolé sur Cholet**,
un symptôme structurel du pipeline.

## Points non résolus / secondaires

- **Cosmétique non expliqué** : pourquoi Cholet disparaît entièrement (16 lignes) plutôt que de
  s'afficher à 0,00 € comme Blois — pas de `HAVING`/filtre trouvé dans la portion de
  `Chiffre_affaire.sql.php` revue à ce stade.
- **Observation non causale** : `gp_services_cerca.agences` marque 4913 "CHOLET IFP"
  `comptable=0` (vs 4903 "CHOLET" `comptable=1`) — même pattern que [[bugs/pist_qte0]] (agence
  décochée comptable). Ni `agence_site_pfp()` ni `EnregistrerCANevea()` ne testent ce flag :
  corrélation possible, pas de lien de cause à effet démontré.
- **Dette technique relevée en chemin** : `Chiffre_affaire.php:130` appelle
  `importeSageCompta_en_StatsCA()` (ligne 1121) sans condition à CHAQUE affichage — connexion
  SQL Server Sage en live pour un résultat mort depuis le 22/08/2023 (écriture réelle de CAFacHT
  commentée : « désactivé par YVT&CA le 22/8/2023 car doublon avec robot_cloture » — ce
  robot_cloture n'a été retrouvé nulle part dans `applisWeb`/`webservices`/`GPLearn`, source
  probablement hors de ce checkout). `rattachement_familles_regroupees` fait par ailleurs un
  vrai rattachement métier intentionnel (3 des 17 familles de 4913 → 4903, permis facturés sous
  le code auto-école mère) — non lié au bug, à ne pas confondre avec la cause ci-dessus.
- **Ticket apparenté** : ECT-94 « Problème de CA indicateurs intranet » (épic ECT-21), clos
  08/2026 sans description ni commentaire — même sujet déjà remonté une fois sans trace
  exploitable.

## Correction apportée par Christophe (02/12) — le réimport live est VOULU

Christophe précise que relire le CA Produit depuis le dernier exercice pour rester « en phase »
avec Nevea est **intentionnel** (réconciliation), pas un défaut d'architecture — ma présentation
du 01/12 (« l'architecture n'a pas de clôture ») conflait le mécanisme voulu avec l'anomalie.
Confirmé dans le code : `production_nevea_sage.php:511` copie `$val->mttproduit` tel quel dans
`CAFacHT`, sans transformation — le réimport fait exactement ce qu'il est censé faire.

**Requête de comparaison demandée par Christophe, exécutée le 02/12** (même formule/mêmes 17
agences que le rapport, données ce jour) : total = **690 924,63 €** — un **3e nombre**, différent
de vendredi (902 966,50€) et de mardi (684 735,98€). Détail agence par agence dans le commentaire
Jira d'ECT-507 (78284). Agences en baisse franche vendredi→mardi (1610, 1713, 1910, 3713, 7913)
**pendant que d'autres montent** (2313, 7914, 8614) pour le même mois : ressemble à une
**réallocation** de production entre agences côté Nevea autour du changement de mois (pas un
simple tassement/retard). Depuis mardi, mouvement redevenu petit et surtout monotone à la hausse
(2313/2810/2811/8705 grimpent jour après jour) — ça correspond aux « petits ajustements »
normaux décrits par Christophe.

**Nouveau point dur, plus solide que le `comptable=0`** : Cholet (4913) est resté exactement à
0,00 € sur 2 jours consécutifs (01/12 ET 02/12) alors que ses voisines remontent déjà — pas un
simple retard comme les autres, plutôt un site bloqué (mapping Nevea↔agence, ou validation
Nevea qui ne se fait pas pour ce site). Sélection agences écartée comme cause (liste identique
sur les 2 captures de Thomas, mardi = vendredi moins 4913) ; sélection familles non tranchée à
100% mais peu probable (ma requête sans filtre famille retombe près de mardi, loin de vendredi).
Sélection « CA PROD » trouvée dans `compilcerca.mem_selections` mais périmètre différent (51
agences réseau général) — pas celle de ce rapport.

**Environnement** : ce conteneur ne peut PAS appeler l'API Nevea en direct (`ecf-cerca.nevea.fr`
— DNS résolu, TCP/TLS qui time out, probable filtrage IP côté Nevea) alors qu'internet général
fonctionne (example.com OK) — impossible de retester la stabilité de l'API nous-mêmes au-delà
des JSON déjà capturés.

## Comparaison exhaustive JSON Nevea ↔ DB (02/12) — clôt la question code/DB

Script comparant les 11 `nevea_json/2026-*.json` (mttproduit par site/produit, via le vrai
mapping `plgfpro.pfp_nevea_site`/`sites`, pas une approximation) à `compilcerca.stats_agences`
(base='nevea', an=2026). **Correspondance quasi parfaite partout** : total global JSON
19 039 575,67€ vs DB 19 039 575,73€ (6 centimes d'écart, arrondis flottants), écart mensuel max
30 centimes, 17 agences IFP cumul jan-nov : 18 632 087,11€ vs 18 632 087,16€. Cholet (2 sites
Nevea, CERCA idNevea 1369294 **et** COA idNevea 1369358, les deux résolus vers l'agence **4913**)
: JSON=DB=0,00€ en octobre, identiques sur tous les autres mois.

**→ Ce n'est pas un bug de synchro/mapping/écriture dans ce dépôt.** `production_nevea_sage.php`
recopie fidèlement ce que Nevea renvoie. Le sujet sort entièrement du périmètre code/DB.

**Constat plus large que Cholet** : octobre est le mois le PLUS BAS de toute l'année 2026 sur
tout le parc Nevea (~37 sites, toutes sociétés) : 702 649,55€, sous août (877 160,76€, creux
estival normal), coincé entre septembre (1 784 805,26€) et novembre (2 018 789,89€) qui sont
normaux. Pas spécifique à Cholet ni à l'IFP — Cholet est juste le cas le plus extrême (0 pile).

**Réserve** : JSON et DB comparés portent le même horodatage (01/12 matin, probablement le même
run qui alimente les deux) — correspondance en partie attendue, pas 100% indépendante. Ce qui
reste indépendant : 2 requêtes DB à un jour d'écart (01/12, 02/12) montrent Cholet toujours à
0,00€ pendant que d'autres agences touchées par le creux remontent déjà.

Détail mineur sans rapport : artefact de mapping historique sur le code "8713" (375€ sur
mars+avril, ancienne ligne DB à agence vide vs mapping actuel résolu) — cosmétique, pas creusé.

## Suivi 07/12/2026 — comparaison dec-01 vs dec-07 + archivage mis en place

Christophe a fourni une 2e capture (`nevea_json_dec-07`, vs `nevea_json_dec-01`) + bases
`compilcerca`/`intranet` fraîchement restaurées en recette. Comparaison chiffrée (script
python, mapping réel `pfp_nevea_site`/`sites`, requêtes directes `compilcerca.stats_agences`
base='nevea' an=2026) :
- JSON(dec-07) vs DB recette (restaurée indépendamment) : toujours quasi-parfait —
  19 195 998,31€ vs 19 195 998,45€ sur 19,2M€, seul écart = l'artefact préexistant du code
  "8713" (375€ mars+avril, déjà noté le 02/12). Reconfirme "pas un bug code/DB", cette fois
  sur une DB qui n'est pas forcément issue du même run que le JSON.
- Octobre reste le mois le plus bas de l'année (702 649,55€ dec-01 → 815 956,68€ dec-07,
  +113 307€/+16% en 6 jours) mais ce n'est pas un simple "rattrapage" : grosse
  **réallocation** entre sites (Blois 2849 : 48€→131 929€ ; Rilhac Rancon COA 2862 :
  -42 278€ ; St Georges Baillargeaux COA 2860 : -27 669€ ; Nersac CERCA+COA : +37k à elles
  deux) — mouvement plus violent que celui déjà noté le 02/12 (vendredi→mardi), pas en train
  de se calmer.
- **Cholet reste le point dur** : COA Cholet (idNevea 1369358) **exactement 0,00€ sur les 2
  tirages** (dec-01 ET dec-07, aucun mouvement en 6 jours) pendant que le réseau bouge
  fortement sur le même mois ; CERCA Cholet (1369294) bouge un peu (0,00€→787,50€, 2,3% des
  33 942,57€ facturés). Plus net que l'observation du 02/12 : avant, tout le monde était bas ;
  maintenant le réseau repart et Cholet COA ne suit pas du tout.
- **Point secondaire repéré en chemin, pas creusé** : septembre (mois censé être plus "posé")
  a aussi bougé fort (+31 832€), concentré sur un seul site — ECF BEQUET FORMATION
  GELLAINVILLE (35077372) : 27 002€→57 693€ (+30 691€, plus que doublé). Pas lié à Cholet/IFP,
  à garder en tête si le sujet "chiffres qui bougent" revient sur un autre site/mois.

**Archivage mis en place** (demande explicite de Christophe, "il va falloir mettre en place un
archivage... pour retracer si des anomalies sont identifiables") : patch dans
`sources/applisWeb/nevea/production_nevea_sage.php::lectureProductionNevea()` — avant le
`file_put_contents($localFileName, ...)` qui écrasait le cache mensuel sans historique (piège
déjà noté dans `nevea/CLAUDE.md` le 02/12), copie l'ancien contenu vers
`nevea_json/archive/AAAA-MM/AAAA-MM-JJ_HHMMSS.json`. `php -l` propre. **Non commité, pas
déployé** — à la charge de Christophe (review + commit + MR, comme d'habitude), et vérifier
que la branche qui tourne réellement en prod/recette reçoit bien ce fichier (divergences de
branches déjà documentées sur ce dépôt). Détail complet dans `nevea/CLAUDE.md`.

**Non fait à ce stade, à proposer** : pas encore posté de commentaire Jira ECT-507 avec ce
suivi — à faire si Christophe valide (action visible par d'autres, pas prise sans accord).

**Why** : reporting visible direction (Thomas = DGD), chiffres contradictoires présentés en
réunion de dépense.

**How to apply** : plus rien à chercher côté code/GPLearn/compilcerca sur ce sujet — la suite est
une question Nevea (pourquoi la validation de production d'octobre est restée basse sur tout le
réseau, et toujours à 0 sur Cholet spécifiquement), hors de portée de ce dépôt. Ne PAS proposer de « clôture » qui gèlerait les mois passés — ça irait contre
le besoin de réconciliation voulu par Christophe. Piste révisée : détecter/alerter quand le CA
d'une agence retombe à 0 alors qu'il était positif au cycle précédent (repère un site « coincé »
type Cholet sans bloquer la réconciliation légitime des autres). Prochaine étape concrète si on
reprend : regarder côté Nevea (pas ce dépôt) pourquoi la production d'octobre de Cholet n'est pas
validée/remontée, plutôt que continuer à creuser le code `production_nevea_sage.php` (déjà lu
intégralement, 620/620 lignes, rien d'anormal trouvé dans la chaîne elle-même).
