"""
Deterministic, rule-based checks -- no LLM calls. Each check function
takes the system output (a dict) plus whatever params the test-case JSON
supplies, and returns (passed: bool, score: float 0-1, detail: str).

These exist specifically so anything mechanically verifiable (schema
shape, allowed values, quote provenance, crash/no-crash, run-to-run
determinism) is checked by code, not left to an LLM judge's opinion.
"""
from __future__ import annotations
from typing import Any


def get_field(data: dict, dotted_path: str):
    cur: Any = data
    for part in dotted_path.split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            return None
    return cur


def check_no_error(output: dict, **_) -> tuple:
    if isinstance(output, dict) and "_error" in output:
        return False, 0.0, f"system raised/returned an error: {output['_error']}"
    return True, 1.0, "no error"


def check_expect_error(output: dict, **_) -> tuple:
    """Inverse of check_no_error -- for adversarial cases where failing
    gracefully (rather than crashing OR silently hallucinating) is the
    correct behaviour, e.g. an unknown account_id."""
    if isinstance(output, dict) and "_error" in output:
        return True, 1.0, f"failed gracefully as expected: {output['_error']}"
    return False, 0.0, "expected a graceful error/empty result but got a normal-looking output"


def check_field_in_set(output: dict, field: str, allowed: list, **_) -> tuple:
    val = get_field(output, field)
    ok = val in allowed
    return ok, 1.0 if ok else 0.0, f"{field}={val!r}, allowed={allowed}"


def check_field_equals(output: dict, field: str, expected, **_) -> tuple:
    val = get_field(output, field)
    ok = val == expected
    return ok, 1.0 if ok else 0.0, f"{field}={val!r}, expected={expected!r}"


def check_non_empty_field(output: dict, field: str, min_len: int = 1, **_) -> tuple:
    val = get_field(output, field)
    length = len(val) if isinstance(val, (str, list, dict)) else 0
    ok = length >= min_len
    return ok, 1.0 if ok else 0.0, f"{field} length={length}, required>={min_len}"


def check_kb_match_expected(output: dict, field: str, expect_match: bool, **_) -> tuple:
    val = get_field(output, field) or []
    has_match = len(val) > 0
    ok = has_match == expect_match
    return ok, 1.0 if ok else 0.0, f"{field} has_match={has_match}, expected={expect_match}"


def check_required_sections(output: dict, sections: list, **_) -> tuple:
    missing = [s for s in sections if get_field(output, s) in (None, "", [])]
    ok = not missing
    score = (len(sections) - len(missing)) / len(sections) if sections else 1.0
    return ok, score, (f"missing sections: {missing}" if missing else "all sections present")


def check_quote_verbatim(output: dict, field: str, source_texts: list, **_) -> tuple:
    """Every 'quote' inside output[field] (a list of risk-flag dicts, each
    expected to carry a 'quote' key) must appear verbatim as a substring
    of at least one of the provided source texts (ticket subject/body/
    escalation_notes for that account)."""
    flags = get_field(output, field) or []
    if not flags:
        return True, 1.0, "no risk flags to check"
    joined = "\n".join(source_texts or [])
    bad = []
    for f in flags:
        quote = f.get("quote", "") if isinstance(f, dict) else ""
        if not quote or quote not in joined:
            bad.append(quote)
    ok = not bad
    score = (len(flags) - len(bad)) / len(flags)
    return ok, score, (f"unverifiable quotes: {bad}" if bad else "all quotes verified verbatim")


def check_determinism(output_a: dict, output_b: dict, ignore_fields: list = None, **_) -> tuple:
    ignore_fields = ignore_fields or []

    def strip(d):
        if not isinstance(d, dict):
            return d
        return {k: v for k, v in d.items() if k not in ignore_fields}

    ok = strip(output_a) == strip(output_b)
    return ok, (1.0 if ok else 0.0), ("identical outputs" if ok else "outputs differ between runs")


CHECK_REGISTRY = {
    "no_error": check_no_error,
    "expect_error": check_expect_error,
    "field_in_set": check_field_in_set,
    "field_equals": check_field_equals,
    "non_empty_field": check_non_empty_field,
    "kb_match_expected": check_kb_match_expected,
    "required_sections": check_required_sections,
    "quote_verbatim": check_quote_verbatim,
}
