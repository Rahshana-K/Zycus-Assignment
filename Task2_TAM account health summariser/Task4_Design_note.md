# Task 4 · Design Note

## 1. Failure modes

**(a) LLM misjudges severity or skips a real risk despite valid JSON.**
The two-stage design already stops quote *fabrication*, but a syntactically
correct response can still under- or over-rate a candidate — e.g. marking a
genuine renewal-risk note as Low, or leaving a live P1 unselected.

*Detect:* 

Log every raw LLM response next to the chosen `candidate_index`
values; run the eval harness (Task 3) as a regression gate on any prompt or
model change, and periodically spot-check briefs against structural signals
(open P1 count, `health_status`).

*Mitigate:* 

Add a deterministic floor
beneath the LLM's judgment — e.g. "any account with `health_status=Churning`
and an open P1 must always surface with severity ≥ Medium" — so a bad model
call can't silently hide the worst cases.

**(b) Stale cache serves an outdated brief:** 

The cache key hashes
`account_id` + ticket IDs, not ticket *content*. If a cached ticket gets a
new reply or status change, the brief won't reflect it until a new ticket
enters or leaves the 90-day window. 

*Detect:*
compare cache-file mtime
against `max(updated_at)` across the account's tickets before serving.


*Mitigate:* 
fold a hash of each ticket's `updated_at` into the cache key so
any edit invalidates it automatically.

**(c) Upstream data gaps:** 

`DATA_SCHEMA.md` notes some `tickets.json`
`account_id`s have no matching `accounts.json` record. Today this raises a
distinct `AccountNotFoundError` rather than crashing generically (verified
by an adversarial eval case). 

*Detect:* alert on every `AccountNotFoundError`
/ `LLMError`. 

*Mitigate:* a supervisory job could fall back to a
ticket-only brief when the account record is genuinely missing.

## 2. Latency vs. quality

**Trade-off made:** one LLM call per brief, with the *entire* 90-day ticket
window and full candidate list in a single prompt, rather than
per-ticket micro-summaries or a truncated window. This favors coherence —
the model can weave cross-ticket patterns ("3 P1s in 30 days") into one
summary — over speed and token cost, since a large account's prompt grows
with its ticket volume.

**If latency were the hard constraint**, I'd: pre-compress ticket bodies
into short rule-based digests before they enter the prompt; cap risk
candidates sent to the LLM to the top-N by a deterministic priority score
(severity keywords + urgency) instead of every keyword hit; and move
synthesis to a smaller/faster model, since its job is narrow (select from a
pre-vetted list, not open-ended reasoning) — reserving a larger model for
periodic quality audits only.

## 3. Data sensitivity

Ticket bodies and escalation notes can carry PII (names, emails, financial
detail). **LM Studio** keeps everything on-premises — the safe default for
sensitive accounts. **OpenRouter** is a hosted third party, and nothing in
the current code redacts PII before that call — a real gap. A production
version should run a deterministic scrub/pseudonymization pass (regex +
entity list, or lightweight NER) over ticket text before it enters the
prompt, re-hydrating real names only in the final brief rendered inside the
company's own systems. Provider selection should also account for
contractual data-use/zero-retention terms.

## 4. Scaling — 10× ticket volume

The rule-based `risk_detector.py` scales fine (linear regex scan, no LLM).
**What breaks first is the single-prompt LLM call**: some accounts' 90-day
windows would grow past a comfortable context size, inflating latency/cost
and risking truncation-driven quote loss. Second, the one-JSON-file-per-hash
disk cache isn't safe under concurrent multi-process writes at higher
volume and would need a real key-value store (Redis/DynamoDB). Third,
provider rate limits become a real constraint — production needs request
queuing/batching and backoff, not one synchronous call per brief.

## Model choice

Development defaults to an open-source model via LM Studio for cost and
offline reproducibility. That class of model is measurably weaker at
strict JSON-schema adherence and nuanced severity judgment than a frontier
hosted model — precisely the failure mode in 1(a). Since the LLM's role
here is narrow (structured selection, not extraction), pointing
`OPENROUTER_MODEL` at a stronger model is a low-risk, high-value change:
it touches only `.env`, not the deterministic extraction/validation layers.