"""``render`` shows the display of a numeric claim whose text writes no number (ADR-057)."""

from __future__ import annotations

from app.engine.verify.models import PolicyDecision
from app.engine.verify.render import claim_line, render
from tests.unit.engine.verify import verify_cases as vc


def test_a_text_with_no_number_gets_its_display() -> None:
    claim = vc.revenue_case("Apple reported higher revenue in fiscal 2023.").claim
    assert claim_line(claim) == "Apple reported higher revenue in fiscal 2023: $383.3 billion."


def test_a_text_that_writes_its_number_is_left_alone() -> None:
    claim = vc.revenue_case().claim
    assert claim_line(claim) == claim.text


def test_a_text_claim_is_never_given_a_display() -> None:
    claim = vc.text_claim("Apple cites supply concentration as a risk.", "a quote of words")
    assert claim_line(claim) == claim.text


def test_render_numbers_the_kept_claims_and_adds_no_refusal_text_without_one() -> None:
    claim = vc.revenue_case("Apple reported higher revenue in fiscal 2023.").claim
    ctx = vc.context([])
    out = render(PolicyDecision(kept=[claim], status="verified"), ctx)
    assert out == "Apple reported higher revenue in fiscal 2023: $383.3 billion. [1]"
