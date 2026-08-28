"""
Ties together data_loader, risk_detector, prompts, and llm_client into a
single generate_brief(account_id) call, with:
  - quote re-validation (an LLM-referenced candidate must really exist)
  - deterministic sorting of all output lists
  - a disk cache keyed by a hash of the exact input, so repeat calls for
    the same account + same underlying data return an identical result
    even if the remote model is not perfectly deterministic itself.
"""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import config
from src.data_loader import load_account_context
from src.llm_client import call_llm_json
from src.prompts import SYSTEM_PROMPT, build_user_prompt
from src.risk_detector import extract_risk_candidates, verify_quote
from src.schemas import Account, AccountBrief, RiskFlag, Ticket

_SEVERITY_RANK = {"High": 0, "Medium": 1, "Low": 2}


def _cache_key(account: Account, tickets: list[Ticket]) -> str:
    ticket_ids = sorted(t.ticket_id for t in tickets)
    payload = json.dumps(
        {
            "account_id": account.account_id,
            "ticket_ids": ticket_ids,
            "prompt_version": config.PROMPT_VERSION,
            "model": config.OPENROUTER_MODEL if config.LLM_PROVIDER == "openrouter" else config.LM_STUDIO_MODEL,
        },
        sort_keys=True,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:24]


def _cache_path(key: str) -> Path:
    return config.CACHE_DIR / f"{key}.json"


def _brief_from_dict(d: dict) -> AccountBrief:
    return AccountBrief(
        account_id=d["account_id"],
        company=d["company"],
        generated_at=d["generated_at"],
        executive_summary=d["executive_summary"],
        risk_flags=[RiskFlag(**rf) for rf in d["risk_flags"]],
        talking_points=d["talking_points"],
        tickets_considered=d["tickets_considered"],
        cache_hit=True,
    )


def _brief_to_dict(b: AccountBrief) -> dict:
    return {
        "account_id": b.account_id,
        "company": b.company,
        "generated_at": b.generated_at,
        "executive_summary": b.executive_summary,
        "risk_flags": [rf.__dict__ for rf in b.risk_flags],
        "talking_points": b.talking_points,
        "tickets_considered": b.tickets_considered,
    }


def generate_brief(account_id: str, use_cache: bool = True) -> AccountBrief:
    account, tickets = load_account_context(account_id)
    candidates = extract_risk_candidates(account, tickets)

    key = _cache_key(account, tickets)
    cache_file = _cache_path(key)
    if use_cache and cache_file.exists():
        return _brief_from_dict(json.loads(cache_file.read_text()))

    user_prompt = build_user_prompt(account, tickets, candidates)
    llm_output = call_llm_json(SYSTEM_PROMPT, user_prompt)

    risk_flags: list[RiskFlag] = []
    for rf in llm_output.get("risk_flags", []):
        idx = rf.get("candidate_index")
        if idx is None or not (0 <= idx < len(candidates)):
            continue  # LLM referenced a nonexistent candidate — drop it
        candidate = candidates[idx]
        verified = verify_quote(candidate.quote, candidate.source_text)
        if not verified:
            continue  # quote failed re-validation against the source text — drop it
        risk_flags.append(RiskFlag(
            ticket_id=candidate.source_id if candidate.source_type == "ticket" else None,
            category=candidate.category,
            severity=rf.get("severity", "Medium"),
            explanation=rf.get("explanation", "").strip(),
            quote=candidate.quote,
            verified=True,
        ))

    # deterministic ordering regardless of what order the model returned things in
    risk_flags.sort(key=lambda f: (_SEVERITY_RANK.get(f.severity, 9), f.ticket_id or "", f.quote))
    talking_points = list(llm_output.get("talking_points", []))

    brief = AccountBrief(
        account_id=account.account_id,
        company=account.company,
        generated_at=datetime.now(timezone.utc).isoformat(),
        executive_summary=llm_output["executive_summary"].strip(),
        risk_flags=risk_flags,
        talking_points=talking_points,
        tickets_considered=len(tickets),
        cache_hit=False,
    )

    cache_file.write_text(json.dumps(_brief_to_dict(brief), indent=2, sort_keys=True))
    return brief


def render_markdown(brief: AccountBrief) -> str:
    lines = [
        f"# Account Brief — {brief.company} ({brief.account_id})",
        f"_Generated {brief.generated_at} · {brief.tickets_considered} tickets in window"
        f"{' · from cache' if brief.cache_hit else ''}_",
        "",
        "## Executive Summary",
        brief.executive_summary,
        "",
        "## Open Risks & Flagged Issues",
    ]
    if not brief.risk_flags:
        lines.append("_No significant churn or escalation risk signals detected in this window._")
    for f in brief.risk_flags:
        source = f"Ticket {f.ticket_id}" if f.ticket_id else "Account escalation note"
        lines.append(f"- **[{f.severity}] {f.category}** ({source}): {f.explanation}")
        lines.append(f'  > "{f.quote}"')
    lines += ["", "## Recommended Talking Points"]
    for i, tp in enumerate(brief.talking_points, 1):
        lines.append(f"{i}. {tp}")
    return "\n".join(lines) + "\n"
