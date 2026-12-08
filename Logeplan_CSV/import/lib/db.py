import csv
import datetime
import os

from . import config

import pymysql
import pymysql.cursors

# Caractères UTF-8 fréquents dans l'export sans équivalent latin1_swedish_ci
# (constatés dans PLAN-IMPORT-GPLEARN.md §6, décision 7.9) -> translitération avant
# repli sur un remplacement avec journalisation.
_TRANSLIT = str.maketrans({
    "€": "EUR", "œ": "oe", "Œ": "OE",
    "—": "-", "–": "-", "‘": "'", "’": "'",
    "“": '"', "”": '"', "…": "...", " ": " ",
})


def target_conn():
    return pymysql.connect(
        host=config.DB_HOST, port=config.DB_PORT, user=config.DB_USER,
        password=config.DB_PASSWORD, database=config.DB_TARGET,
        charset="latin1", autocommit=False,
        cursorclass=pymysql.cursors.Cursor,
    )


def staging_conn():
    return pymysql.connect(
        host=config.DB_HOST, port=config.DB_PORT, user=config.DB_USER,
        password=config.DB_PASSWORD, database=config.DB_STAGING,
        charset="utf8mb4", autocommit=False,
        cursorclass=pymysql.cursors.Cursor,
    )


def server_conn():
    """Connexion sans base sélectionnée (pour CREATE DATABASE)."""
    return pymysql.connect(
        host=config.DB_HOST, port=config.DB_PORT, user=config.DB_USER,
        password=config.DB_PASSWORD, charset="utf8mb4", autocommit=True,
    )


def clean_latin1(value, ctx=None, encodage_log=None):
    """UTF-8 -> latin1_swedish_ci avec translitération puis repli journalisé (décision 7.9)."""
    if value is None:
        return None
    s = str(value)
    s2 = s.translate(_TRANSLIT)
    try:
        s2.encode("latin-1")
        return s2
    except UnicodeEncodeError:
        cleaned = s2.encode("latin-1", errors="replace").decode("latin-1")
        if encodage_log is not None:
            encodage_log.append((ctx, s, cleaned))
        return cleaned


def zero_to_none(v):
    if v is None:
        return None
    s = str(v).strip()
    if s in ("", "0"):
        return None
    return s


def parse_int(v):
    s = zero_to_none(v)
    if s is None:
        return None
    try:
        return int(float(s))
    except ValueError:
        return None


def parse_date4d(v):
    """Date/heure 4D 'YYYY-MM-DDTHH:MM:SS' (ou juste la date) -> datetime.date/datetime, None si vide/invalide."""
    if v is None:
        return None
    s = str(v).strip()
    if not s or s.startswith("0000-00-00"):
        return None
    try:
        if "T" in s:
            return datetime.datetime.strptime(s[:19], "%Y-%m-%dT%H:%M:%S")
        return datetime.datetime.strptime(s[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


def parse_amount(v):
    if v is None:
        return None
    s = str(v).strip().replace(" ", "").replace(" ", "")
    if not s:
        return None
    s = s.replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def read_csv(table_name, strip=True):
    """Générateur de dict par ligne ; utf-8-sig, ';', strip() systématique (tabulations parasites constatées)."""
    path = os.path.join(config.CSV_DIR, f"{table_name}.csv")
    with open(path, encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh, delimiter=";")
        for row in reader:
            if strip:
                row = {k: (v.strip() if isinstance(v, str) else v) for k, v in row.items()}
            yield row


def count_rows(table_name):
    path = os.path.join(config.CSV_DIR, f"{table_name}.csv")
    with open(path, encoding="utf-8-sig", newline="") as fh:
        return sum(1 for _ in fh) - 1


def batch_executemany(conn, sql, rows_iterable, batch_size=2000, commit_every=20000):
    """rows_iterable : itérable de tuples déjà dans l'ordre des %s du sql."""
    cur = conn.cursor()
    buf = []
    total = 0
    since_commit = 0
    for row in rows_iterable:
        buf.append(row)
        if len(buf) >= batch_size:
            cur.executemany(sql, buf)
            total += len(buf)
            since_commit += len(buf)
            buf = []
            if since_commit >= commit_every:
                conn.commit()
                since_commit = 0
    if buf:
        cur.executemany(sql, buf)
        total += len(buf)
    conn.commit()
    cur.close()
    return total


class Report:
    """Rapport texte par étape : Logeplan_CSV/import/rapports/<etape>.log"""

    def __init__(self, etape):
        self.etape = etape
        self.lines = []
        self._t0 = datetime.datetime.now()
        self.log(f"=== Étape {etape} — début {self._t0.isoformat(timespec='seconds')} ===")

    def log(self, msg):
        line = f"{datetime.datetime.now().isoformat(timespec='seconds')} {msg}"
        self.lines.append(line)
        print(line, flush=True)

    def section(self, titre):
        self.log(f"--- {titre} ---")

    def save(self):
        duree = datetime.datetime.now() - self._t0
        self.log(f"=== Étape {self.etape} — fin (durée {duree}) ===")
        config.RAPPORTS_DIR.mkdir(parents=True, exist_ok=True)
        path = config.RAPPORTS_DIR / f"{self.etape}.log"
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(self.lines) + "\n")
        return path
