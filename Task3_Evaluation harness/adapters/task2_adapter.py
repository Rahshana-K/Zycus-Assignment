"""
Adapter around the Task 2 TAM account-brief generator under test.

Two modes (set TASK2_MODE in .env):
  - "cli" (default): shells out to `python main.py --account-id X
           --json-out <tmpfile>` exactly as documented in the tam_brief
           README, then reads the JSON it wrote.
  - "import": calls a `generate_brief(account_id)`-shaped function inside
           the target project's own interpreter via subprocess (adjust
           the import/function name in `_run_import` if yours differs --
           the README only documents the CLI entry point, not a library
           function name, so this mode is a best-effort default).

`no_cache=True` forces `--no-cache` so the determinism test exercises the
LLM call + validation pipeline itself, not just a disk-cache hit.
"""
import json
import logging
import subprocess
import tempfile
from pathlib import Path

import config

logger = logging.getLogger(__name__)


def run_task2(account_id: str, no_cache: bool = False) -> dict:
    try:
        logger.info("Task 2 adapter: running in %s mode for account=%s (no_cache=%s)",
                    config.TASK2_MODE, account_id, no_cache)
        if config.TASK2_MODE == "cli":
            return _run_cli(account_id, no_cache)
        elif config.TASK2_MODE == "import":
            return _run_import(account_id, no_cache)
        else:
            raise ValueError(f"Unknown TASK2_MODE: {config.TASK2_MODE!r}")
    except Exception as e:  # noqa: BLE001
        logger.warning("Task 2 adapter failed for account=%s: %s", account_id, e)
        return {"_error": str(e)}


def _run_cli(account_id: str, no_cache: bool) -> dict:
    project_root = str(Path(config.TASK2_PROJECT_ROOT).resolve())
    with tempfile.TemporaryDirectory() as tmp:
        out_path = Path(tmp) / f"{account_id}.json"
        cmd = [config.TASK2_PYTHON, "main.py", "--account-id", account_id,
               "--format", "markdown", "--json-out", str(out_path)]
        if no_cache:
            cmd.append("--no-cache")
        proc = subprocess.run(cmd, capture_output=True, text=True,
                               cwd=project_root, timeout=180)
        if proc.returncode != 0:
            raise RuntimeError(proc.stderr.strip() or proc.stdout.strip() or "task2 CLI failed")
        if not out_path.exists():
            raise RuntimeError(f"no JSON output produced; stdout was: {proc.stdout[:500]!r}")
        data = json.loads(out_path.read_text())
        data["_stdout_markdown"] = proc.stdout
        return data


def _run_import(account_id: str, no_cache: bool) -> dict:
    project_root = str(Path(config.TASK2_PROJECT_ROOT).resolve())
    runner = f"""
import sys, json
sys.path.insert(0, {project_root!r})
from src.brief_generator import generate_brief  # adjust if your function differs
result = generate_brief(sys.argv[1], no_cache={no_cache})
payload = result if isinstance(result, dict) else (
    result.model_dump() if hasattr(result, "model_dump") else result.__dict__
)
print("___EVAL_RESULT___")
print(json.dumps(payload, default=str))
"""
    proc = subprocess.run(
        [config.TASK2_PYTHON, "-c", runner, account_id],
        capture_output=True, text=True, cwd=project_root, timeout=180,
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or "task2 import-mode subprocess failed")
    marker = "___EVAL_RESULT___"
    if marker not in proc.stdout:
        raise RuntimeError(f"no result marker in stdout: {proc.stdout!r}")
    json_line = proc.stdout.split(marker, 1)[1].strip().splitlines()[0]
    return json.loads(json_line)


def load_source_texts(account_id: str) -> list:
    """Loads the account's raw ticket/account text so quote_verbatim
    checks can confirm a risk-flag quote genuinely exists in the source
    data, rather than trusting the model's (or the judge's) say-so."""
    project_root = Path(config.TASK2_PROJECT_ROOT).resolve()
    texts = []
    for fname in ("data/tickets.json", "data/accounts.json"):
        fpath = project_root / fname
        if not fpath.exists():
            continue
        try:
            records = json.loads(fpath.read_text())
        except json.JSONDecodeError:
            continue
        if isinstance(records, dict):
            records = records.get("tickets") or records.get("accounts") or [records]
        for rec in records:
            if not isinstance(rec, dict):
                continue
            if rec.get("account_id") != account_id and rec.get("id") != account_id:
                continue
            for key in ("subject", "body", "escalation_notes", "notes"):
                if isinstance(rec.get(key), str):
                    texts.append(rec[key])
    return texts
