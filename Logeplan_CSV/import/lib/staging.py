"""Base de staging jetable import_logeplan (PLAN-IMPORT-GPLEARN.md §2).

reset_staging() : DROP+CREATE complet (rejouable à volonté, ne touche pas gp3301).
"""
from . import config, db

DDL = """
CREATE TABLE map_agences (
    id_agence_lp INT PRIMARY KEY,
    code_gp3301 VARCHAR(4) NOT NULL
) ENGINE=InnoDB;

CREATE TABLE map_eleves (
    id_eleve INT PRIMARY KEY,
    code_tiers INT NOT NULL,
    INDEX (code_tiers)
) ENGINE=InnoDB;

CREATE TABLE map_monos (
    id_moniteur INT PRIMARY KEY,
    code_intervt INT NOT NULL
) ENGINE=InnoDB;

CREATE TABLE map_administratifs (
    id_administratif INT PRIMARY KEY,
    iduser INT NOT NULL
) ENGINE=InnoDB;

CREATE TABLE map_produits (
    id_produit INT PRIMARY KEY,
    code_gp3301 VARCHAR(4) NOT NULL
) ENGINE=InnoDB;

CREATE TABLE map_contrats (
    id_contrat INT PRIMARY KEY,
    id_eleve INT,
    code_tiers INT,
    type_permis VARCHAR(10),
    idpermis INT,
    idfiliere INT,
    famille VARCHAR(2),
    num_contrat_origine VARCHAR(50),
    INDEX (id_eleve)
) ENGINE=InnoDB;

CREATE TABLE map_fdc (
    id_formation_contrat INT PRIMARY KEY,
    id_contrat INT,
    INDEX (id_contrat)
) ENGINE=InnoDB;

CREATE TABLE map_factures (
    id_facture_contrat INT PRIMARY KEY,
    numero INT NOT NULL,
    INDEX (numero)
) ENGINE=InnoDB;

CREATE TABLE map_reglts (
    id_encaissement_contrat INT PRIMARY KEY,
    numero INT NOT NULL,
    INDEX (numero)
) ENGINE=InnoDB;

CREATE TABLE map_examens (
    id_exam INT PRIMARY KEY,
    idexam INT NOT NULL
) ENGINE=InnoDB;

CREATE TABLE map_plgarg (
    source_table VARCHAR(40) NOT NULL,
    source_id BIGINT NOT NULL,
    idplgarg BIGINT NOT NULL,
    PRIMARY KEY (source_table, source_id),
    INDEX (idplgarg)
) ENGINE=InnoDB;

CREATE TABLE xref_agences (
    id_agence_lp INT PRIMARY KEY,
    code_gp3301 VARCHAR(4),
    nom VARCHAR(100),
    nom_public VARCHAR(100),
    siret VARCHAR(20),
    agrement VARCHAR(30),
    adresse VARCHAR(200),
    cp VARCHAR(10),
    ville VARCHAR(100),
    tel VARCHAR(20),
    iban VARCHAR(40),
    fermee_le VARCHAR(20),
    remarque VARCHAR(255)
) ENGINE=InnoDB;

CREATE TABLE xref_produits (
    id_produit_lp INT PRIMARY KEY,
    code_lp VARCHAR(10),
    libelle_lp VARCHAR(100),
    type_lp VARCHAR(10),
    decision VARCHAR(20),
    code_gp3301 VARCHAR(4),
    libelle_gp3301 VARCHAR(100),
    commentaire VARCHAR(255)
) ENGINE=InnoDB;

CREATE TABLE xref_type_permis (
    type_permis_lp VARCHAR(12) PRIMARY KEY,
    nb_contrats INT,
    idpermis INT,
    idfiliere INT,
    famille VARCHAR(2),
    commentaire VARCHAR(255)
) ENGINE=InnoDB;

CREATE TABLE xref_tva (
    id_tva_lp VARCHAR(4) PRIMARY KEY,
    code_gp3301 VARCHAR(4),
    libelle VARCHAR(100)
) ENGINE=InnoDB;

CREATE TABLE xref_reglements (
    id_reglement_lp INT PRIMARY KEY,
    libelle_lp VARCHAR(50),
    reglts_type CHAR(1),
    commentaire VARCHAR(100)
) ENGINE=InnoDB;

CREATE TABLE ctrl_rapports (
    id INT AUTO_INCREMENT PRIMARY KEY,
    etape VARCHAR(40),
    cle VARCHAR(80),
    valeur VARCHAR(255),
    ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

CREATE TABLE ctrl_anomalies (
    id INT AUTO_INCREMENT PRIMARY KEY,
    etape VARCHAR(40),
    source_table VARCHAR(60),
    source_id VARCHAR(40),
    type VARCHAR(60),
    detail TEXT,
    ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

CREATE TABLE ctrl_encodage (
    id INT AUTO_INCREMENT PRIMARY KEY,
    etape VARCHAR(40),
    source_table VARCHAR(60),
    source_id VARCHAR(40),
    colonne VARCHAR(60),
    valeur_originale TEXT,
    valeur_convertie TEXT,
    ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;
"""


def reset_staging():
    conn = db.server_conn()
    cur = conn.cursor()
    cur.execute(f"DROP DATABASE IF EXISTS `{config.DB_STAGING}`")
    cur.execute(f"CREATE DATABASE `{config.DB_STAGING}` CHARACTER SET utf8mb4")
    cur.execute(f"USE `{config.DB_STAGING}`")
    for stmt in DDL.split(";\n\n"):
        stmt = stmt.strip()
        if stmt:
            cur.execute(stmt)
    conn.close()


def log_rapport(etape, cle, valeur):
    conn = db.staging_conn()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO ctrl_rapports (etape, cle, valeur) VALUES (%s, %s, %s)",
        (etape, cle, str(valeur)),
    )
    conn.commit()
    conn.close()


def bulk_log_anomalies(etape, rows):
    """rows: itérable de (source_table, source_id, type, detail)."""
    rows = list(rows)
    if not rows:
        return
    conn = db.staging_conn()
    cur = conn.cursor()
    cur.executemany(
        "INSERT INTO ctrl_anomalies (etape, source_table, source_id, type, detail) VALUES (%s,%s,%s,%s,%s)",
        [(etape, r[0], r[1], r[2], r[3]) for r in rows],
    )
    conn.commit()
    conn.close()


def bulk_log_encodage(etape, source_table, rows):
    """rows : itérable de (ctx, original, converti) produit par db.clean_latin1,
    où ctx = (table, source_id) ou None."""
    rows = list(rows)
    if not rows:
        return
    conn = db.staging_conn()
    cur = conn.cursor()

    def source_id(ctx):
        if isinstance(ctx, tuple) and len(ctx) >= 2:
            return str(ctx[1])
        return str(ctx) if ctx is not None else None

    cur.executemany(
        "INSERT INTO ctrl_encodage (etape, source_table, source_id, valeur_originale, valeur_convertie) "
        "VALUES (%s,%s,%s,%s,%s)",
        [(etape, source_table, source_id(r[0]), r[1], r[2]) for r in rows],
    )
    conn.commit()
    conn.close()
