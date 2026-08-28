"""
Centralised, env-driven configuration. Nothing else in the codebase should
call os.environ directly — import from here so every setting lives in one
place and defaults are visible.
"""
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent

# --- LLM provider selection ---
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "openrouter").strip().lower()
assert LLM_PROVIDER in ("openrouter", "lmstudio"), (
    f"LLM_PROVIDER must be 'openrouter' or 'lmstudio', got {LLM_PROVIDER!r}"
)

# --- OpenRouter ---
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
OPENROUTER_MODEL = os.getenv("OPENROUTER_MODEL", "anthropic/claude-sonnet-4.5")
OPENROUTER_BASE_URL = os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")

# --- LM Studio ---
LM_STUDIO_BASE_URL = os.getenv("LM_STUDIO_BASE_URL", "http://localhost:1234/v1")
LM_STUDIO_MODEL = os.getenv("LM_STUDIO_MODEL", "")

# --- Determinism ---
LLM_TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0"))
LLM_SEED = int(os.getenv("LLM_SEED", "42"))
LLM_TOP_P = float(os.getenv("LLM_TOP_P", "0"))  # 0 => greedy-equivalent nucleus

# --- Paths ---
DATA_DIR = BASE_DIR / os.getenv("DATA_DIR", "data")
CACHE_DIR = BASE_DIR / os.getenv("CACHE_DIR", "cache")
CACHE_DIR.mkdir(exist_ok=True)

TICKETS_PATH = DATA_DIR / "tickets.json"
ACCOUNTS_PATH = DATA_DIR / "accounts.json"

# --- Business rules ---
TICKET_WINDOW_DAYS = int(os.getenv("TICKET_WINDOW_DAYS", "90"))

# Bumping this invalidates the determinism cache for every account (use when
# prompts.py or risk_detector.py logic changes in a way that should affect
# output).
PROMPT_VERSION = "v1"
