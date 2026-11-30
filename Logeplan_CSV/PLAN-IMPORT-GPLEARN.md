# Plan d'importation LogePlan → GPLearn gp3301 (Bordeaux)

> **Statut : décisions 7.1–7.10 actées le 2026-11-30** — sections mises à jour ci-dessous.
> Cartographie complète : `MCD-LOGEPLAN.md`. Correspondances : `import/correspondances_logeplan_gplearn.xlsx`.
> Deux temps prévus : **1ère importation de test** (vérifications dans GPLearn), puis reprise avec
> un **jeu de données actualisé** pour l'importation définitive.
> ⚠ **gp3301 a été recopiée de la prod vers la recette le 30/11/2026** : la cible contient
> maintenant 1 agence « EYSINES » (code 3301), 17 ressources (`intervt`), 4 users, 58 modèles,
> 70 produits — mais toujours 0 tiers/factures/planning.

---

## 1. Objectif

Reprendre l'intégralité de l'exploitation LogePlan d'**ECF CESR 33** (Gironde — 9 agences,
44 840 élèves, 45 446 contrats, 276 232 factures + 991 541 lignes de facture,
1,48 M créneaux planifiés, historique depuis 1998)
dans la base GPLearn **gp3301** (Bordeaux), vierge côté données mais clonée de gp3701 (Tours) —
les référentiels « Tours » qu'elle contient doivent être alignés sur Bordeaux (cf. § 3).

## 2. Architecture du programme d'import

- **Langage : Python 3.11** (robustesse `csv`, streaming, vitesse) + **pymysql** installé dans un
  venv durable `Logeplan_CSV/import/.venv` (sur /workspace → survit au rebuild d'image).
- **Base de staging dédiée** sur la recette : `import_logeplan` (base jetable). Elle contient :
  - les tables de **correspondance d'IDs** (`map_eleves`, `map_contrats`, `map_produits`,
    `map_moniteurs`, `map_agences`, `map_fdc`, `map_factures`, `map_reglts`, `map_examens`,
    `map_plgarg`, …) — colonne vertébrale de tout l'import ;
  - les **tables de contrôle** (compteurs, anomalies, rapports de rapprochement).
- **Idempotence / rejouabilité** : gp3301 étant vierge, chaque reprise = purge du staging +
  `TRUNCATE` des tables métier gp3301 + rechargement complet. C'est ce qui permet la 1ère
  importation de test puis l'importation définitive avec le jeu actualisé.
- **Découpage en modules** (un script par étape, cf. § 8) : chaque étape écrit un rapport
  (nb lignes lues/écrites, orphelins, écarts) dans `Logeplan_CSV/import/rapports/<étape>.log`.
- **Lecture CSV** : `utf-8-sig`, `;`, guillemets `"`, via `csv.DictReader` (gère retours à la ligne
  dans les champs). Dates 4D `YYYY-MM-DDTHH:MM:SS` → `DATE`/`TIME` MySQL ; montants virgule → point ;
  FK `0` → NULL (sauf cas documentés) ; booléens 0/1 conservés. **Nettoyage systématique** : `strip()`
  des valeurs (constaté : tabulations parasites en fin de champ, ex. `meteo_km='Soleil\t'`).

## 3. Préparation de la cible gp3301

### 3.1 Agences — ✅ décision 7.1 actée
**On remplace le contenu de `agences` par les 9 agences des CSV** (code = `num_agence`) ; la ligne
existante « EYSINES » (code 3301) est **supprimée/écrasée** (pas de données qui en dépendent).

| LogePlan | num_agence | date_fin_activite | remarque |
|---|---|---|---|
| ECF EYSINES B | 3308 | — | active |
| ECF EYSINES MOTO | 3309 | — | active |
| ECF MERIGNAC (PAP) | 3302 | 2026-01-01 | fermée |
| ECF TALENCE | 3324 | 2026-03-01 | fermée |
| ECF PESSAC | 3315 | 2025-01-01 | fermée |
| ECF BLANQUEFORT | 3323 | 2025-01-01 | fermée |
| ECF SECURITE ROUTIERE | 3300 | — | active |
| ECF CARBON BLANC (PAP) | 3301 | 2026-01-01 | fermée |
| ECF CESR | 0000 | 2019-10-12 | fermée |

⚠ **Suites à traiter** : les 17 `intervt`, 58 `modeles`, 4 `user` existants référencent
l'agence `3301` (Eysines) → après import, `3301` = ECF CARBON BLANC : ré-affecter ces lignes
à la bonne agence CSV (probablement 3308 Eysines) — à confirmer par Christophe.
Reprendre dans `agences` : siret, agrem, adresse, tel, idpref (→ `prefectures`), cptbq_iban
(IBAN LogePlan), jours_ouverture, contacts. Détail : feuille `01-Agences` du classeur Excel.

### 3.2 Référentiels
- **tva** : gp3301 a déjà 000/100/186/196/200/206/505/EXO/RETG. Mapping LogePlan `famille_tva` :
  1→000 (0 %), 2→196, 3→505, 4→206 — feuille `06-TVA` du classeur. Rien à créer.
- **familles** (domaines de formation, codes 2) : garder les 24 existantes, compléter si besoin.
- **permis / filieres / familles** — ✅ décision 7.10 : mapping complet proposé dans le classeur
  Excel `import/correspondances_logeplan_gplearn.xlsx` (feuilles `03-Permis`, `04-Filieres`,
  `05-Familles`, avec comptage des contrats par type_permis) — **à faire valider par Guillaume**.
  Points signalés pour validation : « A » → idpermis A2(3) (pas de « Permis A » en gp3301),
  PAP → famille 52/filière 28, SR → 19/29, F125 → 13/22/67, BSR → 1/20/26.
  (La feuille `05-Familles` vaut aussi pour `tiers.famille`.)
- **natures** : 6 existantes suffisent (Elève/Prospect/Elève clôturé/Conduite supervisée/
  Prospect clôturé/Abandon). Mapping : prospect=1→Prospect ; annulation_permis=1→Abandon ;
  sinon Elève. (Le champ « Elève clôturé » sera mis à jour par les clôtures ultérieures.)
- **examens** (types d'épreuves, 8 lignes existantes) : garder ; mapping `examen.type_exam` :
  CODE→`ETG`, CIRCULATION B→`B`, MOTO→`ALA` (enum GPLearn `ETG/NF/ALA/B/C/EB` — NF pour MOTO ?
  à vérifier avec un GPLearn en service).
- **produits** — ✅ décision 7.3 : **correspondance avec le catalogue existant de gp3301**
  (70 codes) plutôt qu'un remplacement systématique. Table proposée dans le classeur Excel
  (`import/correspondances_logeplan_gplearn.xlsx`, feuille `02-Produits`) :
  **105 produits LogePlan réutilisent un code gp3301 existant** (ex. EVAL→EI, TCS→TH, LC→LCI,
  INSC→ADMI, REDEV→RETG, CASQU→CASQ…), **49 sont à créer** avec un code 4 caractères sans
  collision (ex. POCH, LMAX, MOD1-6, FRBQ, SR…). Les variantes « XXX … EXO » de LogePlan sont
  fusionnées avec leur produit principal (l'exonération se gère via `horsfact` en cible).
  Le code LogePlan d'origine est conservé dans la table de mapping (staging).
  Autres champs : `ctva` ← id_tva mappé, `compta` ← `Comptes_comptables_produits`,
  `typexam` ← type_produit, `horsplg`/`horsacti` ← type_produits (IMPRODUCTIF→horsplg).
- **user / droits** — ✅ décision 7.4 actée : **ne pas modifier les 4 users existants**
  (99065 ALLEON, 99066 COSTE, 99067 MAGNE, 99068 ABDALLAH CORNET). Les comptes des
  Administratifs LogePlan à créer reçoivent **un mot de passe initial commun** (à changer au
  1er login). Mécanisme identifié : `user.pwd` est chiffré par la **fonction stockée MySQL
  `fencrypt(pwd, length(pwd), 1, 4)`** (présente dans gp3301 — vérifié) ; l'import écrira
  directement `pwd=fencrypt('…', length('…'), 1, 4)`. Le mot de passe commun ne sera jamais
  écrit en clair dans un fichier suivi ni affiché en conversation. Droits `dts_user` repris
  sur le modèle de gp3701 (mapping à construire avec Christophe).

### 3.3 Purge des reliquats
gp3301 contient : 1 agence « EYSINES » (**remplacée** par les 9 agences CSV, § 3.1),
8 examens (garder), 24 familles/13 filières/26 permis/6 natures/9 tva (garder),
70 produits (**conservés et complétés** par la correspondance § 3.2 — pas de remplacement
massif), 17 intervt + 4 user + 58 modeles (garder, ré-affecter l'agence 3301), 1 dossier
(garder, vérifier `params`), 261 dts_gu (garder).

## 4. Correspondance des IDs (tables de mapping)

Chaque étape alimente `import_logeplan.map_*` : `id_logeplan` → clé GPLearn. Les clés GPLearn sont
des auto-incréments (tiers.code, factures.numero, reglts.numero, examen.idexam, plg_arg.idplgarg…)
générés pendant l'import. Règles générales :
- **numéros** — ✅ décision 7.2 actée : `factures.numero` et `reglts.numero` sont **PK dans GPLearn**
  → **renumérotation en séquentiel propre**, numéro d'origine conservé dans `libelle`
  (préfixe `[LP …]`), correspondance gardée en staging. Plages choisies hors de celles déjà
  utilisées en prod (vérifier avec gp3701).
  **Pourquoi des doublons dans LogePlan** (analyse sur les données du 30/11) :
  - Le schéma de numérotation est `agence + année(AA) + mois(MM) + compteur`.
  - **1 720 factures** (275 k€ TTC) portent un numéro à compteur `<<<<` (ex. `33082212<<<<`) :
    concentrées sur **novembre 2021 → janvier 2023** (pic : 807 en déc. 2022), agence 1, produits
    courants (LC, INSC, ENVEL, modules…). Le compteur de la séquence n'a pas été calculé lors de
    ces lots de facturation (incident/restauration de la table `numerotation` — la numérotation
    LogePlan vit dans une table dédiée). Toutes ces factures d'un même mois partagent donc le
    même « numéro ».
  - Les **avoirs** associés reprennent le même numéro préfixé `AVOIR` (81 cas en déc. 2022).
  - `num_reglement` : 72 doublons (144 règlements) — même schéma `agence+AAMMJJ+compteur`, le
    compteur journalier ayant été réinitialisé ponctuellement (ex. `330809020022` utilisé le
    20/02/2009 et le 03/02/2009 ; `3308` nu = ancienne numérotation, 1998 vs 2006).
  - `contrat.num_contrat` : 13 585 valeurs `'argan'` — contrats repris de l'ancien logiciel
    Argan sans numéro propre ; les autres numéros sont des `agence+permis+AAMM+compteur`
    avec quelques doublons (contre-valeurs de compteur).
- **tiers.code** : auto-incrément ; conserver `id_eleve` LogePlan en référence (colonne staging),
  pas de numérotation forcée.
- **plg_arg.idplgarg** : auto-incrément ; mapping 1-1 avec les lignes LogePlan (Produits_plannif_eleve,
  moniteur_produit_plannif, admin_produit_plannif, produit_plannif) pour reconstruire les liens
  (`plgtiers`, `aff_plg_lfac`, `res_ex`…).

## 5. Correspondances détaillées par domaine

### 5.1 Élèves — `Eleves` (44 840) → `tiers`
| LogePlan | gp3301 tiers | Règle |
|---|---|---|
| id_eleve | (map) | auto code |
| nom_naissance / nom_epoux | nom / nom_jf | |
| prenom + prenom2..5 | prenom / autres_prenoms | |
| genre (Monsieur/Madame/Mademoiselle) | sexe | M / F / F |
| date_naissance | datenaiss | 4D→DATE |
| lieu_naissance, dep_naissance, pays_naissance | ville_naiss, dept_naiss, pays_naiss | |
| adr1..3 | adr1, adr2 | + num_voie… → adr_numero/extension/typevoie/nomvoie/complement |
| code_postal, ville | codep, ville | |
| tel_domicile, gsm | tel, tel2 | |
| email / email_parent | email | gsm_tuteur→telaccomp, email_parent→emailaccomp |
| neph | no_neph | |
| num_primata, date_obtention_primata, lieu_obtention_primata | no_primata, date1erp, deliv_1erp | |
| id_profession | profession | libellé Profession |
| nationalite (id_Nat) | nationalite | libellé Nationalite |
| id_agence_inscription | agenceinsc | via map_agences |
| — | agenceresp | = agenceinsc (ou agence du dernier contrat actif) |
| prospect | idnature | 0→1 (Elève), 1→2 (Prospect) |
| annulation_permis | idnature / annulation | →16 (Abandon) + annulation=1 |
| date_creation_fiche | dateinscr | |
| date_visite_medicale | datevism | |
| type_permis (dernier contrat) | idpermis, idfiliere, famille | cf. § 3.2 |
| nb_passage_theo/circula/plateau + dates | ex_nb_t/p/c, ex_dpres_*, ex_dobt_* | 3 séries (théo/circu/plateau) |
| conduite_supervisée (contrat) | idnature=11 si CS | |
| latitude/longitude | coord_lat_x / coord_lng_y | |
| ap_aac_identifiant/password | ident_appli_aac / pwd_appli_aac | |
| Identifiant_TGD / tgd_guid | login_tgd / pass_tgd / id_tgd | |
| id_webformation_eleve | id_elv_webform | |
| Droit_a_oubli / Date_droit_oubli | ok_conserv_data_rgpd / accord_cons_data_rgpd | (champ à confirmer dans GPLearn) |
| pmr | mobilite_reduite | |
| photo | (non exportée — champ 4D Image exclu) | ⚠ voir § 7 |
| eleve_fp | (traitement FP phase 2) | |

### 5.2 Personnel — `Moniteur` (162) → `intervt` + `age_ress` ; `Administratifs` (251) → `user`
- **Moniteur → intervt** : type ← typeress « Moniteurs » ; code ← identifiant interne généré ;
  nom, prenom, civilite ← genre ; tel1←tel_perso, tel2←gsm ; email ; no_autorisation_enseigner,
  date_valid_autor_ens ← Date_autorisation ; desactive ← date_sortie non vide ; agence_def ←
  id_agence_defaut ; salarie_fictif/non_present → observations. **age_ress** ← agence_moniteur
  (234 lignes) + agence défaut. Les disponibilités (lundi_oui_deb1…) n'ont pas d'équivalent
  direct → champ `intervt` libre ou ignoré (à trancher).
- **Administratifs → user** : iduser auto ; nom, prenom ; acces ← login existant ? (à définir) ;
  pwd ← chiffré GPLearn (§ 3.2) ; agence ← id_agence_defaut ; desactive ← date_sortie.
  Les 2 colonnes « photo » sont exclues de l'export (Image 4D).
- **Inspecteurs** (53) → pas de table cible directe (GPLearn : inspecteurs hors système ?)
  → conserver en staging pour référence (examen.num_inspecteur). À trancher.

### 5.3 Catalogue — `Produits`, `Formation_base`, tarifs → `produits`, `modeles`, `lmodele`, `tarifs_apf`
- **Produits (154) → produits** : cf. § 3.2 (codes, ctva, compta, typexam, horsplg).
  ⚠ les produits Tours (agence 3301) sont remplacés ; vérifier qu'aucun n'est référencé par
  `modeles`/`tarifs` existants (tables vides dans gp3301 → OK).
- **famille_produits (254 : activité × produit × prix1/prix2 TTC) → tarifs_apf** (produit, agence,
  idpermis, idfiliere, prixu) : éclater par agence (les 9) avec le mapping activité→(permis, filière).
  La sémantique prix1/prix2/demi/bis sera à préciser avec Christophe (tarif normal / tarif 2e permis).
- **Formation_base (132) → modeles** : numero ← nouvelle suite (voir numérotation existante gp3701) ;
  libelle ← intitule ; agence ← '' (global) ou agence_defaut ; idpermis/idfiliere ← mapping de
  l'activité (via Activités_formations) ; vendu_en_ligne/publie_web ← publiable_* ; npts_insc ;
  les formations `inactif=1` → non publiées ou non importées (à trancher — garder pour l'historique
  des factures : **importer tout**, marquer inactif via vendu_en_ligne=0 et obs).
  - **lmodele** ← produit_formation (392 : formation × produit × qte × prix_unit_TTC × remise) :
    produit, qte, montht ← prix_unit_TTC−remise (HT à recalculer avec ctva), montttc.
  - ⚠ formations de type STAGE (type_stage=CONDUITE) : `modeles` + instances `stage` si reprises.
- **Planning_formation_base (26 050 sessions) → stage (si type STAGE) / mapping interne** :
  les sessions TRADI/MODULE n'ont pas d'équivalent : leurs créneaux (produit_plannif) passent en
  plg_arg. Les sessions STAGE → `stage` (idstage, agence, debut←date_deb, fin←date_fin, tarif,
  idmodele ← modele correspondant) ; les élèves inscrits (resa_form_plannif, stg via formations)
  → `stg_elv` quand le lien existe.

### 5.4 Contrats — `contrat` (45 446) → enrichissement tiers + mapping ; pas de table « contrat » en cible
GPLearn n'a pas de table contrat : le contrat y est représenté par **la facture de forfait**
(`factures`/`lfacture`) et les documents signés (`contrats`). Décision proposée :
- Les données contrat (type_permis, filière, dates d'examens, tuteur, PAP…) → `tiers` (§ 5.1) et
  tables dédiées (pap_* sur tiers, tuteur → accomp1/accomp2).
- `contrat` → table de mapping `map_contrats` uniquement (sert aux liens planning/factures/ANTS).
- Les **formations_du_contrat (260 412)** → mapping `map_fdc` (liens : factures, plg_arg, plgtiers).
- Les **contrats signés** (scans) ne sont pas dans l'export → cf. § 7 documents.
- `pieces_contrats` (28 642) : métadonnées de pièces sans fichiers → import optionnel en
  renseignements/document (à trancher).

### 5.5 Facturation — `Facture_contrat` (276 232) + `Lig_facture_contrat` (991 541) → `factures` + `lfacture`
| LogePlan | gp3301 | Règle |
|---|---|---|
| — | numero | **nouvelle numérotation** (§ 4) |
| date_facture | date | |
| id_eleve | tiersfact, tierscons | = tiers élève (societe_payeur du contrat → tiers société si présent) |
| id_agence | age_cpt | via map_agences |
| num_facture_contrat | libelle | conservé en libelle |
| id_formation_contrat | (staging) | |
| date_annulation / id_Fact_Annulee | (avoir) | → facture d'avoir négative liée (libelle « AVOIR »), lettrage |
| id_admin | iduser | via map_users |
| Lig : id_produit | produit | via map_produits |
| Montant_LigHT / Montant_LigTTC / qte | montht / montttc / qte | montants virgule→point |
| id_tva | ctva | via map_tva |
| produit/libelle_enregistre | libelle | |
| id_facture_contrat | numfact | via map_factures |

Le lien `Lig_facture_contrat.id_produit_plannif_eleve` (quasi toujours 0) et
`Produits_plannif_eleve.id_facture_contrat` (renseigné à ~99,7 %) permettront d'alimenter
`aff_plg_lfac` (numlig, numfact, idplgarg, qte, tiers) pour le planning→facturation.

### 5.6 Encaissements — `Encaissement_contrat` (167 436) + `encaissement_facture` (267 475) → `reglts` + lettrage
- reglts : numero (renuméroté), dtreg ← date_reglement, date ← date_reglement, tierspar ←
  (payeur : tiers ou société), tierspour ← tiers, libelle ← mode + num_reglement d'origine,
  montant, type ← Reglement (CHQ→'CHQ'… selon les types GPLearn existants — vérifier l'usage
  réel de `reglts.type`), banque ← banque, daterem ← date de la remise_banque liée.
- **Lettrage** : chaque ligne `encaissement_facture` (id_facture_contrat × id_encaissement_contrat)
  → poser un code de lettrage commun sur `factures.lettrage` et `reglts.lettrage` (ex. code =
  id_encaissement). Les impayés (`Reglement` IMPAYES) → lettrage spécifique/type.

### 5.7 Planification — cœur de l'import (~2 M lignes) → `plg_arg` + `plg_ress` + `plgtiers` + `abspres`
Sources : `Produits_plannif_eleve` (1 475 528), `moniteur_produit_plannif` (596 691),
`admin_produit_plannif` (33 772), `produit_plannif` (80 223).

**Stratégie de reconstruction des créneaux (à valider)** :
1. **Créneaux collectifs** : `moniteur_produit_plannif` (avec Nb_place_collectif>0) et
   `produit_plannif` des sessions → un `plg_arg` (date, hdeb, hfin, produit, qte, nb_places,
   comment, iduser ← id_admin_planif) + `plg_ress` ← id_moniteur. Les élèves liés via
   `id_mono_produit_plannif` (Produits_plannif_eleve) ou `id_produit_planif` → `plgtiers`.
2. **Créneaux individuels** : lignes `Produits_plannif_eleve` sans mono correspondant
   (≈22 % de l'échantillon, 43 825/200 000) → un `plg_arg` par ligne élève (créneau mono-élève), `plg_ress` ←
   id_moniteur, `plgtiers` ← élève (produit, famille, tiersfact/tierscons, numfact/numlig via
   map_factures si id_facture_contrat, qte ← qte_fact, ht/ttc, horsfact).
3. **Examens** : lignes `examen=1` → `plg_arg.idexam` ← map_examens (et type_eval si évaluation).
4. **Absences** : validation_presence → `abspres` (idplgarg, idtiers, abspres, obs ← commentaire).
5. `Produits_plannif_eleve_Bilan/Exam_bl/com` (474 lignes) → plgtiers/res_ex selon contenu.
6. `ANNULATION_PLANNING` (230 751) — ✅ décision 7.8 : **on importe**, mais pas dans le planning
   actif (ce sont des créneaux annulés ; GPLearn n'a ni historique d'annulation ni flag
   « annulé » sur `plg_arg`). **Comment** : table dédiée **`z_lp_annulation_planning`** dans
   gp3301 (élève, produit, agence, date/heures du créneau, moniteur, qui a annulé, quand,
   ancien commentaire) — consultable en SQL/état, sans polluer les plannings. Les frais
   d'annulation éventuels sont déjà portés par la facturation importée (REPO7/REPOS/FREPORT).
7. `admin_produit_plannif` → plg_arg (iduser ← id_administratif) quand pas déjà couvert.

Volumétrie attendue : ~1,5–2 M `plg_arg` — charger par lots (executemany de 5 000), index
temporaires, commit toutes les 20 000 lignes. Durée estimée < 30 min.

### 5.8 Examens — `examen` (12 893) → `examen` ; résultats → `res_ex` / `antec_exam`
- examen : idexam auto, date ← date_exam, hdeb/hfin, **exam_idage ← agence majoritaire**
  (✅ décision 7.6 : l'agence qui détient le plus d'unités dans `exam_agence`), exam_cle ←
  clef_bordereau, exam_num ← numero, unites ← nb_unites (total), type_exam ← mapping § 3.2.
  Les lignes `exam_agence` restent en staging (détail par agence consultable).
- Résultats :
  - `Produits_plannif_eleve.resultat_examen` (lié à un id_exam et un créneau) → `res_ex`
    (idplgarg ← créneau mappé, tiers, resultat).
  - `resultats_agence_exam` (50 037 : résultats par agence/examen) → `antec_exam` (tiers, idexam ←
    type d'épreuve, nb, dtpres, dtobt) quand pas de lien planning — **à préciser** (ces lignes
    portent-elles un id élève ? sinon → agrégats seulement, cf. res_nb_*).
  - Les champs agrégés d'`examen` (res_nb_presentes/reussite/echec…) → commentaire de session.
- `exam_previsionnel` / `exam_agence_previsionnel` / `exam_previsionnel_eleves` (227/227/7 842) →
  `previ_exam` (annee, mois, id_repart_exam ← agence, typexam, droits, coeff) et
  `previ_exam_eleves` (idtiers, annee, mois, typexam, xoption, ordre, semaine).
- `test_code` (34 753) — ✅ décision 7.8 : **on importe**, fidèlement. Ce sont des **séances de
  test de code individuelles** (élève, agence, date, heure, support DVD/série, nb fautes/bonnes/
  questions, détail par thème). **Comment** : un `plg_arg` par séance (date ← date_test,
  hdeb ← heure_test, durée ← nb_quest/20 × 1 h, produit ← TH, `horsfact=1`, `type_eval` si
  pertinent) + `plgtiers` (l'élève) + `res_ex` (idopt_exam NULL, `resultat` ← nb_fautes —
  le type d'épreuve gp3301 « Tests code » attend « Nb de fautes »). Le détail par thème
  (champ `detail`) est conservé en staging. Coût : +34 753 créneaux historiques hors facturation.

### 5.9 Temps moniteurs — `Heures_moniteur` (22 404) → `heures_saisies`
LogePlan est agrégé hebdo/mensuel (num_semaine, num_mois, annee, heures_improd, heures_prod) ;
GPLearn `heures_saisies` est quotidien par type (`elem_paye` : hprod/hadmin/rtt/jferie/maladie/
recup/cp/cep/cet/formation/deplacement/reunion/partiel, en secondes). Proposition :
- 1 ligne par (moniteur, semaine) : date = lundi de la semaine, elem_paye='hprod',
  sec_calc = heures_prod × 3600 ; idem pour heures_improd → elem_paye='hadmin' (ou 'partiel').
- Lien `id_cloture_mono`/`produit_heures_mono` (126 039) → non transposé (détail produits du
  pointage, sans équivalent) — conservé en staging pour consultation.

### 5.10 AAC — `km_aac` (90 372) → `trajets_geoloc_aac`
Mapping direct : idtiers, debut ← date_km+heure_km, fin ← debut+duree_km, km_total, km_ville,
km_rd ← depart_km, km_rn ← natio_km, km_ar ← auto_km, km_indeterminee ← ind_km, kmjour/kmnuit ←
type_km (Jour/Nuit), km_soleil/pluie… ← meteo_km, manuel=0. `Appli_AAC_*` d'Eleves (totaux) →
obs ou ignorés.

### 5.11 ANTS — `Demande_ants` (7 361) → `trs_ants` ; `Transfert_pieces_ants` (242 970) → staging
- trs_ants : idtiers, iddemande ← id_demande_ANTS, agence, motifDemande ← Motif_demande,
  sousTypeDemande, numDemande ← Num_demande, dateCreation, dateMaJ, statut ← Statue_en_cours_ANTS.
- Transfert_pieces_ants : 242 970 transferts de pièces — GPLearn a `trs_docs_attaches` (idtiers,
  iddoc…) mais les fichiers ne sont pas dans l'export → **staging seul** (ou import des
  métadonnées si Christophe le souhaite). À trancher.
- `Demande_remboursement`, `Attente_demande_LN`, `Demande_modif_rdv_permis`, `CHEQUE_PASSEPORT`,
  `Banque1Euro` : suivi opérationnel → non importés (sauf décision contraire).

### 5.12 Devis — `Devis_eleve` (1 836) → `devis` + `ldevis`
numero ← num_devis (dédupliqué si besoin), date ← Date_devis, tiers, libelle ← libelle_devis,
npts_insc ; ldevis ← produits_Devis_eleve (produit, qte, montht, montttc ← tarifs produits).
`Proposition_eleve` (17 899) : pas d'équivalent GPLearn → **non importé** (historique marketing) ;
à trancher.

### 5.13 Pédagogie RC — ⏸ décision 7.7 : discussion à prévoir avec Christophe (non clair pour lui)
- Référentiel : modele_programme (1) → racine tpedago ; modele_competence (8) → niveau 1 ;
  modele_sous_competence (62) → niveau 2 (IDparent). `tpedago_eval` ← criteres si disponibles.
- Acquisitions élève (eleve_programme 118 / eleve_competence 472 / eleve_souscompetence 3 806 +
  variantes « pedago » 4 060/31 666/11 025) : `tpedago_plg_elv` exige un idplgarg —
  `historique_eleve_souscompetence` et `eleve_sous_comp_pedago_histo` portent
  id_produit_plannif_eleve/id_moniteur_produit_plannif → liaison possible pour les lignes liées
  au planning ; le reste (sans créneau) → staging ou non importé.
**Statut : reporté en attendant l'échange avec Christophe** — ne bloque pas les étapes 1-12 du cœur.

### 5.14 Documents — `gestion_document` (90 762) → `documents` + `trs_docs_attaches` — ✅ décision 7.5
**Constat** : l'export ne contient **aucun fichier** — ni les documents, ni les photos. Vérifié :
le dossier ne contient que des CSV + le dictionnaire XLSX + le PDF. Ce qu'on a, ce sont des
**métadonnées** : c'est-à-dire *les informations sur le document* (nom du fichier
`251001-152652-108390685.pdf`, libellé « Attestation d'assurance AAC », date/heure de création,
type pdf, qui l'a créé, sous-dossier mensuel, élève/contrat concernés) **sans le document
lui-même** (les octets du PDF sont restés sur le serveur LogePlan, dans
`C:\LOGEPLAN\Documents\...`). Les photos élèves/moniteurs sont des champs 4D Image **exclus de
l'export** (cf. MCD § 1) — même situation.

**Comment on importe** : les métadonnées → `documents` (nom ← nom_fichier, description ← libellé
+ chemin d'origine + date de création, `contenu` = NULL) ; liens : `trs_docs_attaches` (idtiers,
iddoc, publier) quand id_eleve est renseigné, `contrats` (idtiers, iddoc, publier) quand
id_contrat est renseigné. Les photos : `tiers.photo`/`iddoc_photo` resteront vides.
**Si on veut les fichiers eux-mêmes** : il faudra un export complémentaire depuis le poste
LogePlan (copie de l'arborescence `C:\LOGEPLAN\Documents\` + extraction des images 4D) — à
décider ; le programme d'import sera conçu pour rattacher les fichiers dans un 2e temps si on
les récupère.

### 5.15 Conventions FP — ⏸ décision 7.7 : discussion à prévoir ; ⚠ signalement de Christophe
**« la chaîne de gestion des conventions dans GPLearn n'est pas fonctionnelle »** → tant que ce
point n'est pas éclairci : **ne pas importer** les tables conventions FP (financeur_conv,
facture_conv, lig_fact_conv, enc_convention, devis_fp, forma_pro) — elles restent en staging.
Les élèves FP (eleve_fp=1) seront quand même importés comme tiers (flag), ainsi que leurs
factures/encaissements courants. À traiter après l'échange avec Christophe (le FP Bordeaux
vit-il dans gp3301 ou dans une base FP dédiée ?).

### 5.16 Compta / clôtures / traces — **non importés**
`cloture`, `cloture_resultats`, `cloture_situation_tiers`, `periode_compta`, `transfert_compta`,
`ca_produits`, `KGB` (audit), `Log_connexion`, `Message`, `message_aqui`, `mail_eleve`,
`les_envois_mail`, `envoi_sms`, `Document_mail`, `email_interne`, `trace_envoi_e_commerce`,
`remontee_*`, `e_comm_*`, `Impression_ct_e_com`, `Publication_rdv_P`, `imp_planning_jour`,
`journalisation_megabase`, `dialogues`, `modelisation`, `numerotation`, `argan_logeplan`,
`import_planning_argan`, `REGUL`,
`Fiche_commerciale` (paramétrage d'impression propre à LogePlan).
Justification : historiques de trace sans valeur dans GPLearn, ou mécanismes propres à LogePlan ;
la compta est reprise côté Sage. (Chaque exclusion est traçable et réversible.)

**`Relance_eleve` (7 820) — ✅ décision 7.8 : on importe.** C'est le suivi commercial de
relance (recontact d'un prospect/ancien élève : dates, commentaires de l'élève et de la
hôtesse, compteur, relance obsolète, « stop relance »). GPLearn n'a pas d'équivalent
fonctionnel complet : `t_mem_relances` est un **mémo de travail** (1 ligne par élève :
code, nom, prénom, dtinscont, lastseen — pas de commentaires), `tmp_relance_*` concernent
les relances de factures/règlements (autre métier).
**Comment** : (1) l'historique complet → table dédiée **`z_lp_relances_eleve`** dans gp3301
(élève, dates, commentaires, hotesse, agence, nbr_relance, stop) ; (2) l'**état courant**
(dernière relance par élève avec `relance_obsolete=0`) → `t_mem_relances` (code ← tiers.code,
nom, prenom, dtinscont ← dateinscr, lastseen ← Date_relance ou Date_prochaine_relance) pour
que le mémo GPLearn soit immédiatement opérationnel ; les élèves avec `Stop_relance=1` en
sont exclus.

## 6. Règles transverses

- **Valeurs `0` des FK** → NULL en cible (sauf produits « sans famille » etc.).
- **Orphelins** (parents supprimés dans LogePlan, cf. MCD § 7) : **importer quand même** et
  journaliser (pas de FK en base GPLearn ; on ne perd pas d'historique). Rapport d'anomalies
  systématique par étape.
- **Hotesse fictive 99999** → iduser NULL (ou user « IMPORT » dédié) — à trancher.
- **RGPD** : Eleves.Droit_a_oubli / Date_droit_oubli → ok_conserv_data_rgpd/accord_cons_data_rgpd
  (mapping exact à confirmer dans le code GPLearn) ; aucune donnée supprimée côté source ne sera
  réintroduite : les 3 élèves manquants resteront manquants (log des écarts).
- **Encodage** — ✅ décision 7.9 : **toutes les tables gp3301 sont en `latin1_swedish_ci`**
  (vérifié le 30/11) alors que les CSV sont en UTF-8. Le programme convertira
  UTF-8 → latin-1 avec **journalisation systématique des caractères non convertibles**
  (ex. `€`, `œ`, `—`) remplacés ; le rapport de la 1ère importation de test permettra
  d'ajuster (galop d'essai → 2e import corrigé). Les libellés avec caractères hors latin-1
  seront listés pour décision (translitérer ou accepter la perte).
- **Droits/accès** : les nouveaux users héritent des groupes gp3701 correspondants (dts_user) —
  mapping à construire avec Christophe.

## 7. Décisions actées le 30/11/2026 (réponses de Christophe)

| # | Décision | Statut |
|---|---|---|
| 7.1 | Agences : on oublie la ligne existante de gp3301 ; **on importe les 9 agences des CSV** (codes 3308/3309/3302/3324/3315/3323/3300/3301/0000). Ré-affecter ensuite intervt/modeles/user qui pointent sur 3301. | ✅ actée (§ 3.1) |
| 7.2 | Renumérotation factures/règlements **validée** ; l'origine des doublons LogePlan est expliquée (§ 4 : compteur `<<<<`, avoirs, compteurs réinitialisés, contrats « argan »). | ✅ actée (§ 4) |
| 7.3 | Correspondance produits **avec le catalogue existant de gp3301** : 105 réutilisés / 49 à créer, dans le classeur Excel (`import/correspondances_logeplan_gplearn.xlsx`). | ✅ proposée (§ 3.2) |
| 7.4 | Mots de passe : **mdp initial commun** pour les nouveaux users uniquement (les 4 users existants ne sont pas touchés) ; chiffrement via la fonction stockée `fencrypt` (vérifiée présente). | ✅ actée (§ 3.2) |
| 7.5 | Documents/photos : **aucun fichier dans l'export** (expliqué : on n'a que les métadonnées). Import des métadonnées + liens ; fichiers récupérables plus tard si export complémentaire. | ✅ actée (§ 5.14) |
| 7.6 | Examens multi-agences : `exam_idage` = **agence majoritaire**. | ✅ actée (§ 5.8) |
| 7.7 | Pédagogie RC et Conventions FP : **échange à prévoir avec Christophe** ; ⚠ la chaîne de gestion des conventions GPLearn n'est pas fonctionnelle → conventions FP non importées pour l'instant. | ⏸ reportée (§ 5.13/5.15) |
| 7.8 | test_code / ANNULATION_PLANNING / Relance_eleve : **on importe** — modalités détaillées (test_code → plg_arg+plgtiers+res_ex ; annulations → table `z_lp_annulation_planning` ; relances → `z_lp_relances_eleve` + mémo `t_mem_relances`). | ✅ actée (§ 5.7/5.8/5.16) |
| 7.9 | Encodage : tables gp3301 en latin1 → conversion UTF-8→latin1 journalisée, **galop d'essai puis ajustement** sur la 2e importation. | ✅ actée (§ 6) |
| 7.10 | Mapping permis/filières/familles : **proposé dans le classeur Excel** (feuilles 03/04/05), à soumettre à Guillaume. | ✅ proposée |

**Points restants avant/après la 1ère importation** : validation du classeur par Guillaume (7.10 +
produits 7.3), ré-affectation agence 3301 (7.1), échange RC/FP (7.7), décision sur la
récupération éventuelle des fichiers (7.5), choix du mot de passe commun (7.4).

## 8. Ordre d'import (12 étapes, chacune avec rapport)

1. Référentiels cible : agences (+ conflit 3301), tva, familles, permis, filières, natures,
   examens, produits (remplacement), modeles/lmodele, tarifs_apf.
2. `Eleves` → tiers (+ map_eleves).
3. `Moniteur` → intervt/age_ress ; `Administratifs` → user (+ map_users/map_monos).
4. `Devis_eleve` → devis/ldevis.
5. `Facture_contrat` → factures (+ map_factures) ; `Lig_facture_contrat` → lfacture.
6. `Encaissement_contrat` → reglts (+ map_reglts) ; `encaissement_facture` → lettrage.
7. `examen` → examen (+ map_examens) ; previ_exam*.
8. Planning : produit_plannif + moniteur_produit_plannif + admin_produit_plannif → plg_arg/plg_ress ;
   Produits_plannif_eleve → plgtiers/abspres (+ map_plgarg) ; aff_plg_lfac.
9. Résultats : res_ex + antec_exam ; test_code (si retenu).
10. `Heures_moniteur` → heures_saisies ; `km_aac` → trajets_geoloc_aac.
11. ANTS : Demande_ants → trs_ants ; gestion_document → documents/trs_docs_attaches/contrats.
12. Contrôles finaux + rapports de rapprochement (§ 9).

(Phase 2 éventuelle : pédago RC, conventions FP.)

## 9. Vérifications post-import (indispensables avant de valider la 1ère passe)

**Rapprochements chiffrés source → cible** (extraits depuis les CSV vs SQL gp3301) :
- Nombre de tiers importés = 44 840 (− orphelins éventuels) ; idem factures, reglts, plg_arg.
- Somme `Encaissement_contrat.montant` = somme `reglts.montant` (par agence et par mois).
- Somme `Lig_facture_contrat.Montant_LigTTC` = somme `lfacture.montttc` (hors avoirs).
- CA produits par mois : `ca_produits` LogePlan vs somme plgtiers/lfacture GPLearn (cohérence).
- Heures planning par moniteur/semaine : Heures_moniteur vs heures_saisies.
- Nb créneaux par jour/agence : Produits_plannif_eleve vs plg_arg (ordres de grandeur).
**Cohérence interne GPLearn** :
- tiers sans factures ni planning (prospects OK, le reste à justifier).
- factures sans lfacture ; reglts non lettrés (impayés attendus = rapprocher des IMPAYES LogePlan).
- plg_arg sans plg_ress ni plgtiers (créneaux vides = OK seulement si collectifs annulés).
- dates extrêmes (1998…) : vérifier l'impact sur les états GPLearn (exercices antérieurs).
**Vérification applicative par Christophe** : connexion à GPLearn gp3301, consultation de
quelques dossiers (élèves récents et anciens), un planning, des factures, une remise en banque,
le contrôle « états » (CA, impayés) sur l'exercice en cours et un exercice ancien.

## 10. Jalons

1. **Validation du présent plan** par Christophe (points § 7).
2. **Écriture du programme** (`Logeplan_CSV/import/`) : étapes 1-12 + rapports.
3. **1ère importation de test** dans gp3301 (recette).
4. **Vérifications dans GPLearn** (chiffres + applicatif) — itérations correctives.
5. **Jeu de données actualisé** fourni par Christophe → **importation définitive** (même
   programme, rejoué), après sauvegarde de gp3301.
6. Bascule opérationnelle (hors périmètre de ce chantier).
