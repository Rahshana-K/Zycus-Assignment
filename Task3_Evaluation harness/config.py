"""
Central config for the eval harness. Everything is env-driven -- copy
.env.example to .env and fill in. Nothing here is hardcoded so the same
harness can point at different checkouts / ports / models without code
changes.
"""
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()


def _float(name, default):
    val = os.getenv(name)
    return float(val) if val not in (None, "") else default


def _int_or_none(name):
    val = os.getenv(name)
    return int(val) if val not in (None, "") else None


# --- Judge LLM provider (used only for LLM-as-judge scoring calls) ---
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "openrouter").strip().lower()

OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
OPENROUTER_MODEL = os.getenv("OPENROUTER_MODEL", "anthropic/claude-sonnet-4.5")

LMSTUDIO_BASE_URL = os.getenv("LMSTUDIO_BASE_URL", "http://localhost:1234/v1")
LMSTUDIO_MODEL = os.getenv("LMSTUDIO_MODEL", "qwen2.5-7b-instruct")

JUDGE_TEMPERATURE = _float("JUDGE_TEMPERATURE", 0.0)
JUDGE_SEED = _int_or_none("JUDGE_SEED")

# --- Task 1 (triage-pipeline) target under test ---
TASK1_MODE = os.getenv("TASK1_MODE", "rest").strip().lower()          # rest | import
TASK1_BASE_URL = os.getenv("TASK1_BASE_URL", "http://localhost:8000")
TASK1_PROJECT_ROOT = os.getenv("TASK1_PROJECT_ROOT", "../triage-pipeline")
TASK1_PYTHON = os.getenv("TASK1_PYTHON", "python")

# --- Task 2 (tam_brief) target under test ---
TASK2_MODE = os.getenv("TASK2_MODE", "cli").strip().lower()           # cli | import
TASK2_PROJECT_ROOT = os.getenv("TASK2_PROJECT_ROOT", "../tam_brief")
TASK2_PYTHON = os.getenv("TASK2_PYTHON", "python")

PASS_THRESHOLD_DEFAULT = _float("PASS_THRESHOLD_DEFAULT", 0.7)

REPORTS_DIR = Path(os.getenv("REPORTS_DIR", "reports"))
TESTCASES_DIR = Path(os.getenv("TESTCASES_DIR", "testcases"))
