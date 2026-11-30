# MCD LogePlan — Cartographie de l'export CSV

> **Statut : en cours de rédaction** (mis à jour au fil de l'étude, 2026-11-30)
> Source : `Logeplan_CSV/Les Tables migration/` (170 CSV), `CONTROLE_EXPORT_LOGEPLAN.csv`,
> `INVENTAIRE_LOGEPLAN.xlsx` (dictionnaire 4D), `Schema_structurel_logeplan_client.pdf` (vue de présentation).
> Cible de l'import : base GPLearn **gp3301** (Bordeaux, recréée vierge le 26/11/2026 depuis gp3701).

---

## 1. Périmètre et contexte de l'export

- **Logiciel source** : LogePlan (base 4D), société **ECF CESR 33** (Gironde).
- **Agences exportées** (9 dans `Agences.csv`) : ECF Eysines B, ECF Eysines Moto, ECF Mérignac (PAP),
  ECF Talence, … (à compléter). `societe_ecf` : « ECF CESR 33 » et « ECF LA MEDOQUINE ».
- **Historique** : données depuis 1998 (fiches élèves id 1 en 1998) ; les plus anciens contrats ont
  `num_contrat='argan'` → historique de reprise Argan → LogePlan, d'où les tables
  `argan_logeplan` et `import_planning_argan`.
- **Volumétrie totale** : ~5,7 M enregistrements, ~2,3 Go (détail par table dans
  `CONTROLE_EXPORT_LOGEPLAN.csv`). Tables majeures : `Produits_plannif_eleve` 1 475 528,
  `Lig_facture_contrat` 991 541, `moniteur_produit_plannif` 596 691, `Eleves` 44 840, `contrat` 45 446,
  `formations_du_contrat` 260 412, `Facture_contrat` 276 232, `Encaissement_contrat` 167 436,
  `encaissement_facture` 267 475, `KGB` 242 789 (journal d'audit), `ANNULATION_PLANNING` 230 751.
- **Écart dictionnaire ↔ CSV** : 209 tables au dictionnaire XLSX ; 170 CSV présents. Les 39 tables
  sans CSV sont les tables à 0 enregistrement (voir § 6). Aucun CSV sans entrée au dictionnaire.
- 5 tables ont des colonnes **en plus** dans le CSV que le dictionnaire signale « champ exclu »
  (champs Image 4D non exportés) : `Administratifs` (photo), `Agences` (logo), `Eleves`
  (Signature, photo), `Moniteur` (Signature, photo), `Parametres` (3 champs).

## 2. Conventions techniques des CSV

| Aspect | Constat |
|---|---|
| Encodage | **UTF-8 avec BOM** sur les 170 fichiers |
| Délimiteur | `;` partout |
| Guillemets | tous les champs entre `"`, échappement `""` |
| Dates | format 4D `YYYY-MM-DDTHH:MM:SS` (ex. `1998-02-10T00:00:00`) |
| Heures | `HH:MM:SS` |
| Nombres | décimale à **virgule** (ex. `228,67`), exportés comme chaînes |
| NULL | champ vide `""` |
| Référence « aucune » | `0` (les FK non renseignées valent `0`, pas vide) |
| Booléens | `0`/`1` |
| En-têtes | identiques au dictionnaire XLSX (mêmes noms, mêmes types 4D) |

**Conséquence pour l'import** : tout passer par le module `csv` de Python (ou équivalent PHP
robuste) pour gérer guillemets et retours à la ligne éventuels dans les champs ; convertir dates
4D → format MySQL ; virgule → point pour les montants ; décider du sort de la valeur `0` des FK
(représente « sans référence »).

## 3. Types 4D du dictionnaire

`0` Alpha (chaîne ≤ 255), `1` Numérique, `2` Texte, `3` Image, `4` Date, `6` Booléen,
`7` Sous-table, `8` Entier, `9` Entier long, `11` Heure, `25` Entier 64 bits, `30` BLOB, `35` Float.

## 4. Cartographie par domaine

> Notation : `Table (n enr.)` — **PK** en gras, *FK* en italique. Champs abrégés ; liste complète
> dans le dictionnaire XLSX.

### 4.1 Société / agences
- **Agences** (9) : id_agence **PK**, nom, nom_public, nom_court, adresse, tel, num_siren,
  num_agreement, code_Webformation, *id_societe_mere*→societes, *id_admin_crea*→Administratifs,
  + ~130 champs de paramétrage (capacités piste, comptes comptables, TVA, IBAN, garantie financière…).
- **societes** (523) : id_societe **PK**, societe, adresse, SIRET/SIREN — tiers payeurs/financeurs.
- **societe_ecf** (2) : id_societe_ecf **PK**, nom_societe — sociétés du réseau ECF locales.
- **activite** (10) : id_activite **PK**, libellé, code_activite (ETG, B, AAC, A…), paramétrage contrat.
- **activites_agences** (46) : *id_activite*, *id_agence* — association N-N activités/agences.
- **banque** (18) : id_banque **PK**, *id_agence*, *id_societe_mere*.
- **agence_moniteur** (234) : *id_moniteur*, *id_agence* — N-N moniteurs/agences.

### 4.2 Personnel
- **Moniteur** (162) : id_moniteur **PK**, nom, prenom, *id_agence_defaut*, num_autorisation_enseigner,
  disponibilités par créneaux (lundi_oui_deb1…dimanche_non_fin3), mono_ETG/mono_A/mono_B…, megabase_*.
- **Administratifs** (251) : id_administratif **PK**, password (indexé), cp, *id_agence_defaut* — hôtesses/conseillers.
- **Inspecteurs** (53) : id_inspecteurs **PK**, *id_admin_crea*.
- **Moniteur_Echelon** (4) : *id_moniteur*, *id_echelon* ; **Echelon** (2) : id_echelon, libelle.
- **competence_moniteur** (36) : *id_moniteur*, *id_competence* ; **competence** (2).
- **Heures_moniteur** (22 404) : *id_moniteur*, *id_agence_heures*, num_semaine, num_mois, annee,
  heures_improd, heures_prod, *id_cloture_mono*→cloture — pointage hebdo/mensuel.
- **produit_heures_mono** (126 039) : *id_cloture_mono*, *id_produit* — détail produits par pointage.
- **te_samedi** (323) : *id_contrat*, *id_hotesse*, *id_eleve* — test éval. du samedi.
- **mise_a_dispo** (12 827) : *id_moniteur*, *id_agence_affect* — mises à disposition inter-agences.

### 4.3 Véhicules
- **Vehicules** (157) : id_vehicule **PK**, num_vehicule, num_immat, modele, *id_famille_vehicule*,
  *id_type_vehicule*, dates loyer, km_max, imei_geoloc.
- **famille_vehicule** (6) : id_famille_vehicule **PK** (catégories de véhicules).
- **Type_vehicule** (20) : id_type_vehicule **PK**, libelle, prix_location_HT.
- **affectation_vehicule** (268) : *id_vehicule*, id_type, id_affectation_agence — planning véhicule.
- **suivi_km** (177) : *id_vehicule* ; **Vehicule_nondispo** (3) ; **Commentaire_vehicule** (1) ;
  **Horaire_piste** (1).

### 4.4 Catalogue produits / formations
- **Produits** (154) : id_produit **PK**, lib_court, libelle, type_produit (TE, RVP1…),
  *id_type_produits*, *id_ventil*, *id_famille_vehicule* — brique tarifaire unitaire (heure de conduite, EVAL…).
- **famille_produits** (254) : *id_activite*, *id_produits*, prix1_TTC… — grille tarifaire par activité.
- **type_produits** (2) : PRODUCTIF / IMPRODUCTIF.
- **Formation_base** (132) : id_formation_base **PK**, intitule, Type_formation, collective, *id_theme*,
  *id_produit_debut*, validite_forfait, horaires, ~150 champs de paramétrage (webform, e-commerce, FQ…).
- **Activités_formations** (198) : *id_formation_base*, *id_activite*, tarifs demi/bis, publiable_* —
  lien formation ↔ activité avec paramètres tarifaires.
- **Planning_formation_base** (26 050) : id_planning_base **PK**, libelle, *id_famille_formation*,
  *id_formation_base*, *id_agence*, date_deb/date_fin, capacite_eleve, numero_semaine, inscrits — sessions.
- **produit_formation** (392) : *id_formation*, *id_produit*, qte, groupe, prix_unit_TTC —
  composition des formations en produits.
- **produit_plannif** (80 223) : id_produit_planif **PK**, *id_planning_base*, *id_produit*, qte, groupe,
  date_produit, heure_deb/fin, besoin_formateur/vehicule — offre planifiée d'une session.
- **e_comm_planning_form_base** (1 994) : *id_planning_base*, *id_corres_e_com* — pont e-commerce.
- **Formation FP** : type_formation_fp (4), type_formation_fp_horaire (20), forma_pro (4 231 :
  *id_contrat*, *id_eleve*, *id_signataire_conv*, *id_devis*), fiche FP dans Fiche_commerciale.
- **Fiche_commerciale** (39) : *id_formation_base*, Type_permis, textes de la fiche commerciale.
- **Permis_filiere_ECF** (31), **dossier** (8 : libelle, type_dossier), **pieces_dossier** (54 : *id_dossier*),
  **Produits_additionnels** (2), **Comptes_comptables_produits** (343), **num_comptable_produits_agence** (342 :
  *id_produit*, *id_agence*).

### 4.5 Élèves
- **Eleves** (44 840) : id_eleve **PK**, nom_naissance, prenom, nom_epoux, genre, date_naissance,
  lieu/dep_naissance, adresse, tel/gsm, neph, num_primata, *id_profession*, *id_agence_inscription*,
  *id_hotesse_inscription*, prospect, eleve_fp, permis_* (dates), dispo_* (créneaux), identifiants
  webformation/e-commerce/megabase/TGD, + ~190 champs (RGPD : Droit_a_oubli, Date_droit_oubli).
- **comment_eleve** (66 881) : *id_eleve*, *id_admin*, *id_mono*, commentaires.
- **evenements_de_eleve** (184 613) : *id_eleve*, libelle, *id_admin*, *id_exam* — journal de suivi.
- **Relance_eleve** (7 820) : *id_eleve*, *id_hotesse*, *id_agence* — actions de relance.
- **ALERTE** (1 146) : *id_hotesse*, num_alerte, DATE — alertes internes.
- **fiche_suivi** (4) : *id_eleve*, *id_agence*, *id_admin*.
- **test_code** (34 753) : *id_eleve*, *id_agence* — séances de code.
- **km_aac** (90 372) : *id_eleve* + km par catégorie — suivi AAC.
- **Banque1Euro** (19), **CHEQUE_PASSEPORT** (1 099 : *id_eleve*, *id_formation_contrat*,
  *id_eleve_parrain*), **Attente_demande_LN** (109 : *id_eleve*, *id_contrat*).
- **Pédagogie** : eleve_programme (118 : *id_eleve*, *id_contrat*) → eleve_competence (472) →
  eleve_souscompetence (3 806) → historique_eleve_souscompetence ; variantes « pedago » (eleve_programme_pedago
  980, eleve_competence_pedago 3 920, eleve_souscompetence_pedago 31 666, eleve_sous_comp_pedago_histo 11 025) ;
  modèles : modele_programme, modele_competence, modele_sous_competence, modele_verification,
  modele_verif_detail, modele_bilan(+theme/detail).
- **Devis_eleve** (1 836) : id_devis **PK**, *id_eleve*, *id_hotesse*, *id_activite*, *id_agence*,
  *id_contrat_attache* → **Formations_du_devis** (4 977 : *id_devis*, *id_formation_base*, *id_planning_base*)
  → **produits_Devis_eleve** (42 533 : *id_devis*, *id_formation_du_devis*, *id_produit_plannif*, *id_produit*).
- **Proposition_eleve** (17 899) : id_proposition **PK**, *id_eleve*, *id_hotesse*, *id_activite*,
  *id_agence* → **Formations_de_la_proposition** (32 611) → **produits_proposition_eleve** (311 081).

### 4.6 Contrats
- **contrat** (45 446) : id_contrat **PK**, *id_eleve*, num_contrat, date_inscription, *id_hotesse*,
  *id_agence*, type_permis (B, AAC, A…), *id_activite*, societe_payeur, num_convention_formagest,
  conduite_aac, tuteur(s), type_retrait/lieu_retrait, *id_agence_rendu*, *id_agence_production*,
  id_contrat_mega_base (0 sinon), CONTRAT_FP, pap_* (PAP), Filiere_ECF, Guid_Contrat_ln, + ~100 champs.
- **formations_du_contrat** (260 412) : id_formation_du_contrat **PK**, *id_contrat*, *id_planning_base*,
  *id_formation_base*, date_debut/fin, annule, reporte, groupe_stage, binome, demi_tarif, fp, navette,
  forfait_*, acces_webform/login_webform, *id_forma_pro*, + champs Ct_* (durées réglementaires par type).
- **pieces_contrats** (28 642) : *id_contrat* — pièces fournies.
- **REGUL** (7 190) : *id_eleve*, *id_hotesse*, *id_agence*, type_demande — régularisations.

### 4.7 Facturation / encaissements
- **Facture_contrat** (276 232) : id_facture_contrat **PK**, num_facture_contrat, *id_contrat*,
  *id_formation_contrat*, *id_eleve*, *id_agence*, date_facture, *id_admin*, date_annulation, *id_Fact_Annulee*.
- **Lig_facture_contrat** (991 541) : id_lig_facture_contrat **PK**, *id_facture_contrat*,
  *id_produit_plannif_eleve*, *id_produit*, Montant_LigTTC/HT, qte, produit, num_lig, libelle_enregistre.
- **Encaissement_contrat** (167 436) : id_encaissement_contrat **PK**, *id_contrat*, *id_eleve*,
  *id_agence*, *id_facture_contrat*, date_reglement, *id_reglement_agence*, *id_banque*, montant,
  num_reglement, *id_tva*, *id_hotesse*, *id_enc_conv*.
- **encaissement_facture** (267 475) : *id_facture_contrat*, *id_encaissement_contrat*,
  id_encaissement_impaye — lettrage factures↔règlements.
- **reglement_agence** (119) : *id_agence*, *id_reglement*, *id_banque* ; **Reglement** (27 : CHQ, CB,
  ESPECES, IMPAYES…), **remise_banque** (755 : *id_hotesse*).
- **Conventions/FP** : financeur_conv (4 330 : *id_forma_pro*, *id_societe*), facture_conv (4 368),
  lig_fact_conv (15 218), enc_convention (6 509 : *id_financeur_conv*, *id_reglement_agence*),
  devis_fp (1 319 : *id_eleve*, *id_agence*) → lig_devis_fp (3 956) → produits_lig_devis_fp (22 531).

### 4.8 Planification de production
- **Produits_plannif_eleve** (1 475 528) : id_produit_plannif_eleve **PK**, id_produit_plannif (redondant
  sans FK dédiée, à vérifier), *id_formation_du_contrat*, *id_agence_produit*, *id_produit*, *id_eleve*,
  *id_tva*, *id_contrat*, *id_agence_exam*, date_planif, heure_deb/fin, qte_fact, PRODUIT, num_fact,
  PRIX_TOT_HT/TTC, *id_moniteur*, *id_facture_contrat*, *id_mono_produit_plannif*, examen,
  resultat_examen, *id_exam*, commentaire, eleve_remplace, rdv, nombre_faute_code, Guid_LN*, Dt_prise_compte_*.
- **moniteur_produit_plannif** (596 691) : id_mono_produit_plannif **PK**, *id_produit_planif*,
  *id_moniteur*, *id_exam*, *id_agence*, *id_produit*, date_produit, heure_deb/fin, qte, commentaire_formateur,
  Nb_place_collectif, prod_pour_abs_eleve, *id_sous_ligne_navette*.
- **admin_produit_plannif** (33 772) : id_admin_produit_plannif **PK**, *id_produit_planif*,
  *id_administratif*, *id_exam*, *id_agence*, *id_produit*, *id_admin_planif* — planif côté administratifs.
- **ANNULATION_PLANNING** (230 751) : *id_eleve*, PRODUIT, *id_agence_prod*, date_produit,
  hdeb/hfin_produit, *id_moniteur*, *id_admin_annul*, date_annul, heure_annul — historique des annulations.
- **Publication_rdv_P** (564) : *id_ville_rdv_permis* — publication des places de rdv permis.
- **imp_planning_jour** (31 673) : *id_formateur* — impressions planning.
- **import_planning_argan** (37 515) + **argan_logeplan** (263) : traces de reprise Argan.
- **NAVETTE_*** : NAVETTE_SOUS_LIGNE (24 442 : *id_ligne*, *id_formation_contrat*,
  *id_produit_planif_eleve*), NAVETTE_LIGNE_V2 (4), NAVETTE_SOUS_LIGNE_V2 (16), NAVETTE_LIEUX_V2 (16 :
  *id_lieu*, *id_sous_ligne*). (NAVETTE_LIGNE, NAVETTE_LIEUX, NAVETTE_ELEVE* : tables vides.)

### 4.9 Examens / ANTS
- **examen** (12 893) : id_exam **PK**, nb_unites, date_exam, Lieu, clef_bordereau, numero,
  type_exam, annule, *id_motif_annul*, *id_inspecteur*, *id_exam_previsionnel*, *id_lieu*,
  res_nb_* (résultats), num_aurige, num_inspecteur.
- **exam_agence** (12 584) : *id_exam*, *id_agence*, nb_unites_agence, unites_restantes, *id_moniteur*, res_nb_*.
- **exam_previsionnel** (227) : id_exam_previsionnel **PK**, type_exam, *id_lieu_exam*.
- **exam_agence_previsionnel** (227) : *id_exam_previsionnel*, *id_agence*, *id_lieu_exam*.
- **exam_previsionnel_eleves** (7 842) : id_exam_prev_eleve **PK**, *id_exam_prev_agence*, *id_eleve*,
  *id_lig_facture_contrat*, *id_formateur*, *id_exam*, *id_produit_planif_eleve* — convocations.
- **resultats_agence_exam** (50 037) : *id_agence*, *id_exam* ; **W_stat_exam** (17 : *id_exam*, *id_agence*).
- **ANTS** : Demande_ants (7 361 : *id_contrat*, *id_eleve*, *id_agence*, Num_demande, Num_NEPH_ANTS…),
  Transfert_pieces_ants (242 970 : *id_demande_ANTS*), remontee_automatique_ants (7 201),
  Demande_remboursement (839 : *id_contrat*, *id_admin_*), Demande_modif_rdv_permis (8 : *id_eleve_1/2*, *id_exam_1/2*).
- **test_code** (34 753), **Constat** (5 : *id_vehicule*, *id_moniteur*, *id_eleve*, *id_agence*).

### 4.10 Comptabilité / clôtures
- **periode_compta** (229), **cloture** (490 : id_cloture), **cloture_resultats** (479 : *id_agence*,
  categorie_exam), **cloture_situation_tiers** (23 : *id_agence*), **transfert_compta** (102 : *id_agence*,
  *id_produit*), **ca_produits** (1 763 : *id_agence*, num_mois, annee, TOTHT, TotTTC),
  **KGB** (242 789 : *id_admin*, Action, no_table, no_enr — journal d'audit), **ventilation_ca_comptable** (5).

### 4.11 E-commerce / interfaces web
- **remontee_e_commerce** (3 239 : *id_inscription_megabase*, *id_planning_formation_base*,
  *id_eleve_webformation*…), **trace_envoi_e_commerce** (1 526 122 : trace des envois),
  **remontee_e_commerce_eval** (796), **remontee_encaissement_myECF** (5 430),
  **Correspondance_e_commerce** (13 : *id_corresp_activite*, *id_agence*), **Impression_ct_e_com** (288),
  **Produits_plannif_eleve_com** (6 253 : *id_produit_plannif*, *id_eleve*, *id_contrat*),
  **Produits_plannif_eleve_Exam_bl** (388), **Produits_plannif_eleve_Bilan** (83).

### 4.12 Messagerie / documents / logs
- **Message** (8 937), **message_aqui** (10 864 : *id_eleve*, *id_admin_traite*), **mail_eleve** (12 576 :
  *id_eleve*, *id_admin*, *id_agence*), **les_envois_mail** (201 864 : *id_eleve*, *id_agence*,
  *id_adm*), **envoi_sms** (8 330), **Document_mail** (169 : *id_mail_eleve*), **email_interne** (2),
  **gestion_document** (90 762 : *id_eleve*, *id_contrat*, *id_stagiaire*, *id_facture*),
  **Log_connexion** (100 187), **journalisation_megabase** (135 : id_table, id_enregistrement),
  **numerotation** (529), **dialogues** (495), **modelisation** (107 : *id_produit_formation*),
  **Compte_Visio** (2), **PLAGE_HORAIRE** (52 : *id_moniteur*), **FERIES** (23), **VACANCES_SCOLAIRES** (15),
  **CODE_POSTAUX** (733), **Communes_ants** (42 577), **pays** (251), **Nationalite** (119), **Profession** (6),
  **Parametres** (1 × 340 champs — paramétrage global), **MARCHE** (108), **GARAGISTE** (2), **LIEUX** (18),
  **lieu_rdv_agence** (1).

## 5. Relations principales (synthèse)

```
ELEVES 1──N CONTRAT N──1 AGENCES           ELEVES 1──N PRODUITS_PLANNIF_ELEVE N──1 PRODUITS
CONTRAT 1──N FORMATIONS_DU_CONTRAT         PRODUITS_PLANNIF_ELEVE N──1 MONITEUR (id_moniteur)
FORMATIONS_DU_CONTRAT N──1 FORMATION_BASE  PRODUITS_PLANNIF_ELEVE N──1 FACTURE_CONTRAT
FORMATIONS_DU_CONTRAT N──1 PLANNING_FORMATION_BASE
CONTRAT N──1 ACTIVITE                      PRODUIT_PLANNIF N──1 PLANNING_FORMATION_BASE
FORMATIONS_DU_CONTRAT 1──N PRODUITS_PLANNIF_ELEVE
                                           MONITEUR_PRODUIT_PLANNIF N──1 PRODUIT_PLANNIF
FACTURE_CONTRAT N──1 CONTRAT               MONITEUR_PRODUIT_PLANNIF N──1 MONITEUR
FACTURE_CONTRAT 1──N LIG_FACTURE_CONTRAT   MONITEUR_PRODUIT_PLANNIF N──1 EXAMEN
LIG_FACTURE_CONTRAT N──1 PRODUITS
ENCAISSEMENT_CONTRAT N──1 CONTRAT          EXAMEN 1──N EXAM_AGENCE N──1 AGENCES
ENCAISSEMENT_CONTRAT N──1 FACTURE_CONTRAT  EXAM_AGENCE N──1 MONITEUR
ENCAISSEMENT_FACTURE N──1 FACTURE_CONTRAT  EXAMEN N──1 EXAM_PREVISIONNEL / LIEUX / INSPECTEURS
ENCAISSEMENT_FACTURE N──1 ENCAISSEMENT_CONTRAT
                                           DEVIS_ELEVE 1──N FORMATIONS_DU_DEVIS 1──N PRODUITS_DEVIS_ELEVE
PRODUIT_PLANNIF N──1 PRODUITS              PROPOSITION_ELEVE 1──N FORMATIONS_DE_LA_PROPOSITION
PLANNING_FORMATION_BASE N──1 FORMATION_BASE     1──N PRODUITS_PROPOSITION_ELEVE
PRODUIT_FORMATION (FORMATION_BASE × PRODUITS)
```

(À compléter par le tableau de vérification § 7.)

## 6. Tables vides (39 — sans fichier CSV)

W_detail_inscr_formation, resultats_departement, courriers, factures, NAVETTE_LIGNE,
periode_inscriptions, TYPE_PIECES, Moniteur_Prime, NAVETTE_LIEUX, NAVETTE_ELEVE,
primes_inscriptions, sequence_timeo, interfaces, Perso, STAGIAIRES, CONVENTIONS, STAGE,
REGUL_moniteur, ca_produits_FP_Hors_logeplan, historique_eleve_competence, eleve_verif,
eleve_verif_detail, eleve_bilan, eleve_bilan_theme, eleve_bilan_detail, NAVETTE_ELEVE_V2,
gestion_document_constat, NAVETTE_Capacite_V2, distance_domicile_travail,
gestion_document_vehicule, Distance_inter_agence, Tarif_rouge, Exam_previ_entreprise,
Commentaires_formateur_jour, Eleves_fp_une_formation, Rapprochement_conv_coll,
creation_web_e_com, gestion_document_salarie, Photo.

Remarques : `factures`, `courriers`, `TYPE_PIECES` (0 enr.) ; `Perso`, `STAGIAIRES` (521 champs !),
`CONVENTIONS`, `STAGE` sont des modules FP/legacy inutilisés.

## 7. Vérifications d'intégrité référentielle (échantillons 200 k lignes, 30/11/2026)

Méthode : jeu de PK parent chargé intégralement ; lecture des enfants limitée à 200 000 lignes.
`nonRef` = champ vide ou `0`. Les « écarts » listés sont les valeurs introuvables (orphelins).

**Liens vérifiés sans écart :**
`contrat.id_agence`, `contrat.id_activite` (7 115 nonRef), `formations_du_contrat.id_formation_base`
(55 247 nonRef = formations sans formation_base), `Facture_contrat.id_agence`,
`Lig_facture_contrat.id_facture_contrat`, `Lig_facture_contrat.id_produit`,
`Encaissement_contrat.id_facture_contrat` (126 432 nonRef), `Encaissement_contrat.id_reglement_agence`,
`Produits_plannif_eleve.id_eleve/contrat/produit/formation_du_contrat/moniteur/agence_produit/facture_contrat`,
`moniteur_produit_plannif.id_moniteur/agence/produit/exam`, `produit_plannif.id_planning_base/id_produit`,
`examen.id_inspecteur/lieu/exam_previsionnel`, `exam_agence.id_agence`, `Heures_moniteur.id_moniteur/agence`,
`Planning_formation_base.id_formation_base/agence`, `produit_formation.*`, `Vehicules.*`,
`agence_moniteur.*`, `famille_produits.id_activite`, `Activités_formations.*`, `ca_produits.id_agence`,
`resa_form_plannif.id_contrat`.

**Orphelins constatés (parents supprimés dans LogePlan) :**
| Lien | Écarts (exemples) | Interprétation |
|---|---|---|
| contrat.id_eleve | 3 (7240, 13680, 36701) | élèves supprimés |
| contrat.id_hotesse | 99999 (2 539 nonRef) | **99999 = hotesse fictive** (reprises/imports) |
| formations_du_contrat.id_contrat | 3 (13873…) | contrats supprimés |
| formations_du_contrat.id_planning_base | 86, 116… (179 135 nonRef) | sessions supprimées ; souvent 0 (sans session) |
| Facture_contrat.id_eleve / id_formation_contrat | 5174, 8314 / 71183… | supprimés |
| Encaissement_contrat.id_eleve | 9, 21 | supprimés |
| Produits_plannif_eleve.id_mono_produit_plannif | 3 (475248…) | lignes mono supprimées |
| moniteur_produit_plannif.id_produit_planif | 6443, 6442… — **199 649 nonRef** | la planif mono est **majoritairement ad hoc** (id_produit_planif=0) : elle porte ses propres date/heures/produit |
| famille_produits.id_produits | 102 | produit supprimé |
| km_aac / comment_eleve / evenements_de_eleve / gestion_document .id_eleve | qq unités | élèves supprimés |
| resa_form_plannif.id_planning_base | 2385, 95894, 100103 | sessions supprimées |

**Constatations structurantes :**
- `Lig_facture_contrat.id_produit_plannif_eleve` : **100 % à 0 sur l'échantillon** — le lien
  ligne de facture → ligne de planning existe au schéma mais n'est quasiment pas renseigné
  (à revérifier sur l'ensemble du fichier lors de l'import).
- `exam_agence.id_moniteur` : 100 % à 0 — colonne inutilisée dans les données.
- Les FK non renseignées valent **`0`** (jamais vide) ; pas de contrainte FK dans la source 4D non plus.

## 8. Points d'attention pour l'import GPLearn (gp3301)

Voir le **plan d'importation détaillé : `PLAN-IMPORT-GPLEARN.md`** (même dossier). Synthèse des
points structurants constatés pendant la cartographie :
- GPLearn n'a **pas de table « contrat »** (`contrats` = scans signés) : le contrat est représenté
  par la facture de forfait (`factures`/`lfacture`) ; `contrat` LogePlan → enrichissement de `tiers`
  + table de mapping.
- `factures.numero` et `reglts.numero` sont **PK dans GPLearn** alors que les numéros LogePlan ne
  sont pas uniques (273 184 num_facture distincts / 276 232 ; 13 585 contrats « argan » ; 72 doublons
  num_reglement) → renumérotation, originaux conservés en libelle + staging.
- 88 codes produits LogePlan sur 154 font **5 caractères** pour un `produits.code` varchar(4) →
  table de correspondance de codes.
- gp3301 (clone de Tours) contient des référentiels Tours : agence `3301` « Bordeaux » (conflit avec
  ECF CARBON BLANC 3301), 70 produits Tours à remplacer, 24 familles/13 filières/26 permis à
  conserver + mapper.
- `Eleves.photo` et les photos d'Administratifs/Moniteur sont des champs 4D Image **exclus de
  l'export** ; `gestion_document` ne contient que des métadonnées (fichiers restés sur le serveur
  LogePlan) → décision à prendre sur les documents/photos.
- Historique depuis 1998 (dates, exercices antérieurs) : vérifier l'impact sur les états GPLearn.
- Pas de table véhicules dans GPLearn → le parc LogePlan (Vehicules, affectations…) reste hors
  GPLearn (hors périmètre du chantier d'import, à confirmer).
