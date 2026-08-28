import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.risk_detector import extract_risk_candidates, scan_ticket, verify_quote
from src.schemas import Account, PrimaryContact, Ticket


def make_ticket(**overrides) -> Ticket:
    base = dict(
        ticket_id="TKT-1", account_id="ACC-1", company="Acme", subject="Issue",
        body="Everything is fine here, just a routine question.",
        product="DataBridge Pro", product_area="Connectors", category="How-To",
        urgency="P3", status="Open", plan_tier="Business", assigned_agent="Sarah Chen",
        created_at="2025-04-01T00:00:00Z", updated_at="2025-04-01T01:00:00Z",
        tags=[], channel="email", satisfaction_score=None,
    )
    base.update(overrides)
    return Ticket(**base)


def make_account(**overrides) -> Account:
    base = dict(
        account_id="ACC-1", company="Acme", tam="Olivia Grant", plan_tier="Business",
        arr_usd=100000, seats_licensed=100, seats_active=80, products=["DataBridge Pro"],
        health_status="At Risk", usage_trend="Declining", open_tickets=1,
        p1_tickets_last_30d=0, customer_since="2021-01-01", renewal_date="2025-12-31",
        last_qbr_date=None, primary_contact=PrimaryContact("Alex Morgan", "VP Eng"),
        escalation_notes=[], nps_score=10, last_login_days_ago=5,
        integrations_active=[], region="US-East", industry="Technology",
    )
    base.update(overrides)
    return Account(**base)


def test_churn_keyword_is_extracted_verbatim():
    t = make_ticket(body="We are evaluating a competing vendor for this integration.")
    candidates = scan_ticket(t)
    churn = [c for c in candidates if c.category == "Churn Signal"]
    assert churn, "expected a churn signal to be detected"
    assert churn[0].quote in t.body


def test_no_false_positive_on_clean_ticket():
    t = make_ticket(urgency="P4", status="Resolved")
    candidates = scan_ticket(t)
    assert candidates == []


def test_p1_open_ticket_flagged_even_without_keywords():
    t = make_ticket(urgency="P1", status="Open", body="Neutral description of the bug.")
    candidates = scan_ticket(t)
    assert any(c.category == "SLA Risk" for c in candidates)


def test_verify_quote_accepts_verbatim_substring():
    assert verify_quote("still broken", "This is still broken after three tries.")


def test_verify_quote_rejects_fabricated_text():
    assert not verify_quote("we are cancelling immediately", "Everything is going great.")


def test_escalation_notes_always_produce_a_candidate():
    a = make_account(escalation_notes=["Champion left the company — no replacement identified yet."])
    candidates = extract_risk_candidates(a, [])
    assert any(c.source_type == "account_escalation_note" for c in candidates)


def test_candidate_ordering_is_deterministic():
    t1 = make_ticket(ticket_id="TKT-2", body="We are considering other options due to cost.")
    t2 = make_ticket(ticket_id="TKT-1", body="This is urgent and needs to be escalated now.")
    a = make_account()
    order_1 = [c.source_id for c in extract_risk_candidates(a, [t1, t2])]
    order_2 = [c.source_id for c in extract_risk_candidates(a, [t2, t1])]
    assert order_1 == order_2


if __name__ == "__main__":
    import subprocess
    subprocess.run(["python3", "-m", "pytest", str(Path(__file__)), "-v"])
