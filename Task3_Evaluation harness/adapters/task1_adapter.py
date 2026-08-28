"""
Adapter around the Task 1 triage pipeline under test.

Two modes (set TASK1_MODE in .env):
  - "rest"   (default): POSTs to the FastAPI /triage endpoint documented
              in the triage-pipeline README (`uvicorn app.main:app --port
              8000`). Simplest, and avoids any Python import / module-name
              collisions with this harness's own modules.
  - "import": runs `TriagePipeline().run(...)` inside the target
              project's own interpreter via a subprocess, so its `app.*`
              modules never share a process/sys.path with this harness.

If your actual module or function names differ from the README, only the
`runner` snippet in `_run_import` needs to change.
"""
import json
import logging
import subprocess
from pathlib import Path

import requests

import config

logger = logging.getLogger(__name__)


def run_task1(ticket_input: dict) -> dict:
    try:
        logger.info("Task 1 adapter: running in %s mode", config.TASK1_MODE)
        if config.TASK1_MODE == "rest":
            return _run_rest(ticket_input)
        elif config.TASK1_MODE == "import":
            return _run_import(ticket_input)
        else:
            raise ValueError(f"Unknown TASK1_MODE: {config.TASK1_MODE!r}")
    except Exception as e:  # noqa: BLE001
        # Swallow rather than raise: some adversarial test cases *expect*
        # a graceful error (see checks.check_expect_error), so the error
        # needs to reach the scorer as data, not blow up the whole run.
        logger.warning("Task 1 adapter failed: %s", e)
        return {"_error": str(e)}


def _run_rest(ticket_input: dict) -> dict:
    resp = requests.post(f"{config.TASK1_BASE_URL}/triage", json=ticket_input, timeout=200)
    resp.raise_for_status()
    return resp.json()


def _run_import(ticket_input: dict) -> dict:
    project_root = str(Path(config.TASK1_PROJECT_ROOT).resolve())
    runner = f"""
import sys, json
sys.path.insert(0, {project_root!r})
from app.triage import TriagePipeline
pipeline = TriagePipeline()
result = pipeline.run(json.loads(sys.argv[1]))
payload = result.model_dump() if hasattr(result, "model_dump") else result
print("___EVAL_RESULT___")
print(json.dumps(payload, default=str))
"""
    proc = subprocess.run(
        [config.TASK1_PYTHON, "-c", runner, json.dumps(ticket_input)],
        capture_output=True, text=True, cwd=project_root, timeout=120,
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or "task1 import-mode subprocess failed")
    marker = "___EVAL_RESULT___"
    if marker not in proc.stdout:
        raise RuntimeError(f"no result marker in stdout: {proc.stdout!r}")
    json_line = proc.stdout.split(marker, 1)[1].strip().splitlines()[0]
    return json.loads(json_line)
