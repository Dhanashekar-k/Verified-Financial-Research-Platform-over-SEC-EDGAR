"""Checks for claims_extract.py. Run: ``uv run pytest planning/v2/tools/test_claims_extract.py``.

Not part of ``make test`` (that target runs ``tests/`` only): P1-B00 may only add one file under
``tests/``, and it is the pre-registration pin test. The owner may move this file.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import claims_extract as ce  # noqa: E402


def test_engine_file_sums_to_105_and_447() -> None:
    eng = ce.load(ce.ENGINE)
    fb = ce.counts(eng, ["financebench"])
    ag = ce.counts(eng, ce.ANALYST_AG)
    assert fb["n"] == 105
    assert ag["n"] == 447
    for c in (fb, ag):
        assert (
            c["correct"]
            + c["wrong"]
            + c["abstained"]
            + c["answered"]
            + c["errors"]
            + c["not_applicable"]
            == c["n"]
        )


def test_financebench_pair_is_a_like_for_like_join() -> None:
    pair = ce.financebench_pair()
    assert pair["ran"] + pair["over_cap_errors"] == 105
    assert sum(pair["engine_same_ids"].values()) == pair["ran"]
    assert sum(pair["longctx"].values()) == pair["ran"]


def test_every_claim_has_a_numerator_denominator_and_source() -> None:
    rows = ce.build() + ce.build_secondary()
    ids = [r["id"] for r in rows]
    assert len(ids) == len(set(ids))
    for r in rows:
        assert r["source"] and r["condition"] and r["value"]
    assert all(r["id"] in ce.PROPOSALS for r in rows)
