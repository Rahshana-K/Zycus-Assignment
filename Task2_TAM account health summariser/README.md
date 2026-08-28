# Task 2- TAM Account Health Summariser

A deterministic, LLM-assisted tool that turns `accounts.json` + `tickets.json`
into a 3-section QBR-ready brief for a Technical Account Manager(TAM): an
executive summary, verifiably-quoted open risks, and recommended talking
points — in seconds instead of the 30+ minutes TAMs currently spend
piecing this together by hand.

> See also: [`TASK4_DESIGN_NOTE.md`](./TASK4_DESIGN_NOTE.md) for failure
> modes, the latency/quality trade-off, data sensitivity, and scaling.

---

## 1. Approach

The brief has to satisfy two requirements that are normally in tension:

- **"Justify each flag with a direct quote from the ticket."** LLMs
  routinely paraphrase, trim, or invent quotes even when explicitly told
  not to.
- **"Output must be deterministic for the same input."** LLMs are not
  fully deterministic even at `temperature=0`, particularly on MoE-served
  hosted models.

Rather than ask one LLM call to extract quotes, judge severity, *and* stay
reproducible, the pipeline is split so the LLM is never the source of a
quote and never the sole source of reproducibility:

1. **Deterministic extraction (pure Python, no LLM).** A keyword/regex
   scan over every ticket body/subject and account escalation note pulls
   out candidate risk signals. Every quote is, by construction, a verbatim
   substring of the source text.
2. **LLM synthesis.** The model only *selects* which candidates matter for
   this QBR (by index, not by re-typing them), writes the executive
   summary, and drafts talking points — a narrow, structured task, not
   free-form extraction.
3. **Validation + cache.** Every quote the model references is re-checked
   against the original source text before it's allowed into the brief;
   anything that doesn't verify is dropped. The full result is then cached
   on disk keyed by a hash of the exact input, so repeat runs return
   byte-identical output regardless of the model provider's own
   determinism guarantees.

## 2. Architecture

```mermaid
flowchart TD
    A["accounts.json + tickets.json"] --> B["data_loader.py<br/>join on account_id, window to last 90 days"]
    B --> C["risk_detector.py<br/>rule-based keyword/regex scan — NO LLM"]
    C --> D["RiskCandidate list<br/>every quote is a verbatim substring"]
    B --> E["prompts.py<br/>field-by-field prompt builder"]
    D --> E
    E --> F["llm_client.py<br/>OpenRouter or LM Studio<br/>temp=0, seed, json_object mode"]
    F --> G["brief_generator.py<br/>re-validate every quote against source text"]
    D --> G
    G --> H{"cache hit for<br/>hash(account, tickets, prompt_version, model)?"}
    H -- yes --> I["return cached AccountBrief"]
    H -- no --> J["sort risk_flags deterministically<br/>write cache"]
    J --> I
    I --> K["Markdown / JSON brief"]
```

### Call sequence for one `generate_brief()` invocation

```mermaid
sequenceDiagram
    participant CLI as main.py
    participant Gen as brief_generator
    participant Loader as data_loader
    participant Risk as risk_detector
    participant Cache as disk cache
    participant LLM as llm_client

    CLI->>Gen: generate_brief(account_id)
    Gen->>Loader: load_account_context(account_id)
    Loader-->>Gen: Account, Ticket[] (last 90 days)
    Gen->>Risk: extract_risk_candidates(account, tickets)
    Risk-->>Gen: RiskCandidate[] (verbatim quotes only)
    Gen->>Cache: lookup(sha256(account_id, ticket_ids, prompt_version, model))
    alt cache hit
        Cache-->>Gen: cached AccountBrief
    else cache miss
        Gen->>LLM: call_llm_json(system_prompt, user_prompt)
        LLM-->>Gen: {executive_summary, risk_flags[by index], talking_points}
        Gen->>Gen: verify_quote() each referenced candidate
        Gen->>Gen: sort risk_flags by (severity, ticket_id, quote)
        Gen->>Cache: write(AccountBrief)
    end
    Gen-->>CLI: AccountBrief
    CLI->>CLI: render_markdown(brief)
```

## 3. Methodology & tools

| Concern | Choice | Why |
|---|---|---|
| Language  | Python 3.11+ | No framework overhead for a single-purpose CLI tool |
| LLM access | `openai` SDK against an OpenAI-compatible endpoint | Same client code works for both **OpenRouter** (hosted, many models) and **LM Studio** (local, offline) — only base URL/model differ |
| Structured output | `response_format={"type": "json_object"}` | Removes markdown-fence/free-text parsing failures |
| Determinism | `temperature=0`, fixed `seed`, Python-side sorting, disk cache keyed by input hash | Belt-and-suspenders — the cache guarantees reproducibility even if the provider's own determinism isn't perfect |
| Quote integrity | Regex/keyword extraction + post-hoc substring re-validation | Makes fabrication structurally impossible rather than relying on prompting alone |
| Testing | `pytest`, no network required | The deterministic extraction/validation layer is fully unit-testable without any LLM |

## 4. Implementation process

1. Modelled every field from `DATA_SCHEMA.md` as explicit dataclasses
   (`src/schemas.py`) so a missing/misnamed field fails loudly at load time.
2. Built `data_loader.py` to join tickets↔accounts and apply the
   documented 90-day window, handling the schema's noted data gap
   (`account_id`s in `tickets.json` with no `accounts.json` record).
3. Built the rule-based `risk_detector.py` first and unit-tested it in
   isolation — this is the component the quote-integrity requirement
   actually depends on, so it needed to be correct before any LLM was
   involved.
4. Wrote `prompts.py` to hand the LLM a closed, numbered candidate list
   instead of asking it to generate quotes freehand.
5. Added the dual-provider `llm_client.py`, then `brief_generator.py` to
   orchestrate extraction → LLM call → validation → deterministic sort →
   cache.
6. Generated a schema-conformant mock dataset (`scripts/generate_mock_data.py`,
   fixed seed) since no real `tickets.json`/`accounts.json` were supplied,
   so the tool runs end-to-end out of the box.
7. Validated the full pipeline with a stubbed LLM response to confirm
   orchestration, quote validation, markdown rendering, and cache
   determinism all behave correctly before wiring in a real provider.
8. Later (Task 3) added optional `account_override` / `tickets_override`
   parameters to `generate_brief()` — a small, backward-compatible change
   that lets an external eval harness inject in-memory edge-case data
   (e.g. an account with zero tickets) without touching the on-disk sample
   dataset.

## 5. Quick setup guide

```bash
python -m venv .venv
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env       # Windows
# macOS/Linux: cp .env.example .env
```

Generate a brief:

```bash
python main.py --account-id ACC-3847
python main.py --account-id ACC-3847 --format json --json-out output/ACC-3847.json
python main.py --account-id ACC-3847 --no-cache     # force a fresh LLM call
```

To run the streamlit app:

```bash
streamlit run streamlit_app.py
```
Run the test suite (no API key or network required):

```bash
pytest -v
```

## 6. LLM configuration guide

Pick exactly one provider in `.env`:

### Option A — OpenRouter (hosted)

```env
LLM_PROVIDER=openrouter
OPENROUTER_API_KEY=
OPENROUTER_MODEL=anthropic/claude-3.5-sonnet
```
1. Get a key at https://openrouter.ai/keys.
2. Pick any model from https://openrouter.ai/models and set
   `OPENROUTER_MODEL` (e.g. `openai/gpt-4o`, `anthropic/claude-3.5-sonnet`,
   `google/gemini-flash-1.5`).
3. Use this path for production or any evaluation where output quality
   matters more than infrastructure cost.

### Option B — LM Studio (local, offline)

```env
LLM_PROVIDER=lmstudio
LMSTUDIO_BASE_URL=http://localhost:1234/v1
LMSTUDIO_MODEL=qwen2.5-7b-instruct
```
1. Open LM Studio, download/load a model.
2. Go to the Developer tab → **Start Server**.
3. Set `LMSTUDIO_MODEL` to whatever name LM Studio displays for the
   loaded model.
4. Use this path for offline development, demos without an API key, or
   handling tickets that must never leave the local network.

## 7. Output

###  CLI commands

```bash
python main.py --account-id ACC-XXXX
python main.py --account-id ACC-3847 --format json --json-out output/ACC-3847.json
python main.py --account-id ACC-3847 --no-cache     # force a fresh LLM call
```

### Streamlit UI

## 8. File layout

```
task2_TAM account health summariser/

├── README.md
├── TASK4_DESIGN_NOTE.md
├── requirements.txt
├── .env.example
├── config.py                 # all env-driven settings in one place
├── main.py                   # CLI entry point
├── data/
│   ├── tickets.json
│   └── accounts.json
├── src/
│   ├── schemas.py             # dataclasses for every field in DATA_SCHEMA.md
│   ├── data_loader.py         # load, join, window (last 90d)
│   ├── risk_detector.py       # deterministic keyword/quote extraction
│   ├── prompts.py             # system + user prompt builders
│   ├── llm_client.py          # OpenRouter / LM Studio client
│   └── brief_generator.py     # orchestration, quote validation, cache
├── cache/                      # created at runtime
└── tests/
    └── test_risk_detector.py
```

## 9. Key decisions and outcomes

| Decision | Outcome |
|---|---|
| Extract quotes with rule-based code, let the LLM only *select* | Quote fabrication is structurally impossible — every quote in a brief is a re-verified verbatim substring |
| Disk cache keyed by input hash | Determinism holds even when the provider itself isn't perfectly deterministic at `temp=0` |
| Explicit dataclasses for every schema field | Missing/renamed fields fail fast at load time instead of silently producing a blank brief |
| `account_override`/`tickets_override` hooks | Enabled a real eval harness (Task 3) to test edge cases without mutating sample data |
| Dual OpenRouter/LM Studio support via one client | Offline development and hosted production quality both work with a one-line `.env` change |

