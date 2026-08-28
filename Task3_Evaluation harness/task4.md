# Task 4: Production Design Note

## Failure modes

The first production failure mode is an unavailable or misconfigured dependency: the target service, model endpoint, or subprocess may time out, reject a request, or return malformed JSON. The harness detects this through adapter exceptions, timeouts, HTTP status checks, missing output markers, and JSON parsing errors. It records the failure as `_error`; the critical `no_error` check then fails the case instead of allowing partial output to pass. In production, I would add bounded retries with exponential backoff for transient provider errors, circuit breaking, health checks, and a deterministic human-review fallback.

The second failure mode is a plausible but incorrect answer: wrong urgency, irrelevant KB material, invented account details, or a generic executive brief. Deterministic checks detect constrained errors such as invalid enum values, missing sections, missing KB matches, and fabricated quotes. The LLM judge evaluates specificity and faithfulness. Mitigation would include retrieval with document identifiers, structured output validation, confidence thresholds, source citations, and routing low-confidence cases to an operator rather than automatically sending a response.

The third failure mode is nondeterminism or stale data. The same account could produce different briefs after a model update, or a cache could hide a changed ticket. The determinism case runs with cache bypassed and compares structured outputs; timestamps and cache policy should also be logged. In production, I would version prompts and models, attach source-data timestamps, invalidate caches on ticket changes, and monitor drift through scheduled replay evaluations.

## Latency versus quality

The concrete trade-off is the optional LLM-as-judge pass. It improves evaluation of reasoning, specificity, and writing quality, but adds a network round trip and model-generation time to every judged case. The implementation keeps deterministic checks local and supports `--no-judge`, so CI can choose speed when semantic scoring is unnecessary. If latency were the hard constraint, I would run only deterministic checks synchronously, sample a small percentage of cases for asynchronous judging, and use a small local model for periodic quality audits. I would retain critical checks in the request path because a fast unsafe result is worse than a rejected result.

## Data sensitivity

Ticket and account records may contain names, contact details, identifiers, or operational information. The harness should default to local deterministic checks, which do not send data externally. When judging is enabled, the current client sends the serialized source input and output to the selected OpenAI-compatible provider, so deployment must treat that as an explicit data-sharing boundary. Before enabling it for real customer data, I would redact or tokenize PII, remove unnecessary fields, use account-specific pseudonyms, enforce provider retention and processing agreements, and log only hashes and metadata. A local LM Studio model is the preferred option for sensitive environments because the judge traffic can remain inside the controlled network. Secrets remain in environment variables and are never written to reports.

## Scaling

At 10x ticket volume, the first bottlenecks are external model/API throughput, per-case subprocess startup, and sequential execution in `run_eval.py`. Runtime and provider cost grow roughly linearly because each case is evaluated independently; rate limits and temporary files become operational pressure points before the deterministic Python checks do. The current design is therefore appropriate for batch evaluation, not an unbounded online queue.

To scale, I would make execution concurrent with a bounded worker pool, add provider rate-limit backoff, reuse long-lived target processes where isolation permits, and stream results to durable storage instead of retaining all outputs in memory. I would shard cases by task, cache immutable source fixtures, and separate the fast rule gate from the slower judge queue. Monitoring should track throughput, p50/p95 latency, error rate, judge token cost, and critical-failure rate. The quality gate would remain fail-closed for critical checks even while non-critical judge work is sampled or processed asynchronously.