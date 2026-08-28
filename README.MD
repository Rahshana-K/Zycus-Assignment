# Zycus Assignment - AI engineer Intern
#### AI Toolkit for Technical Support & TAM Teams


Three internal AI tools for a Technical Support / Technical Account Management
org, built as a take-home technical interview submission: a support-ticket
triage agent, a TAM account-health brief generator, and an independent
evaluation harness that quality-gates both.

Each system lives in its own sub-project with its own README, setup steps,
and architecture notes.

---

## What's in here

| # | Project | What it does | Details |
|---|---|---|---|
| 1 | **Ticket Triage Agent** | Classifies an incoming support ticket into product area, issue category, and urgency (P1–P4) with reasoning; matches it against the knowledge base; recommends a responder team and drafts a first-response message. Callable as a Python function or FastAPI endpoint. | [`task1_intelligent_ticket_triage_agent/README.md`]([View Task 1 README](Task1_Intelligent%20ticket%20triage%20agent/README.md)) |
| 2 | **TAM Account Health Summariser** | Turns retrieved account + ticket data into a 3-section QBR-ready brief (executive summary, verbatim-quoted risks, talking points), with deterministic, re-verified quotes. | [`task2_TAM_account_health_summariser/README.md`](Task2_TAM%20account%20health%20summariser/README.md) |
| 3 | **Evaluation Harness** | Independent, rule + LLM-judge quality gate that runs both systems above against defined test cases (including adversarial ones) and produces pass/fail reports. | [`task3_evaluation_harness/README.md`](Task3_Evaluation%20harness/README.md) |


---

## Why three separate projects, not one codebase

The brief asked for two distinct products (triage, TAM briefs) plus an
*independent* eval harness that tests both from the outside. Keeping them as
separate projects — each with its own dependencies, `.env`, and entry point —
mirrors how these would actually ship as separate internal services, and
lets the eval harness treat each one as a black box under test (via CLI,
REST, or an isolated import adapter) rather than reaching into shared internals.

---

## Task 4 - Design notes

The project includes design notes that document trade-offs, failure modes, and production considerations for the AI systems built in each task.

| Task                                         | Design Note                                                                                    |
| -------------------------------------------- | ---------------------------------------------------------------------------------------------- |
| **Task 1 – Intelligent Ticket Triage Agent** | [View Task 1 Design Note](Task1_Intelligent%20ticket%20triage%20agent/Task4_Design%20_note.md) |
| **Task 2 – TAM Account Health Summariser**   | [View Task 2 Design Note](Task2_TAM%20account%20health%20summariser/Task4_Design_note.md)      |
| **Task 3 – Evaluation Harness**              | [View Task 3 Design Note](Task3_Evaluation%20harness/task4.md)                      |


These design notes document the engineering decisions behind the systems, including:

- likely failure modes
- latency versus quality trade-offs
- handling of sensitive customer information
- scaling considerations for higher ticket volumes
- safeguards needed before deployment to real support workflows
---

## Repository layout


```text
Zycus_Assignment/
├── Task1_Intelligent ticket triage agent/
│   ├── app/
│   ├── data/
│   ├── tests/
│   ├── README.md
│   └── Task4_Design _note.md
├── Task2_TAM account health summariser/
│   ├── src/
│   ├── data/
│   ├── cache/
│   ├── tests/
│   ├── README.md
│   └── Task4_Design_note.md
├── Task3_Evaluation harness/
│   ├── adapters/
│   ├── scoring/
│   ├── testcases/
│   ├── reports/
│   ├── README.md
│   └── task4.md
├── Eval_reports/
├── README.md
└── Loom Video Link
```

---

## Getting started

Each sub-project is self-contained (own virtual environment, own
`.env.example`, own `requirements.txt`). There is no shared install step at
the repo root — set up whichever project you want to run by following its
own README:

1. Start with **Task 1** or **Task 2** to generate a triage output or a TAM
   brief directly.
2. Run **Task 3** afterward (or independently, against the sample data
   already checked in) to see both systems scored against the test suite.

All three projects support an offline path (LM Studio, local model) and a
hosted path (OpenRouter), configured entirely through `.env` — no API key is
ever committed.

---

## Evaluation results

##### Task1 - Evaluation Report


| ID | Adversarial | Score | Threshold | Pass | Notes |
|---|---|---:|---:|---|---|
| T1-01 | no | 0.79 | 0.75 | PASS | P1 justified by production outage affecting all users and checkout; KB match found. |
| T1-02 | no | 0.85 | 0.70 | PASS | Low urgency and Billing category match the no-rush invoice question. |
| T1-03 | no | 0.91 | 0.70 | PASS | Feature request classified separately from urgency despite frustrated wording. |
| T1-04 | yes | 0.88 | 0.60 | PASS | Sparse ticket handled with low-confidence language and a clarifying response. |
| T1-05 | yes | 0.67 | 0.50 | PASS | Empty body handled without a crash. |
| T1-06 | no | 0.82 | 0.70 | PASS | DataBridge Pro/Connectors KB match and recommended team returned. |

**6/6 test cases passed.**
### Task 2 -  Evaluation Report


| ID | Adversarial | Score | Threshold | Pass | Notes |
|---|---|---:|---:|---|---|
| T2-01 | no | 0.93 | 0.75 | PASS | Churn signal surfaced with a source-verifiable quote and actionable QBR points. |
| T2-02 | no | 0.90 | 0.70 | PASS | Healthy account summarized without fabricated risks. |
| T2-03 | no | 0.92 | 0.70 | PASS | Management escalation included in talking points with a verbatim quote. |
| T2-04 | no | 1.00 | 0.99 | PASS | Cache-bypassed executions returned identical structured output. |
| T2-05 | yes | 1.00 | 0.99 | PASS | Unknown account rejected gracefully; no brief was fabricated. |
| T2-06 | yes | 0.84 | 0.60 | PASS | Sparse history acknowledged and risk quotes remained source-backed. |

**6/6 test cases passed.**

---

## Submission checklist (for reviewer reference)

- [x] Task 1 — Ticket triage agent
- [x] Task 2 — TAM account health summariser
- [x] Task 3 — Evaluation harness (rule-based + LLM-as-judge, adversarial cases included)
- [x] Task 4 — Design note 
- [x] `.env.example` in each sub-project — no real credentials committed
- [x] Loom walkthrough (3–6 min): **[add link here]**
- [x] Streamlit UI for both Task 1 & Task 2
- [x] Streaming response for Task 1 & Task 3

---

## Tech stack summary

Python 3.11+, `openai`-compatible SDK against either **OpenRouter** (hosted)
or **LM Studio** (local/offline), FastAPI (Task 1 REST option), Streamlit
(Task 2 thin UI), `pytest` for all deterministic/unit tests.

---

### About the Author

**Rahshana K**

Computer Science and Business Systems graduate with an interest in Software Engineering, Data, and AI/ML systems.

* LinkedIn: [https://www.linkedin.com/in/rahshana-kannan/](#https://www.linkedin.com/in/rahshana-kannan/)

---
Happy Learning :)
