"""Settings. Everything can be overridden with environment variables."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

# SQLite by default (zero setup). For PostgreSQL set e.g.
# DATABASE_URL=postgresql+psycopg2://user:password@localhost:5432/aijudge
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{(BASE_DIR / 'aijudge.db').as_posix()}")

SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-change-me-in-production")
TOKEN_HOURS = int(os.getenv("TOKEN_HOURS", "8"))

# Origins of the React app (Vite dev server and `vite preview`)
CORS_ORIGINS = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://localhost:4173").split(",")

MAX_FILE_MB = 10
ALLOWED_EXT = {".pdf", ".docx", ".txt", ".jpg", ".jpeg", ".png"}

# Set USE_EMBEDDINGS=1 (and install sentence-transformers) to enable real semantic search.
USE_EMBEDDINGS = os.getenv("USE_EMBEDDINGS", "0") == "1"
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "intfloat/multilingual-e5-small")

# Hybrid search weights for Reciprocal Rank Fusion
W_LEXICAL = 0.3
W_SEMANTIC = 0.7
ABSTAIN_THRESHOLD = 0.4
