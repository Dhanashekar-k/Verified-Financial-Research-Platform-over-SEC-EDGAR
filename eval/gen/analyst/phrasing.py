"""LLM paraphrase of template questions, with the existing seeded styles and drift check (ADR-045).

The paraphrase prompt, the six styles, ``style_for`` and ``paraphrase_drift`` are reused from
``make_numeric_set``; this module adds checks for what the analyst families need (every year of a
multi-year question, the metric words, a direction word on a false premise, no year invented on a
no-period question) and a generic two-pass batch loop that prints its worst-case cost first and
refuses to run above ``max_usd``.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping, Sequence
from decimal import Decimal

from app.llm.client import BatchPending, LLMClient
from app.llm.prices import cost_usd
from app.llm.types import LLMMode
from eval.gen.analyst.core import Cand, stable_int
from eval.gen.make_numeric_set import (
    PARAPHRASE_MAX_TOKENS,
    PARAPHRASE_MODEL_ROLE,
    PARAPHRASE_SYSTEM,
    Paraphrase,
    _words,
    distinctive_token,
    style_for,
)

DriftCheck = Callable[[str], str | None]
CASSETTES = "eval/cassettes/analyst_v2_paraphrase"
YEAR_RE = re.compile(r"\b20\d\d\b")


def drift_check_for(c: Cand, names: dict[int, str], tickers: dict[int, str | None]) -> DriftCheck:
    """Paraphrase text -> the reason it drifted (None = it keeps what the question needs)."""

    def check(text: str) -> str | None:
        low = text.lower()
        words = set(_words(text))
        if c.extra.get("no_year"):
            if YEAR_RE.search(text):
                return "year_invented"
        else:
            years = set(c.label_years or c.fiscal_years)
            if "asked_year" in c.extra:
                years.add(c.extra["asked_year"])
            for y in sorted(years):
                if str(y) not in text:
                    return f"year_lost:{y}"
        for cik in c.ciks:
            token = distinctive_token(names.get(cik, ""))
            ticker = _words(tickers.get(cik) or "")
            if not ((token and token in words) or (ticker and set(ticker) <= words)):
                return f"company_lost:{cik}"
        if c.extra.get("company_key", "").startswith("name:"):
            first = _words(str(c.extra["company_key"]).removeprefix("name:"))[0]
            if first not in words:
                return "company_lost"
        if c.fiscal_period != "FY" and c.fiscal_period.lower() not in low:
            return "quarter_lost"
        if c.subtype == "A2" and "originally" not in low and "restated" not in low:
            return "version_qualifier_lost"
        for alts in c.must_keep:
            if not any(a in low for a in alts):
                return f"lost:{alts[0]}"
        return None

    return check


def choose_for_paraphrase(ids: Sequence[str], share: float, seed: int) -> list[str]:
    """The ``share`` of ids to paraphrase, taken in a seeded hash order."""
    k = round(len(ids) * share)
    return sorted(ids, key=lambda i: stable_int("para", i, seed))[:k]


def estimate_worst_usd(client: LLMClient, texts: Mapping[str, str], *, batch: bool) -> Decimal:
    model = client.resolve(PARAPHRASE_MODEL_ROLE)
    return sum(
        (
            cost_usd(
                model,
                (len(PARAPHRASE_SYSTEM) + len(t)) // 4 + 300,
                0,
                0,
                PARAPHRASE_MAX_TOKENS,
                batch=batch,
            )
            for t in texts.values()
        ),
        Decimal(0),
    )


def run_paraphrase(
    client: LLMClient,
    items: Mapping[str, tuple[str, DriftCheck]],
    *,
    seed: int,
    max_usd: Decimal,
) -> tuple[dict[str, str], dict[str, str], Decimal]:
    """(paraphrases by id, drift reasons by id, dollars spent). Prints the worst case first and
    raises SystemExit above ``max_usd``; a rejected paraphrase leaves the template text."""
    worst = estimate_worst_usd(
        client, {k: v[0] for k, v in items.items()}, batch=client.mode is LLMMode.batch
    )
    print(f"paraphrase worst case ${worst:.4f} for {len(items)} questions (cap ${max_usd})")
    if worst > max_usd:
        raise SystemExit(f"paraphrase worst case ${worst:.4f} exceeds the cap ${max_usd}")
    out: dict[str, str] = {}
    drift: dict[str, str] = {}
    spent = Decimal(0)
    for attempt in range(2):
        for rid, (question, check) in items.items():
            if rid in out or rid in drift:
                continue
            msg = [
                {"role": "user", "content": f"Style: {style_for(rid, seed)}\nQuestion: {question}"}
            ]
            try:
                p, usage = client.structured(
                    PARAPHRASE_MODEL_ROLE, PARAPHRASE_SYSTEM, msg, Paraphrase,
                    max_tokens=PARAPHRASE_MAX_TOKENS,
                )  # fmt: skip
            except BatchPending:
                if attempt == 1:
                    drift[rid] = "no_result"
                continue
            spent += usage.cost_usd
            why = check(p.question)
            if why:
                drift[rid] = why
            else:
                out[rid] = p.question.strip().replace("\x00", "")
        if client.mode is LLMMode.batch and client.pending and attempt == 0:
            client.run_pending_batch(poll_interval_s=20)
        else:
            break
    return out, drift, spent + client.failed_usage_usd
