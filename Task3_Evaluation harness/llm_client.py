"""
Minimal OpenAI-compatible chat client used only for LLM-as-judge scoring.
Supports the same two providers as your triage-pipeline / tam_brief
projects (OpenRouter hosted, or a local LM Studio server), via the same
env-var provider switch.
"""
import json
import logging
import re
import time

import requests

import config

logger = logging.getLogger(__name__)


class LLMClient:
    def __init__(self):
        if config.LLM_PROVIDER == "openrouter":
            if not config.OPENROUTER_API_KEY:
                raise RuntimeError("OPENROUTER_API_KEY is not set in .env")
            self.base_url = "https://openrouter.ai/api/v1"
            self.model = config.OPENROUTER_MODEL
            self.headers = {
                "Authorization": f"Bearer {config.OPENROUTER_API_KEY}",
                "Content-Type": "application/json",
            }
        elif config.LLM_PROVIDER == "lmstudio":
            self.base_url = config.LMSTUDIO_BASE_URL.rstrip("/")
            self.model = config.LMSTUDIO_MODEL
            self.headers = {"Content-Type": "application/json"}
        else:
            raise ValueError(f"Unknown LLM_PROVIDER: {config.LLM_PROVIDER!r}")

    def chat_json(self, system_prompt: str, user_prompt: str, retries: int = 1) -> dict:
        """Call the model and parse a strict-JSON response.

        Tries with response_format=json_object (+ seed, on OpenRouter)
        first since that's most deterministic; falls back to a plain
        completion if the server rejects those fields (some local
        LM Studio models/servers don't support them).
        """
        base_payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": config.JUDGE_TEMPERATURE,
        }

        strict_payload = dict(base_payload, response_format={"type": "json_object"})
        if config.LLM_PROVIDER == "openrouter" and config.JUDGE_SEED is not None:
            strict_payload["seed"] = config.JUDGE_SEED

        last_err = None
        for payload_index, payload in enumerate((strict_payload, base_payload), 1):
            for attempt in range(1, retries + 2):
                started = time.perf_counter()
                logger.info("LLM judge request: provider=%s model=%s payload=%d attempt=%d",
                            config.LLM_PROVIDER, self.model, payload_index, attempt)
                try:
                    resp = requests.post(
                        f"{self.base_url}/chat/completions",
                        headers=self.headers,
                        json=payload,
                        timeout=90,
                    )
                    resp.raise_for_status()
                    content = resp.json()["choices"][0]["message"]["content"]
                    result = _safe_json_parse(content)
                    logger.info("LLM judge response received in %.2fs", time.perf_counter() - started)
                    return result
                except Exception as e:  # noqa: BLE001
                    last_err = e
                    logger.warning("LLM judge request failed in %.2fs: %s",
                                   time.perf_counter() - started, e)
                    continue
        raise RuntimeError(f"LLM judge call failed after retries: {last_err}")


def _safe_json_parse(content: str) -> dict:
    cleaned = content.strip()
    cleaned = re.sub(r"^```(json)?", "", cleaned).strip()
    cleaned = re.sub(r"```$", "", cleaned).strip()
    return json.loads(cleaned)
