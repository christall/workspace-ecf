import sys
from pathlib import Path

IMPORT_DIR = Path(__file__).resolve().parent.parent
VENDOR_DIR = IMPORT_DIR / "vendor"
if str(VENDOR_DIR) not in sys.path:
    sys.path.insert(0, str(VENDOR_DIR))

_ENV_PATH = IMPORT_DIR / ".env"


def _load_env(path):
    env = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip()
    return env


_ENV = _load_env(_ENV_PATH)

DB_HOST = _ENV["DB_HOST"]
DB_PORT = int(_ENV["DB_PORT"])
DB_USER = _ENV["DB_USER"]
DB_PASSWORD = _ENV["DB_PASSWORD"]
DB_TARGET = _ENV["DB_TARGET"]
DB_STAGING = _ENV["DB_STAGING"]
CSV_DIR = _ENV["CSV_DIR"]
NEW_USER_PWD = _ENV.get("NEW_USER_PWD")

RAPPORTS_DIR = IMPORT_DIR / "rapports"
XLSX_CORRESPONDANCES = IMPORT_DIR / "correspondances_logeplan_gplearn.xlsx"

# Décisions actées 30/11/2026 (PLAN-IMPORT-GPLEARN.md §7) appliquées par défaut
# sur ce galop d'essai — à ajuster sur la 2e importation si Christophe/Guillaume
# tranchent différemment.
AGENCE_REAFFECTATION_3301 = "3308"  # intervt/modeles/user actuels -> ECF EYSINES B (proposé, à confirmer)
HOTESSE_FICTIVE_ID = "99999"  # -> iduser NULL sur les lignes importées (pas de user IMPORT dédié)
