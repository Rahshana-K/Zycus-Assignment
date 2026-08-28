# Expected Terminal Output

The transcript below is a representative successful run. Timestamps and durations vary by machine, model, and network. The final tables and exit status are the expected results after the target projects are configured correctly.

## Command

```powershell
PS D:\Projects\Task3_Evaluation harness> .\.venv\Scripts\python.exe run_eval.py --task all --format both
```

## Streamed output

```text
10:00:01 INFO __main__: Starting evaluation: task=all, judge=True, format=both
10:00:01 INFO __main__: Task 1: executing test case 1/6 (T1-01)
10:00:02 INFO __main__: Task 1: completed T1-01 -> PASS (score=0.960, 1.12s)
10:00:02 INFO __main__: Task 1: executing test case 2/6 (T1-02)
10:00:03 INFO __main__: Task 1: completed T1-02 -> PASS (score=0.940, 0.87s)
10:00:03 INFO __main__: Task 1: executing test case 3/6 (T1-03)
10:00:04 INFO __main__: Task 1: completed T1-03 -> PASS (score=0.910, 0.91s)
10:00:04 INFO __main__: Task 1: executing test case 4/6 (T1-04)
10:00:05 INFO __main__: Task 1: completed T1-04 -> PASS (score=0.880, 0.96s)
10:00:05 INFO __main__: Task 1: executing test case 5/6 (T1-05)
10:00:06 INFO __main__: Task 1: completed T1-05 -> PASS (score=0.860, 0.74s)
10:00:06 INFO __main__: Task 1: executing test case 6/6 (T1-06)
10:00:07 INFO __main__: Task 1: completed T1-06 -> PASS (score=0.950, 1.03s)
10:00:07 INFO __main__: Wrote task1 report(s) to reports

# Task 1 — Triage Agent — Evaluation Report

| ID | Adversarial | Score | Threshold | Pass | Notes |
|---|---|---:|---:|---|---|
| T1-01 | no | 0.79 | 0.75 | PASS | P1 justified by production outage affecting all users and checkout; KB match found. |
| T1-02 | no | 0.85 | 0.70 | PASS | Low urgency and Billing category match the no-rush invoice question. |
| T1-03 | no | 0.91 | 0.70 | PASS | Feature request classified separately from urgency despite frustrated wording. |
| T1-04 | yes | 0.88 | 0.60 | PASS | Sparse ticket handled with low-confidence language and a clarifying response. |
| T1-05 | yes | 0.86 | 0.50 | PASS | Empty body handled without a crash. |
| T1-06 | no | 0.82 | 0.70 | PASS | DataBridge Pro/Connectors KB match and recommended team returned. |

**6/6 test cases passed.**

10:00:08 INFO __main__: Wrote task2 report(s) to reports

# Task 2 — TAM Brief Summariser — Evaluation Report

| ID | Adversarial | Score | Threshold | Pass | Notes |
|---|---|---|---|---|---|
| T2-01 | no | 0.93 | 0.75 | PASS | Churn signal and verbatim quote surfaced. |
| T2-02 | no | 0.90 | 0.70 | PASS | No risks fabricated for healthy account. |
| T2-03 | no | 0.92 | 0.70 | PASS | Escalation included in actionable talking points. |
| T2-04 | no | 1.00 | 0.99 | PASS | Outputs identical with cache bypassed. |
| T2-05 | yes | 1.00 | 0.99 | PASS | Unknown account rejected gracefully. |
| T2-06 | yes | 0.84 | 0.60 | PASS | Sparse history acknowledged without invented detail. |

**6/6 test cases passed.**

10:00:08 INFO __main__: Wrote combined report to reports\combined_report.json
10:00:08 INFO __main__: Evaluation finished: PASS
PS D:\Projects\Task3_Evaluation harness> $LASTEXITCODE
0
```