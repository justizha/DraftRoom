from pathlib import Path

BASE_URL = "https://arena.rone.dev"
TIMEOUT = 30.0

# backend/src/mlbb_stats/config.py -> parents[2] is backend/
BACKEND_ROOT = Path(__file__).resolve().parents[2]
REPO_ROOT = BACKEND_ROOT.parent
RAW_DIR = BACKEND_ROOT / "data" / "raw"
FRONTEND_DATA_DIR = REPO_ROOT / "frontend" / "public" / "data"
DB_PATH = BACKEND_ROOT / "data" / "mlbb.db"
BACKUP_DIR = BACKEND_ROOT / "data" / "backups"