"""Étape 2 — Eleves -> tiers (PLAN-IMPORT-GPLEARN.md §5.1, §8.2).

idpermis/idfiliere/famille dérivés du type_permis du DERNIER contrat (date_inscription
max, id_contrat en départage) via staging.xref_type_permis. idnature : règles du
classeur 07-Natures (prospect > annulation_permis > conduite supervisée > défaut Elève).
map_contrats alimentée pour TOUS les contrats (pas seulement le dernier), pour les
étapes 4/5/6 (devis/factures/encaissements) qui référencent id_contrat.
"""
import datetime as _dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lib import db, staging

ETAPE = "02_eleves"

GENRE_SEXE = {"Monsieur": "M", "Madame": "F", "Mademoiselle": "F"}

# Classeur 07-Natures (ordre de priorité non explicite -> statut déclaratif avant modalité)
IDNATURE_PROSPECT = 2
IDNATURE_ANNULATION = 16
IDNATURE_CS = 11
IDNATURE_DEFAUT = 1

FAMILLE_DEFAUT = "99"  # xref_type_permis["" ] -> "(à répartir)", pas de contrat / type_permis inconnu


def _load_xref_agences(scur):
    scur.execute("SELECT id_agence_lp, code_gp3301 FROM xref_agences")
    return {str(r[0]): r[1] for r in scur.fetchall()}


def _load_xref_type_permis(scur):
    scur.execute("SELECT type_permis_lp, idpermis, idfiliere, famille FROM xref_type_permis")
    return {r[0]: {"idpermis": r[1], "idfiliere": r[2], "famille": r[3]} for r in scur.fetchall()}


def _tri_contrat(light):
    # date absente -> traitée comme la plus ancienne possible (id_contrat départage alors seul)
    return (light["date_insc"] or _dt.date.min, light["id_contrat"])


def _dernier_contrat_par_eleve(rpt):
    """Dernier contrat (date_inscription max, id_contrat en départage) + tous les contrats
    (allégés) pour map_contrats."""
    best = {}
    tous = []
    n = 0
    for row in db.read_csv("contrat"):
        n += 1
        id_eleve = db.parse_int(row.get("id_eleve"))
        id_contrat = db.parse_int(row.get("id_contrat"))
        if id_eleve is None or id_contrat is None:
            continue
        light = {
            "id_contrat": id_contrat,
            "id_eleve": id_eleve,
            "type_permis": (row.get("type_permis") or "").strip(),
            "conduite_supervisee": row.get("conduite_supervisée"),
            "Nom_Tuteur": row.get("Nom_Tuteur"),
            "Prenom_Tuteur": row.get("Prenom_Tuteur"),
            "Nom_accompagnateur1": row.get("Nom_accompagnateur1"),
            "num_contrat": row.get("num_contrat"),
            "date_insc": db.parse_date4d(row.get("date_inscription")),
        }
        tous.append(light)
        cur_best = best.get(id_eleve)
        if cur_best is None or _tri_contrat(light) >= _tri_contrat(cur_best):
            best[id_eleve] = light
    rpt.log(f"contrat : {n} lignes lues, {len(best)} élèves avec au moins un contrat, {len(tous)} contrats retenus")
    return best, tous


def run():
    rpt = db.Report(ETAPE)
    tconn = db.target_conn()
    sconn = db.staging_conn()
    tcur = tconn.cursor()
    scur = sconn.cursor()
    encodage_log = []
    anomalies = []

    agence_map = _load_xref_agences(scur)
    type_permis_map = _load_xref_type_permis(scur)
    rpt.log(f"{len(agence_map)} agences, {len(type_permis_map)} type_permis chargés depuis staging")

    profession_map = {r["id_profession"]: r["libelle"] for r in db.read_csv("Profession")}
    nationalite_map = {r["id_Nat"]: r["Lib_Nat"] for r in db.read_csv("Nationalite")}

    rpt.section("Dernier contrat par élève")
    dernier_contrat, tous_contrats = _dernier_contrat_par_eleve(rpt)

    tcur.execute("SELECT COUNT(*) FROM tiers")
    if tcur.fetchone()[0] > 0:
        raise RuntimeError("tiers non vide : étape 2 déjà jouée, reset manuel requis avant relance")

    rpt.section("Import Eleves -> tiers")
    insert_sql = (
        "INSERT INTO tiers (famille, idnature, agenceresp, agenceinsc, nom, prenom, nom_jf, sexe, "
        "ville_naiss, dept_naiss, pays_naiss, deliv_1erp, no_primata, profession, no_neph, nationalite, "
        "date1erp, dateenr, datevism, adr1, adr2, codep, ville, tel, tel2, email, dateinscr, datenaiss, "
        "ex_nb_t, ex_nb_p, ex_nb_c, ex_dpres_t, ex_dpres_p, ex_dpres_c, ex_dobt_t, ex_dobt_p, ex_dobt_c, "
        "accomp1, accomp2, autres_prenoms, id_elv_webform, annulation, telaccomp, emailaccomp, "
        "adr_numero, adr_extension, adr_typevoie, adr_nomvoie, adr_complement, coord_lat_x, coord_lng_y, "
        "ident_appli_aac, pwd_appli_aac, id_tgd, login_tgd, pass_tgd, mobilite_reduite, idpermis, idfiliere, "
        "ok_conserv_data_rgpd, accord_cons_data_rgpd) "
        "VALUES (" + ",".join(["%s"] * 61) + ")"
    )

    batch = []
    eleve_ids_batch = []
    eleve_to_tiers = {}
    n_total = 0
    n_anomalies_agence = 0
    BATCH_SIZE = 1000

    def flush():
        nonlocal batch, eleve_ids_batch
        if not batch:
            return
        tcur.executemany(insert_sql, batch)
        first_id = tcur.lastrowid
        for offset, id_eleve in enumerate(eleve_ids_batch):
            eleve_to_tiers[id_eleve] = first_id + offset
        tconn.commit()
        batch = []
        eleve_ids_batch = []

    for row in db.read_csv("Eleves"):
        n_total += 1
        id_eleve = db.parse_int(row["id_eleve"])
        ctx = ("Eleves", str(id_eleve))

        id_agence_insc = db.zero_to_none(row.get("id_agence_inscription"))
        agenceinsc = agence_map.get(id_agence_insc)
        if id_agence_insc and agenceinsc is None:
            anomalies.append(("Eleves", str(id_eleve), "agence_inscription_non_mappee", id_agence_insc))
            n_anomalies_agence += 1
        if agenceinsc is None:
            # 10/44840 lignes à id_agence_inscription='0' ou '9999' (sentinelle) -> repli sur
            # l'agence LP=1 (ECF EYSINES B, 68% des élèves), à défaut de mieux
            agenceinsc = agence_map.get("1")

        dc = dernier_contrat.get(id_eleve)
        tp = dc["type_permis"] if dc else ""
        tp_info = type_permis_map.get(tp)
        if tp_info:
            idpermis, idfiliere, famille = tp_info["idpermis"], tp_info["idfiliere"], tp_info["famille"]
        else:
            idpermis, idfiliere, famille = None, None, FAMILLE_DEFAUT
            if tp:
                anomalies.append(("Eleves", str(id_eleve), "type_permis_non_mappe", tp))

        prospect = row.get("prospect") == "1"
        annulation_permis = row.get("annulation_permis") == "1"
        cs = bool(dc and str(dc.get("conduite_supervisee") or "").strip() == "1")
        if prospect:
            idnature = IDNATURE_PROSPECT
        elif annulation_permis:
            idnature = IDNATURE_ANNULATION
        elif cs:
            idnature = IDNATURE_CS
        else:
            idnature = IDNATURE_DEFAUT

        genre = (row.get("genre") or "").strip()
        sexe = GENRE_SEXE.get(genre)

        autres_prenoms = " ".join(p for p in (row.get("prenom2"), row.get("prenom3"), row.get("prenom4"), row.get("prenom5")) if p)[:50]

        adr2_parts = [p for p in (row.get("adr2"), row.get("adr3")) if p]
        adr2 = db.clean_latin1(", ".join(adr2_parts)[:64] if adr2_parts else None, ctx, encodage_log)

        accomp1 = accomp2 = None
        if dc:
            nom_tuteur = " ".join(p for p in (dc.get("Prenom_Tuteur"), dc.get("Nom_Tuteur")) if p).strip()
            accomp1 = db.clean_latin1(nom_tuteur[:50] if nom_tuteur else None, ctx, encodage_log)
            accomp2 = db.clean_latin1((dc.get("Nom_accompagnateur1") or None), ctx, encodage_log)
            if accomp2:
                accomp2 = accomp2[:50]

        profession = profession_map.get(db.zero_to_none(row.get("id_profession")))
        nationalite = nationalite_map.get(db.zero_to_none(row.get("nationalite")))

        batch.append((
            famille, idnature, agenceinsc, agenceinsc,
            db.clean_latin1(row.get("nom_naissance"), ctx, encodage_log),
            db.clean_latin1(row.get("prenom"), ctx, encodage_log),
            db.clean_latin1(row.get("nom_epoux"), ctx, encodage_log),
            sexe,
            db.clean_latin1(row.get("lieu_naissance"), ctx, encodage_log),
            row.get("dep_naissance") or None,
            db.clean_latin1(row.get("pays_naissance"), ctx, encodage_log),
            db.clean_latin1(row.get("lieu_obtention_primata"), ctx, encodage_log),
            row.get("num_primata") or None,
            db.clean_latin1(profession, ctx, encodage_log),
            row.get("neph") or None,
            db.clean_latin1(nationalite, ctx, encodage_log),
            db.parse_date4d(row.get("date_obtention_primata")),
            db.parse_date4d(row.get("date_creation_fiche")),
            db.parse_date4d(row.get("date_visite_medicale")),
            db.clean_latin1(row.get("adr1"), ctx, encodage_log),
            adr2,
            row.get("code_postal") or None,
            db.clean_latin1(row.get("ville"), ctx, encodage_log),
            row.get("tel_domicile") or None,
            row.get("gsm") or None,
            db.clean_latin1(row.get("email"), ctx, encodage_log),
            db.parse_date4d(row.get("date_creation_fiche")),
            db.parse_date4d(row.get("date_naissance")),
            db.parse_int(row.get("nb_passage_theo")),
            db.parse_int(row.get("nb_passage_plateau")),
            db.parse_int(row.get("nb_passage_circula")),
            db.parse_date4d(row.get("date_presentation_ant_theo")),
            db.parse_date4d(row.get("date_presentation_ant_plateau")),
            db.parse_date4d(row.get("date_presentation_ant_circuB")),
            db.parse_date4d(row.get("date_obtention_ant_theo")),
            db.parse_date4d(row.get("date_obtention_ant_plateau")),
            db.parse_date4d(row.get("date_obtention_ant_circuB")),
            accomp1, accomp2,
            autres_prenoms or None,
            db.parse_int(row.get("id_webformation_eleve")),
            1 if annulation_permis else 0,
            row.get("gsm_tuteur") or None,
            db.clean_latin1(row.get("email_parent"), ctx, encodage_log),
            row.get("num_voie") or None,
            row.get("extention_voie") or None,
            row.get("Type_voie") or None,
            db.clean_latin1(row.get("nom_voie"), ctx, encodage_log),
            db.clean_latin1(row.get("Complement_adresse"), ctx, encodage_log),
            db.parse_amount(row.get("latitude")),
            db.parse_amount(row.get("longitude")),
            row.get("ap_aac_identifiant") or None,
            row.get("ap_aac_motpasse") or None,
            row.get("tgd_guid") or None,
            row.get("Identifiant_TGD") or None,
            None,  # pass_tgd : pas de colonne mot de passe TGD distincte identifiée dans Eleves.csv
            1 if row.get("pmr") == "1" else 0,
            idpermis, idfiliere,
            0 if row.get("Droit_a_oubli") == "1" else None,
            1 if row.get("Droit_a_oubli") == "1" else None,
        ))
        eleve_ids_batch.append(id_eleve)

        if len(batch) >= BATCH_SIZE:
            flush()

    flush()
    rpt.log(f"{n_total} élèves lus, {len(eleve_to_tiers)} tiers créés, "
            f"{n_anomalies_agence} agence_inscription non mappée (repli appliqué)")

    scur.executemany(
        "INSERT INTO map_eleves (id_eleve, code_tiers) VALUES (%s,%s)",
        list(eleve_to_tiers.items()),
    )
    sconn.commit()

    rpt.section("map_contrats (tous les contrats, pour étapes 4/5/6)")
    map_contrats_rows = []
    n_contrat_sans_tiers = 0
    for c in tous_contrats:
        code_tiers = eleve_to_tiers.get(c["id_eleve"])
        if code_tiers is None:
            n_contrat_sans_tiers += 1
        tp_info = type_permis_map.get(c["type_permis"], {})
        map_contrats_rows.append((
            c["id_contrat"], c["id_eleve"], code_tiers, c["type_permis"] or None,
            tp_info.get("idpermis"), tp_info.get("idfiliere"), tp_info.get("famille"),
            c["num_contrat"],
        ))
    scur.executemany(
        "INSERT INTO map_contrats (id_contrat, id_eleve, code_tiers, type_permis, idpermis, idfiliere, famille, num_contrat_origine) "
        "VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
        map_contrats_rows,
    )
    sconn.commit()
    rpt.log(f"{len(map_contrats_rows)} contrats mappés ({n_contrat_sans_tiers} sans tiers résolu)")

    staging.bulk_log_anomalies(ETAPE, anomalies)
    staging.bulk_log_encodage(ETAPE, "Eleves", encodage_log)
    rpt.log(f"{len(anomalies)} anomalies, {len(encodage_log)} caractères non latin1 translitérés/journalisés")

    tcur.close()
    scur.close()
    tconn.close()
    sconn.close()
    return rpt.save()


if __name__ == "__main__":
    run()
