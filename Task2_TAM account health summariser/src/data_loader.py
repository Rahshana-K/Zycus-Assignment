"""
Loads data/tickets.json and data/accounts.json, joins on account_id, and
windows tickets to the last N days per DATA_SCHEMA.md's guidance:
"Use the last 90 days of tickets for account health analysis (filter by
created_at)."
"""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from src.schemas import Account, Ticket

import config


class AccountNotFoundError(Exception):
    pass


def _parse_dt(iso_str: str) -> datetime:
    return datetime.fromisoformat(iso_str.replace("Z", "+00:00"))


def load_tickets(path: Path = config.TICKETS_PATH) -> list[Ticket]:
    raw = json.loads(Path(path).read_text())
    return [Ticket.from_dict(r) for r in raw]


def load_accounts(path: Path = config.ACCOUNTS_PATH) -> dict[str, Account]:
    raw = json.loads(Path(path).read_text())
    accounts = [Account.from_dict(r) for r in raw]
    return {a.account_id: a for a in accounts}


def get_account_tickets(
    account_id: str,
    tickets: list[Ticket],
    days: int = config.TICKET_WINDOW_DAYS,
    now: datetime | None = None,
) -> list[Ticket]:
    now = now or datetime.now(timezone.utc)
    cutoff = now - timedelta(days=days)
    return [
        t for t in tickets
        if t.account_id == account_id and _parse_dt(t.created_at) > cutoff
    ]


def load_account_context(account_id: str) -> tuple[Account, list[Ticket]]:
    """Single entry point used by the CLI: returns (account, windowed_tickets).

    Raises AccountNotFoundError if the account_id has no record in
    accounts.json — per the schema note, an account_id can appear in
    tickets.json with no matching accounts.json record, but a brief cannot
    be generated without the account record itself.
    """
    accounts = load_accounts()
    if account_id not in accounts:
        raise AccountNotFoundError(
            f"No account record found for account_id={account_id!r} in "
            f"{config.ACCOUNTS_PATH}"
        )
    tickets = load_tickets()
    windowed = get_account_tickets(account_id, tickets)
    # deterministic ordering: oldest -> newest, tie-broken by ticket_id
    windowed.sort(key=lambda t: (t.created_at, t.ticket_id))
    return accounts[account_id], windowed
