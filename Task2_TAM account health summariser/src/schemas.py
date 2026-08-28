"""
Typed representations of every field documented in DATA_SCHEMA.md, plus the
dataclasses used for this tool's own output. Keeping these explicit (rather
than passing raw dicts around) means a typo'd or missing field fails loudly
at load time instead of silently producing a blank brief.
"""
from dataclasses import dataclass, field
from typing import Optional


# ---------------------------------------------------------------------------
# Input records (tickets.json / accounts.json), field-for-field from the schema
# ---------------------------------------------------------------------------

@dataclass
class Ticket:
    ticket_id: str
    account_id: str
    company: str
    subject: str
    body: str
    product: str
    product_area: str
    category: str          # Bug | Feature Request | How-To | Performance |
                            # Billing | Integration | Onboarding | Data Loss
    urgency: str            # P1 | P2 | P3 | P4
    status: str              # Open | In Progress | Pending Customer |
                              # Resolved | Closed
    plan_tier: str
    assigned_agent: str
    created_at: str
    updated_at: str
    tags: list[str]
    channel: str              # email | portal | chat | phone
    satisfaction_score: Optional[int] = None

    @staticmethod
    def from_dict(d: dict) -> "Ticket":
        return Ticket(**{k: d.get(k) for k in Ticket.__dataclass_fields__})


@dataclass
class PrimaryContact:
    name: str
    title: str

    @staticmethod
    def from_dict(d: Optional[dict]) -> "PrimaryContact":
        d = d or {}
        return PrimaryContact(name=d.get("name", "Unknown"), title=d.get("title", "Unknown"))


@dataclass
class Account:
    account_id: str
    company: str
    tam: str
    plan_tier: str
    arr_usd: float
    seats_licensed: int
    seats_active: int
    products: list[str]
    health_status: str        # Healthy | At Risk | Churning | New
    usage_trend: str          # Increasing | Stable | Declining | Inactive
    open_tickets: int
    p1_tickets_last_30d: int
    customer_since: str
    renewal_date: str
    last_qbr_date: Optional[str]
    primary_contact: PrimaryContact
    escalation_notes: list[str]
    nps_score: Optional[int]
    last_login_days_ago: Optional[int]
    integrations_active: list[str]
    region: str
    industry: str

    @staticmethod
    def from_dict(d: dict) -> "Account":
        kwargs = {k: d.get(k) for k in Account.__dataclass_fields__ if k != "primary_contact"}
        kwargs["primary_contact"] = PrimaryContact.from_dict(d.get("primary_contact"))
        return Account(**kwargs)


# ---------------------------------------------------------------------------
# Output-side records
# ---------------------------------------------------------------------------

@dataclass
class RiskCandidate:
    """A mechanically-extracted, verbatim-quoted signal. Produced entirely by
    src/risk_detector.py without any LLM involvement, so `quote` is
    guaranteed to be an exact substring of `source_text`."""
    source_type: str          # "ticket" | "account_escalation_note"
    source_id: str             # ticket_id, or account_id for escalation notes
    category: str               # "Churn Signal" | "Escalation" | "SLA Risk" | "Negative Sentiment"
    matched_keywords: list[str]
    quote: str
    source_text: str            # full text the quote was pulled from, for validation


@dataclass
class RiskFlag:
    """Final, LLM-synthesised + validated risk flag that goes into the brief."""
    ticket_id: Optional[str]
    category: str
    severity: str               # High | Medium | Low
    explanation: str
    quote: str
    verified: bool = True        # False if the quote failed re-validation


@dataclass
class AccountBrief:
    account_id: str
    company: str
    generated_at: str
    executive_summary: str
    risk_flags: list[RiskFlag] = field(default_factory=list)
    talking_points: list[str] = field(default_factory=list)
    tickets_considered: int = 0
    cache_hit: bool = False
