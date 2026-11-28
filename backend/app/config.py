"""Settings, read from environment variables or backend/.env."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
_env = BASE_DIR / ".env"
if _env.exists():  # tiny .env loader, no python-dotenv needed
    for line in _env.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip("'\""))

OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
OPENROUTER_BASE = "https://openrouter.ai/api/v1"
LLM_MODEL = os.getenv("LLM_MODEL", "openai/gpt-4o-mini")
EMBED_MODEL = os.getenv("EMBED_MODEL", "openai/text-embedding-3-small")
APP_URL = os.getenv("APP_URL", "http://localhost:5173")

DEMO_MODE = not OPENROUTER_API_KEY

# Similarity thresholds (cosine). Real embeddings and the offline demo
# embeddings live on different scales, so each has its own calibration.
if DEMO_MODE:
    SIM_MATCH, SIM_PARTIAL = 0.30, 0.15
else:
    SIM_MATCH, SIM_PARTIAL = 0.50, 0.36

MAX_FILE_MB = 5
TOP_K = 3                # resume chunks retrieved per job requirement
MAX_SESSIONS = 50        # analyses kept in memory for the "ask" chat
FRONTEND_DIST = BASE_DIR.parent / "frontend" / "dist"
