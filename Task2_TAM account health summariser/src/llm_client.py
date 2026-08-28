"""
Thin wrapper over the OpenAI-compatible chat completions API. Both
OpenRouter and LM Studio expose OpenAI-compatible /v1/chat/completions
endpoints, so a single client class handles both — only base_url,
api_key, and model differ.
"""
import json
from openai import OpenAI

import config


class LLMError(RuntimeError):
    pass


def _build_client() -> tuple[OpenAI, str]:
    """Returns (client, model_name) for whichever provider is configured."""
    if config.LLM_PROVIDER == "openrouter":
        if not config.OPENROUTER_API_KEY:
            raise LLMError(
                "LLM_PROVIDER=openrouter but OPENROUTER_API_KEY is not set. "
                "Add it to your .env file."
            )
        client = OpenAI(
            base_url=config.OPENROUTER_BASE_URL,
            api_key=config.OPENROUTER_API_KEY,
        )
        return client, config.OPENROUTER_MODEL

    if config.LLM_PROVIDER == "lmstudio":
        if not config.LM_STUDIO_MODEL:
            raise LLMError(
                "LLM_PROVIDER=lmstudio but LM_STUDIO_MODEL is not set. "
                "Set it to the model identifier shown in LM Studio's server tab."
            )
        # LM Studio's local server does not check the API key value.
        client = OpenAI(base_url=config.LM_STUDIO_BASE_URL, api_key="lm-studio")
        return client, config.LM_STUDIO_MODEL

    raise LLMError(f"Unknown LLM_PROVIDER: {config.LLM_PROVIDER!r}")


def call_llm_json(system_prompt: str, user_prompt: str) -> dict:
    """Calls the configured provider with deterministic settings and returns
    the parsed JSON object. Raises LLMError on any failure (network, bad
    JSON, wrong schema shape at the top level)."""
    client, model = _build_client()

    try:
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=config.LLM_TEMPERATURE,
            top_p=config.LLM_TOP_P if config.LLM_TOP_P > 0 else None,
            seed=config.LLM_SEED,
            response_format={"type": "json_object"},
        )
    except Exception as exc:  # noqa: BLE001 — surface any provider error uniformly
        raise LLMError(f"LLM request failed ({config.LLM_PROVIDER}, model={model}): {exc}") from exc

    if not response.choices:
        raise LLMError("LLM response had no choices.")

    raw_text = response.choices[0].message.content or ""
    raw_text = raw_text.strip()
    # Some local models wrap JSON in ```json fences even when asked not to.
    if raw_text.startswith("```"):
        raw_text = raw_text.strip("`")
        if raw_text.lower().startswith("json"):
            raw_text = raw_text[4:]
        raw_text = raw_text.strip()

    try:
        parsed = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise LLMError(f"LLM did not return valid JSON: {exc}\nRaw output:\n{raw_text}") from exc

    for required_key in ("executive_summary", "risk_flags", "talking_points"):
        if required_key not in parsed:
            raise LLMError(f"LLM JSON missing required key {required_key!r}: {parsed}")

    return parsed
