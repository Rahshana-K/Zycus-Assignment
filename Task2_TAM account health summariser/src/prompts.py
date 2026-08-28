"""
Prompt construction. The LLM's job is deliberately narrow: synthesise and
select, never invent facts or quotes. All quotable text is pre-extracted by
src/risk_detector.py and handed to the model as a closed candidate list.
"""
import json
from src.schemas import Account, RiskCandidate, Ticket

SYSTEM_PROMPT = """You are a support-operations analyst who writes account \
briefs for Technical Account Managers (TAMs) preparing for a Quarterly \
Business Review (QBR). You write in plain, direct, executive-ready \
language: no filler, no hedging, no marketing tone.

You MUST follow these hard rules:

1. OUTPUT FORMAT: Respond with a single JSON object and nothing else — no \
markdown fences, no prose before or after it. It must match exactly this \
shape:

{
  "executive_summary": "string, 3 to 5 sentences",
  "risk_flags": [
    {
      "candidate_index": 0,
      "severity": "High" | "Medium" | "Low",
      "explanation": "string, 1-2 sentences on why this matters for the QBR"
    }
  ],
  "talking_points": ["string", "string", "..."]
}

2. RISK FLAGS MUST USE THE CANDIDATE LIST: You will be given a numbered \
"RISK CANDIDATES" list. Every object in "risk_flags" MUST reference one of \
those candidates by its integer "candidate_index". Do NOT invent a \
candidate_index that isn't in the list. Do NOT write your own quotes — the \
quote text itself is filled in automatically from the candidate you \
reference, so you only need to supply severity and a one-to-two sentence \
explanation of why it matters. Select the candidates that are genuinely \
significant for a QBR (real churn/escalation/SLA risk) and SKIP candidates \
that are trivial or false-positive keyword matches (e.g. a routine "urgent" \
mention in a How-To ticket with no other risk signal) — you do not have to \
use every candidate, and you may return an empty risk_flags list if none \
are truly significant.

3. NO FABRICATION: Do not state facts (numbers, names, dates, product \
names) that are not present in the ACCOUNT SUMMARY, TICKET HISTORY, or \
RISK CANDIDATES sections below.

4. EXECUTIVE SUMMARY: exactly 3 to 5 sentences. Cover, in this priority \
order: (a) overall account health and trend, (b) the single most pressing \
issue right now, (c) commercial context (ARR/renewal timing) if relevant, \
(d) one grounding positive fact if one genuinely exists (e.g. stable \
integrations, recent login activity) — do not invent one.

5. TALKING POINTS: 3 to 6 bullet-style strings, each a concrete, actionable \
thing the TAM should raise or do in the QBR (not a restatement of a risk — \
an action). Order from most to least urgent.

6. Be deterministic: given the same input, always make the same \
selections and write substantively the same content. Do not add \
randomness, hedge language ("might", "could potentially"), or vary phrasing \
for its own sake."""


def _format_ticket(t: Ticket) -> dict:
    return {
        "ticket_id": t.ticket_id,
        "subject": t.subject,
        "product": t.product,
        "product_area": t.product_area,
        "category": t.category,
        "urgency": t.urgency,
        "status": t.status,
        "channel": t.channel,
        "created_at": t.created_at,
        "updated_at": t.updated_at,
        "satisfaction_score": t.satisfaction_score,
        "tags": t.tags,
    }


def _format_account(a: Account) -> dict:
    return {
        "company": a.company,
        "tam": a.tam,
        "plan_tier": a.plan_tier,
        "arr_usd": a.arr_usd,
        "seats_licensed": a.seats_licensed,
        "seats_active": a.seats_active,
        "products": a.products,
        "health_status": a.health_status,
        "usage_trend": a.usage_trend,
        "open_tickets": a.open_tickets,
        "p1_tickets_last_30d": a.p1_tickets_last_30d,
        "customer_since": a.customer_since,
        "renewal_date": a.renewal_date,
        "last_qbr_date": a.last_qbr_date,
        "primary_contact": {
            "name": a.primary_contact.name,
            "title": a.primary_contact.title,
        },
        "nps_score": a.nps_score,
        "last_login_days_ago": a.last_login_days_ago,
        "integrations_active": a.integrations_active,
        "region": a.region,
        "industry": a.industry,
    }


def _format_candidate(i: int, c: RiskCandidate) -> dict:
    return {
        "candidate_index": i,
        "category": c.category,
        "source": f"{c.source_type}:{c.source_id}",
        "matched_signals": c.matched_keywords,
        "quote": c.quote,
    }


def build_user_prompt(account: Account, tickets: list[Ticket], candidates: list[RiskCandidate]) -> str:
    account_json = json.dumps(_format_account(account), indent=2, sort_keys=True)
    tickets_json = json.dumps([_format_ticket(t) for t in tickets], indent=2, sort_keys=True)
    candidates_json = json.dumps(
        [_format_candidate(i, c) for i, c in enumerate(candidates)], indent=2, sort_keys=True
    )

    return f"""ACCOUNT SUMMARY (account_id={account.account_id}):
{account_json}

TICKET HISTORY (last {len(tickets)} tickets in the analysis window):
{tickets_json}

RISK CANDIDATES (mechanically extracted; reference by candidate_index only):
{candidates_json}

Using ONLY the information above, produce the JSON object described in the \
system prompt. Remember: executive_summary is 3-5 sentences, risk_flags \
reference candidate_index values from RISK CANDIDATES only (omit trivial \
ones, empty list is fine if none are significant), and talking_points are \
3-6 concrete actions ordered by urgency."""
