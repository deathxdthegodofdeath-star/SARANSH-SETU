import os
from pathlib import Path

# ─── Base Paths ───────────────────────────────────────────────
BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"
UPLOADS_DIR = DATA_DIR / "uploads"
VECTOR_DB_DIR = DATA_DIR / "vectordb"
LOGS_DIR = DATA_DIR / "logs"
DB_PATH = DATA_DIR / "copilot.db"

# Create directories if they don't exist
for d in [DATA_DIR, UPLOADS_DIR, VECTOR_DB_DIR, LOGS_DIR]:
    d.mkdir(parents=True, exist_ok=True)

# ─── Ollama Settings ──────────────────────────────────────────
OLLAMA_BASE_URL = "http://localhost:11434"
OLLAMA_LLM_MODEL = "llama3"
OLLAMA_EMBED_MODEL = "nomic-embed-text"

# ─── Security Settings ────────────────────────────────────────
SECRET_KEY = "saransh_setu_secret_key_change_this_in_production_2024"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60

# ─── USB Key Settings ─────────────────────────────────────────
AUTHORIZED_USB_SERIAL = "YOUR_USB_SERIAL_HERE"
USB_CHECK_ENABLED = False  # Set True after you find your USB serial

# ─── Kill Switch Settings ─────────────────────────────────────
KILL_SWITCH_FILE = BASE_DIR / "KILL_SWITCH_ACTIVE"
KILL_SWITCH_ENABLED = True

# ─── Translation Settings (Ollama offline) ────────────────────
SUPPORTED_LANGUAGES = {
    "hindi": "hi",
    "bengali": "bn",
    "tamil": "ta",
    "telugu": "te",
    "marathi": "mr",
    "gujarati": "gu",
    "kannada": "kn",
    "malayalam": "ml",
    "punjabi": "pa",
    "odia": "or",
    "english": "en"
}

# ─── App Settings ─────────────────────────────────────────────
APP_NAME = "Saransh Setu"
APP_VERSION = "1.0.0"
MAX_UPLOAD_SIZE_MB = 50
CHUNK_SIZE = 500
CHUNK_OVERLAP = 50









