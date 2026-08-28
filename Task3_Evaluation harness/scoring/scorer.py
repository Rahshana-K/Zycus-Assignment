"""
Combines rule-based checks + an optional LLM-judge score into one
TestCaseResult per test case.

A test case fails outright (quality_score forced to 0.0, passed=False) if
any check marked "critical": true fails -- e.g. the system crashed, or a
risk-flag quote couldn't be verified against source data. This is what
makes the harness a "quality gate" rather than just an averaged score:
some failures should never be washed out by a good judge score elsewhere.
"""
from __future__ import annotations
from dataclasses import dataclass, field
import logging

from scoring.checks import CHECK_REGISTRY

logger = logging.getLogger(__name__)


@dataclass
class CheckResult:
    type: str
    passed: bool
    score: float
    detail: str
    critical: bool
    weight: float


@dataclass
class TestCaseResult:
    id: str
    description: str
    adversarial: bool
    passed: bool
    quality_score: float
    pass_threshold: float
    check_results: list = field(default_factory=list)
    judge_score: float = None
    judge_reasoning: str = None
    error: str = None


def run_checks(case: dict, output: dict, extra_ctx: dict = None) -> list:
    extra_ctx = extra_ctx or {}
    results = []
    for spec in case.get("checks", []):
        check_type = spec["type"]
        fn = CHECK_REGISTRY.get(check_type)
        if fn is None:
            results.append(CheckResult(check_type, False, 0.0, f"unknown check type {check_type!r}",
                                        spec.get("critical", False), spec.get("weight", 1.0)))
            continue
        params = {k: v for k, v in spec.items() if k not in ("type", "critical", "weight")}
        try:
            passed, score, detail = fn(output, **params, **extra_ctx)
        except Exception as e:  # noqa: BLE001
            passed, score, detail = False, 0.0, f"check raised {e!r}"
        results.append(CheckResult(check_type, passed, score, detail,
                                    spec.get("critical", False), spec.get("weight", 1.0)))
        logger.debug("Check %s: passed=%s score=%.3f", check_type, passed, score)
    return results


def combine(case: dict, check_results: list, judge_score, judge_reasoning) -> TestCaseResult:
    pass_threshold = case.get("pass_threshold", 0.7)

    any_critical_failed = any((not c.passed) and c.critical for c in check_results)

    total_weight = sum(c.weight for c in check_results)
    rule_score = (sum(c.score * c.weight for c in check_results) / total_weight) if total_weight else 1.0

    judge_cfg = case.get("judge") or {}
    judge_weight = judge_cfg.get("weight", 0.0) if judge_score is not None else 0.0
    rule_weight = 1.0 if judge_weight == 0 else max(0.0, 1.0 - judge_weight)

    overall = rule_score * rule_weight + (judge_score * judge_weight if judge_score is not None else 0.0)

    if any_critical_failed:
        overall = 0.0

    passed = (overall >= pass_threshold) and not any_critical_failed

    return TestCaseResult(
        id=case["id"],
        description=case.get("description", ""),
        adversarial=case.get("adversarial", False),
        passed=passed,
        quality_score=round(overall, 3),
        pass_threshold=pass_threshold,
        check_results=check_results,
        judge_score=judge_score,
        judge_reasoning=judge_reasoning,
    )
