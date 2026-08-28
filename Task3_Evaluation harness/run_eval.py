"""
CLI entry point for the Task 3 evaluation harness.

Usage:
    python run_eval.py --task task1
    python run_eval.py --task task2
    python run_eval.py --task all --format both
    python run_eval.py --task task1 --no-judge   # rule-based checks only, no API calls

Each task is evaluated completely independently: separate test-case file,
separate adapter, separate report. `--task all` just runs both back to
back and additionally writes a combined_report.json -- it never mixes
their scoring or thresholds.

Exit code is 1 if any test case failed (useful as a CI quality gate),
0 if everything passed.
"""
import argparse
import json
import logging
import sys
import time
from pathlib import Path

import config
from adapters.task1_adapter import run_task1
from adapters.task2_adapter import run_task2, load_source_texts
from scoring.scorer import run_checks, combine, CheckResult
from scoring.checks import check_determinism
from scoring.judge import judge_task1, judge_task2

logger = logging.getLogger(__name__)


def load_cases(path: Path) -> list:
    cases = json.loads(path.read_text())
    logger.info("Loaded %d test cases from %s", len(cases), path)
    return cases


def eval_task1(cases_path: Path, use_judge: bool) -> list:
    cases = load_cases(cases_path)
    results = []
    for index, case in enumerate(cases, 1):
        started = time.perf_counter()
        logger.info("Task 1: executing test case %d/%d (%s)", index, len(cases), case["id"])
        output = run_task1(case["input"])
        logger.info("Task 1: adapter completed for %s%s", case["id"],
                    " with an error" if "_error" in output else "")
        check_results = run_checks(case, output)
        logger.info("Task 1: rule checks completed for %s", case["id"])

        judge_score = judge_reasoning = None
        if use_judge and case.get("judge") and "_error" not in output:
            logger.info("Task 1: starting LLM evaluation for %s", case["id"])
            judge_score, judge_reasoning = judge_task1(case["judge"]["rubric"], case["input"], output)
            logger.info("Task 1: LLM evaluation completed for %s (score=%.3f)",
                        case["id"], judge_score)

        result = combine(case, check_results, judge_score, judge_reasoning)
        result.error = output.get("_error")
        results.append(result)
        logger.info("Task 1: completed %s -> %s (score=%.3f, %.2fs)",
                    case["id"], "PASS" if result.passed else "FAIL",
                    result.quality_score, time.perf_counter() - started)
    return results


def eval_task2(cases_path: Path, use_judge: bool) -> list:
    cases = load_cases(cases_path)
    results = []
    for index, case in enumerate(cases, 1):
        started = time.perf_counter()
        logger.info("Task 2: executing test case %d/%d (%s)", index, len(cases), case["id"])
        account_id = case["account_id"]
        no_cache = case.get("no_cache", False)
        output = run_task2(account_id, no_cache=no_cache)
        logger.info("Task 2: adapter completed for %s%s", case["id"],
                    " with an error" if "_error" in output else "")

        extra_ctx = {}
        needs_quotes = any(c["type"] == "quote_verbatim" for c in case.get("checks", []))
        if needs_quotes and "_error" not in output:
            extra_ctx["source_texts"] = load_source_texts(account_id)

        check_results = run_checks(case, output, extra_ctx)
        logger.info("Task 2: rule checks completed for %s", case["id"])

        if case.get("check_determinism") and "_error" not in output:
            logger.info("Task 2: running determinism check for %s", case["id"])
            output_b = run_task2(account_id, no_cache=no_cache)
            passed, score, detail = check_determinism(output, output_b, ignore_fields=["_stdout_markdown"])
            check_results.append(CheckResult("determinism", passed, score, detail, True, 1.0))
            logger.info("Task 2: determinism check completed for %s (passed=%s)",
                        case["id"], passed)

        judge_score = judge_reasoning = None
        if use_judge and case.get("judge") and "_error" not in output:
            logger.info("Task 2: starting LLM evaluation for %s", case["id"])
            judge_score, judge_reasoning = judge_task2(case["judge"]["rubric"], {"account_id": account_id}, output)
            logger.info("Task 2: LLM evaluation completed for %s (score=%.3f)",
                        case["id"], judge_score)

        result = combine(case, check_results, judge_score, judge_reasoning)
        result.error = output.get("_error")
        results.append(result)
        logger.info("Task 2: completed %s -> %s (score=%.3f, %.2fs)",
                    case["id"], "PASS" if result.passed else "FAIL",
                    result.quality_score, time.perf_counter() - started)
    return results


def to_markdown(task_name: str, results: list) -> str:
    lines = [f"# {task_name} — Evaluation Report", "",
             "| ID | Adversarial | Score | Threshold | Pass | Notes |",
             "|---|---|---|---|---|---|"]
    for r in results:
        note = r.error or (r.judge_reasoning or "")
        note = note.replace("|", "/").replace("\n", " ")[:120]
        lines.append(f"| {r.id} | {'yes' if r.adversarial else 'no'} | {r.quality_score:.2f} | "
                      f"{r.pass_threshold:.2f} | {'PASS' if r.passed else 'FAIL'} | {note} |")
    n_pass = sum(r.passed for r in results)
    lines += ["", f"**{n_pass}/{len(results)} test cases passed.**"]
    return "\n".join(lines)


def to_json(task_name: str, results: list) -> dict:
    return {
        "task": task_name,
        "total": len(results),
        "passed": sum(r.passed for r in results),
        "failed": sum(not r.passed for r in results),
        "cases": [
            {
                "id": r.id,
                "description": r.description,
                "adversarial": r.adversarial,
                "passed": r.passed,
                "quality_score": r.quality_score,
                "pass_threshold": r.pass_threshold,
                "judge_score": r.judge_score,
                "judge_reasoning": r.judge_reasoning,
                "error": r.error,
                "checks": [
                    {"type": c.type, "passed": c.passed, "score": c.score,
                     "critical": c.critical, "detail": c.detail}
                    for c in r.check_results
                ],
            }
            for r in results
        ],
    }


def write_reports(task_name: str, results: list, fmt: str, out_dir: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    if fmt in ("json", "both"):
        (out_dir / f"{task_name}_report.json").write_text(json.dumps(to_json(task_name, results), indent=2))
    if fmt in ("markdown", "both"):
        (out_dir / f"{task_name}_report.md").write_text(to_markdown(task_name, results))
    logger.info("Wrote %s report(s) to %s", task_name, out_dir)


def main():
    parser = argparse.ArgumentParser(description="Task 3 evaluation harness")
    parser.add_argument("--task", choices=["task1", "task2", "all"], required=True)
    parser.add_argument("--format", choices=["json", "markdown", "both"], default="both")
    parser.add_argument("--no-judge", action="store_true", help="skip LLM-as-judge calls, rule-based checks only")
    parser.add_argument("--log-level", choices=["DEBUG", "INFO", "WARNING", "ERROR"],
                        default="INFO", help="verbosity for intermediate execution traces")
    parser.add_argument("--testcases-dir", default=str(config.TESTCASES_DIR))
    parser.add_argument("--out-dir", default=str(config.REPORTS_DIR))
    args = parser.parse_args()
    logging.basicConfig(level=getattr(logging, args.log_level),
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
                        datefmt="%H:%M:%S")

    testcases_dir = Path(args.testcases_dir)
    out_dir = Path(args.out_dir)
    use_judge = not args.no_judge
    logger.info("Starting evaluation: task=%s, judge=%s, format=%s", args.task, use_judge, args.format)

    any_failure = False
    all_results = {}

    if args.task in ("task1", "all"):
        results = eval_task1(testcases_dir / "task1_cases.json", use_judge)
        write_reports("task1", results, args.format, out_dir)
        print(to_markdown("Task 1 — Triage Agent", results))
        all_results["task1"] = results
        any_failure |= any(not r.passed for r in results)

    if args.task in ("task2", "all"):
        results = eval_task2(testcases_dir / "task2_cases.json", use_judge)
        write_reports("task2", results, args.format, out_dir)
        print()
        print(to_markdown("Task 2 — TAM Brief Summariser", results))
        all_results["task2"] = results
        any_failure |= any(not r.passed for r in results)

    if args.task == "all":
        combined = {name: to_json(name, res) for name, res in all_results.items()}
        (out_dir / "combined_report.json").write_text(json.dumps(combined, indent=2))
        logger.info("Wrote combined report to %s", out_dir / "combined_report.json")

    logger.info("Evaluation finished: %s", "FAIL" if any_failure else "PASS")
    sys.exit(1 if any_failure else 0)


if __name__ == "__main__":
    main()
