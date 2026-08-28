"""Unit tests for scoring/checks.py -- pure functions, no network/API key
needed. Run with: pytest tests/test_checks.py -v
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scoring.checks import (
    check_no_error, check_expect_error, check_field_in_set,
    check_non_empty_field, check_quote_verbatim, check_determinism,
)


def test_no_error_passes_on_clean_output():
    passed, score, _ = check_no_error({"urgency": "P1"})
    assert passed and score == 1.0


def test_no_error_fails_on_error_output():
    passed, score, _ = check_no_error({"_error": "boom"})
    assert not passed and score == 0.0


def test_expect_error_inverts_no_error():
    passed, _, _ = check_expect_error({"_error": "expected failure"})
    assert passed
    passed, _, _ = check_expect_error({"urgency": "P1"})
    assert not passed


def test_field_in_set():
    passed, score, _ = check_field_in_set({"urgency": "P1"}, field="urgency", allowed=["P1", "P2"])
    assert passed and score == 1.0
    passed, score, _ = check_field_in_set({"urgency": "P4"}, field="urgency", allowed=["P1", "P2"])
    assert not passed and score == 0.0


def test_non_empty_field():
    passed, _, _ = check_non_empty_field({"draft_response": "Hello, thanks for reaching out."},
                                          field="draft_response", min_len=5)
    assert passed
    passed, _, _ = check_non_empty_field({"draft_response": ""}, field="draft_response", min_len=5)
    assert not passed


def test_quote_verbatim_accepts_real_substring():
    output = {"risks": [{"quote": "we are considering switching providers"}]}
    passed, score, _ = check_quote_verbatim(
        output, field="risks",
        source_texts=["Ticket body: we are considering switching providers next quarter."],
    )
    assert passed and score == 1.0


def test_quote_verbatim_rejects_fabricated_quote():
    output = {"risks": [{"quote": "this exact phrase does not exist anywhere"}]}
    passed, score, _ = check_quote_verbatim(
        output, field="risks", source_texts=["completely unrelated ticket text"],
    )
    assert not passed and score == 0.0


def test_determinism_detects_drift():
    a = {"executive_summary": "same"}
    b = {"executive_summary": "same"}
    passed, _, _ = check_determinism(a, b)
    assert passed
    c = {"executive_summary": "different"}
    passed, _, _ = check_determinism(a, c)
    assert not passed
