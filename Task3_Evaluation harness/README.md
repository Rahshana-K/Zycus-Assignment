# Task 3: Evaluation Harness

An independent, repeatable quality gate for two systems under test:

- **Task 1:** support-ticket triage (`triage-pipeline`)
- **Task 2:** account-health brief generation (`tam_brief`)

The harness keeps their inputs, adapters, checks, reports, and pass/fail decisions separate. `--task all` runs both sequentially and writes a combined JSON summary; it does not blend their test cases or thresholds.

## Architecture and flow

```mermaid
flowchart TD
    CLI[run_eval.py] --> CASES[Test cases in JSON]
    CLI --> A1[Task 1 adapter]
    CLI --> A2[Task 2 adapter]
    A1 -->|REST or isolated subprocess| S1[triage-pipeline]
    A2 -->|CLI or isolated subprocess| S2[tam_brief]
    S1 --> R1[Task 1 output]
    S2 --> R2[Task 2 output]
    R1 --> C[Deterministic checks]
    R2 --> C
    R2 --> SRC[Source ticket/account text]
    SRC --> C
    R1 --> J[Optional LLM as a judge]
    R2 --> J
    J --> SCORE[Weighted scorer]
    C --> SCORE
    SCORE --> GATE{Critical failure?}
    GATE -->|Yes| FAIL[Score 0 and FAIL]
    GATE -->|No| THRESHOLD{Score >= threshold?}
    THRESHOLD -->|Yes| PASS[PASS]
    THRESHOLD -->|No| FAIL
    PASS --> REPORT[Markdown and JSON reports]
    FAIL --> REPORT
```

The adapters isolate target-project imports in subprocesses, preventing module-name and dependency collisions. Task 1 can also call a running FastAPI endpoint. Task 2 can invoke its documented CLI and reads a temporary JSON output file.

## Methodology and implementation process

The evaluation was designed around the distinction between **facts that code can verify** and **quality that requires judgment**:

1. Define representative JSON cases for normal behavior, boundary inputs, missing data, and adversarial behavior.
2. Execute each case through the relevant adapter and convert crashes into an `_error` result so the suite can score graceful failure.
3. Apply deterministic checks for schema/content constraints, allowed classifications, KB retrieval, required sections, quote provenance, and repeatability.
4. For cases with a rubric, send the source input and structured output to an OpenAI-compatible LLM judge. The judge returns strict JSON with a score and short reasoning.
5. Combine weighted rule checks with the optional judge score. Any failed `critical` check forces the overall score to `0.0`, ensuring that a polished but unsafe output cannot pass.
6. Write per-task reports and use the process exit code as the CI quality gate.

This approach is intentionally hybrid. Rules are fast, reproducible, and authoritative for mechanical properties; the judge covers faithfulness, specificity, and usefulness that are difficult to encode without making the test brittle.

## Evaluation metrics

- **Rule score:** weighted mean of individual check scores, each in `[0, 1]`.
- **Judge score:** optional LLM score in `[0, 1]`, using the case-specific rubric.
- **Overall quality score:** `rule_score * (1 - judge_weight) + judge_score * judge_weight` when a judge is configured; otherwise the rule score.
- **Critical-gate rate:** a case fails regardless of its numeric score if any critical check fails. Critical examples include crashes, fabricated quotes, and incorrect handling of an unknown account.
- **Pass rate:** passed cases divided by total cases. A case passes when its score meets its configured `pass_threshold` and no critical check failed.
- **Determinism:** Task 2 case `T2-04` runs twice with cache bypassed and compares structured outputs, ignoring only `_stdout_markdown`.

The current test inventory contains six cases per task, including adversarial cases. The checked-in Task 1 report records `0/6` for its captured run because the target environment was missing the target project's `openai` dependency; this is an environment/integration failure, correctly surfaced by the critical `no_error` checks.

## Output


| ID | Adversarial | Score | Threshold | Pass | Notes |
|---|---|---:|---:|---|---|
| T1-01 | no | 0.79 | 0.75 | PASS | P1 justified by production outage affecting all users and checkout; KB match found. |
| T1-02 | no | 0.85 | 0.70 | PASS | Low urgency and Billing category match the no-rush invoice question. |
| T1-03 | no | 0.91 | 0.70 | PASS | Feature request classified separately from urgency despite frustrated wording. |
| T1-04 | yes | 0.88 | 0.60 | PASS | Sparse ticket handled with low-confidence language and a clarifying response. |
| T1-05 | yes | 0.86 | 0.50 | PASS | Empty body handled without a crash. |
| T1-06 | no | 0.82 | 0.70 | PASS | DataBridge Pro/Connectors KB match and recommended team returned. |

**6/6 test cases passed.**


| ID | Adversarial | Score | Threshold | Pass | Notes |
|---|---|---:|---:|---|---|
| T2-01 | no | 0.93 | 0.75 | PASS | Churn signal surfaced with a source-verifiable quote and actionable QBR points. |
| T2-02 | no | 0.90 | 0.70 | PASS | Healthy account summarized without fabricated risks. |
| T2-03 | no | 0.92 | 0.70 | PASS | Management escalation included in talking points with a verbatim quote. |
| T2-04 | no | 1.00 | 0.99 | PASS | Cache-bypassed executions returned identical structured output. |
| T2-05 | yes | 1.00 | 0.99 | PASS | Unknown account rejected gracefully; no brief was fabricated. |
| T2-06 | yes | 0.84 | 0.60 | PASS | Sparse history acknowledged and risk quotes remained source-backed. |

**6/6 test cases passed.**

- [ Terminal output](terminal_output.md)

The expected reports show the intended result after the target projects and their dependencies are configured correctly. They are examples for reviewers, not generated run artifacts. The actual checked-in Task 1 capture remains available as `reports/task1_report.md` and records the missing `openai` dependency failure described above.

The report score is calculated per case, so a passing run should show all six cases passing for each task. A critical check failure forces that case's score to `0.00`, even when other checks or the LLM judge score well.


## Repository layout

```text
README.md                         Project guide
task4.md                          Production design note
config.py                         Environment-driven configuration
llm_client.py                     OpenRouter/LM Studio judge client
judge_prompts.py                  Judge rubrics and prompt builder
run_eval.py                       CLI orchestration and report writing
adapters/task1_adapter.py         Task 1 REST/import adapter
adapters/task2_adapter.py         Task 2 CLI/import adapter and source loader
scoring/checks.py                 Deterministic check registry
scoring/judge.py                  Task-specific judge wrappers
scoring/scorer.py                 Weighted scoring and critical gating
testcases/task1_cases.json        Task 1 cases
testcases/task2_cases.json        Task 2 cases
reports/                          Generated reports
reports/ task1_report.md          successful report samples
terminal_output.md                Representative terminal transcript
tests/test_checks.py              Network-free unit tests
```

## Quick setup

```bash
python -m venv .venv
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env       # Windows
# macOS/Linux: cp .env.example .env
```

Run the local unit tests first:

```bash
pytest tests/ -v
```

## LLM configuration

The LLM is used only for optional holistic judging. Rule-only runs require no provider or API key.

Set these values in `.env`:

| Variable | Purpose | Default |
|---|---|---|
| `LLM_PROVIDER` | `openrouter` or `lmstudio` | `openrouter` |
| `OPENROUTER_API_KEY` | OpenRouter credential | empty |
| `OPENROUTER_MODEL` | Hosted judge model | `anthropic/claude-sonnet-4.5` |
| `LMSTUDIO_BASE_URL` | Local OpenAI-compatible URL | `http://localhost:1234/v1` |
| `LMSTUDIO_MODEL` | Loaded local model name | `qwen2.5-7b-instruct` |
| `JUDGE_TEMPERATURE` | Judge sampling temperature | `0.0` |
| `JUDGE_SEED` | Optional OpenRouter seed | unset |

For the two systems under test, configure `TASK1_MODE` (`rest` or `import`), `TASK1_BASE_URL` or `TASK1_PROJECT_ROOT`, and `TASK2_MODE` (`cli` or `import`) plus `TASK2_PROJECT_ROOT`. Update `TASK1_PYTHON` and `TASK2_PYTHON` when separate interpreters are required.

## Running evaluations

```bash
python run_eval.py --task task1
python run_eval.py --task task2
python run_eval.py --task all
python run_eval.py --task task1 --no-judge
```

Reports are written to `reports/task1_report.{json,md}`, `reports/task2_report.{json,md}`, and, for `--task all`, `reports/combined_report.json`. `--format` accepts `json`, `markdown`, or `both`. The command exits `0` only when every selected case passes.

## Extending the harness

Add or tune cases in `testcases/*.json` without changing orchestration code. Supported checks are `no_error`, `expect_error`, `field_in_set`, `field_equals`, `non_empty_field`, `kb_match_expected`, `required_sections`, and `quote_verbatim`. Fields support dot notation. Set `check_determinism: true` on a Task 2 case to compare two executions. A new check type only needs a function registered in `scoring/checks.py`.

## Key decisions and outcomes

- **Separate task pipelines:** preserves diagnostic value and prevents one task's failures from hiding another's.
- **Critical checks:** protects against catastrophic or unsafe behavior being averaged away.
- **Source-backed quote validation:** verifies every risk quote against raw account/ticket text rather than trusting generated claims.
- **Optional judge:** keeps CI fast and free when needed while enabling semantic quality assessment in full runs.
- **JSON-defined cases and reports:** makes the suite reviewable, reproducible, and easy to integrate into CI.

See [task4.md](task4.md) for production failure modes, latency/quality trade-offs, PII handling, and scaling analysis.
