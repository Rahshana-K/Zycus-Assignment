"""
Pure-Python, deterministic extraction of candidate risk signals. No LLM call
happens here. Every quote returned is a verbatim substring of the ticket
body/subject or an account escalation note — this is what lets the final
brief satisfy "justify each flag with a direct quote from the ticket"
without relying on the LLM to transcribe text accurately.

Design: split source text into sentences, test each sentence against
keyword/phrase lists, and keep the whole sentence as the quote (so the
quote is always a coherent, exact fragment of the source rather than a
model-trimmed snippet).
"""
import re
from src.schemas import Account, RiskCandidate, Ticket

# Keyword lists are intentionally explicit and reviewable (no ML/embedding
# matching) so behaviour is 100% reproducible and easy to extend.
CHURN_KEYWORDS = [
    "cancel", "cancelling", "canceling", "competitor", "competing vendor",
    "switch to", "switching to", "not renewing", "non-renewal", "downgrade",
    "downgrading", "evaluat", "champion left", "no longer", "terminat",
    "contract review", "considering other", "looking at alternatives",
    "budget cut", "lost confidence", "unacceptable",
]

ESCALATION_KEYWORDS = [
    "escalat", "urgent", "critical", "unacceptable", "furious", "angry",
    "demand", "executive", "leadership team", "vp of", "ceo", "cto",
    "third time", "again", "repeatedly", "still broken", "still not fixed",
    "sla", "breach", "legal", "refund", "compensation",
]

SLA_RISK_KEYWORDS = [
    "waiting", "no response", "no update", "since yesterday", "since last week",
    "overdue", "days now", "hours now", "follow up", "following up again",
]

NEGATIVE_SENTIMENT_KEYWORDS = [
    "frustrat", "disappoint", "dissatisf", "unhappy", "concern",
    "poor experience", "not happy", "trust", "confidence in",
]

_CATEGORY_KEYWORD_MAP = [
    ("Churn Signal", CHURN_KEYWORDS),
    ("Escalation", ESCALATION_KEYWORDS),
    ("SLA Risk", SLA_RISK_KEYWORDS),
    ("Negative Sentiment", NEGATIVE_SENTIMENT_KEYWORDS),
]

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+|\n+")


def _sentences(text: str) -> list[str]:
    if not text:
        return []
    return [s.strip() for s in _SENTENCE_SPLIT_RE.split(text) if s.strip()]


def _match_categories(sentence: str) -> list[tuple[str, list[str]]]:
    lower = sentence.lower()
    hits = []
    for category, keywords in _CATEGORY_KEYWORD_MAP:
        matched = [kw for kw in keywords if kw in lower]
        if matched:
            hits.append((category, matched))
    return hits


def scan_ticket(ticket: Ticket) -> list[RiskCandidate]:
    candidates: list[RiskCandidate] = []
    combined_text = f"{ticket.subject}. {ticket.body}"
    for sentence in _sentences(combined_text):
        for category, matched in _match_categories(sentence):
            candidates.append(RiskCandidate(
                source_type="ticket",
                source_id=ticket.ticket_id,
                category=category,
                matched_keywords=matched,
                quote=sentence,
                source_text=combined_text,
            ))
    # Structural signal: high urgency ticket sitting open a long time is a
    # risk even with no matching keyword sentence — still needs a quote, so
    # we quote the subject line, which always exists.
    if ticket.urgency in ("P1", "P2") and ticket.status in ("Open", "Pending Customer"):
        candidates.append(RiskCandidate(
            source_type="ticket",
            source_id=ticket.ticket_id,
            category="SLA Risk",
            matched_keywords=[f"urgency={ticket.urgency}", f"status={ticket.status}"],
            quote=ticket.subject.strip(),
            source_text=combined_text,
        ))
    return candidates


def scan_account_notes(account: Account) -> list[RiskCandidate]:
    candidates: list[RiskCandidate] = []
    for note in account.escalation_notes or []:
        for sentence in _sentences(note) or [note.strip()]:
            hits = _match_categories(sentence)
            if not hits:
                # escalation_notes are curated by humans already — treat the
                # whole note as an Escalation signal even without a keyword
                # hit, since its presence in this field is itself the signal.
                hits = [("Escalation", ["(curated escalation note)"])]
            for category, matched in hits:
                candidates.append(RiskCandidate(
                    source_type="account_escalation_note",
                    source_id=account.account_id,
                    category=category,
                    matched_keywords=matched,
                    quote=sentence,
                    source_text=note,
                ))
    return candidates


def extract_risk_candidates(account: Account, tickets: list[Ticket]) -> list[RiskCandidate]:
    candidates: list[RiskCandidate] = []
    for t in tickets:
        candidates.extend(scan_ticket(t))
    candidates.extend(scan_account_notes(account))
    # deterministic order: category, then source_id, then quote text
    candidates.sort(key=lambda c: (c.category, c.source_id, c.quote))
    return candidates


def verify_quote(quote: str, source_text: str) -> bool:
    """Re-check that a quote the LLM echoed back is really a verbatim
    substring of the original source text (case-insensitive, whitespace
    tolerant). Used as the final gate before a flag is written into the
    brief."""
    if not quote or not source_text:
        return False
    normalize = lambda s: re.sub(r"\s+", " ", s).strip().lower()
    return normalize(quote) in normalize(source_text)
