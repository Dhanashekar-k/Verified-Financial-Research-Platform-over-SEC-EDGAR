"""``--retry-failed``: only the questions that ended in BatchGaveUp get a higher output cap."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from types import SimpleNamespace

from app.engine.baseline import MAX_ANSWER_TOKENS, answer_token_cap
from eval.run import extra_from_args


def test_only_batch_gave_up_questions_get_the_higher_cap(tmp_path: Path) -> None:
    results = tmp_path / "r.json"
    results.write_text(
        json.dumps(
            {
                "per_question": [
                    {"question": "long answer", "error": "BatchGaveUp: stopped with 'max_tokens'"},
                    {"question": "too big", "error": "DocumentTooLarge: 3M, ~231890 tokens"},
                    {"question": "fine", "error": None},
                ]
            }
        )
    )
    args = argparse.Namespace(
        year_filter=False, router="planner", retry_failed=results, max_answer_tokens=8192
    )
    extra = extra_from_args(args)
    assert extra["answer_token_overrides"] == {"long answer": 8192}
    cfg = SimpleNamespace(extra=extra)
    assert answer_token_cap(cfg, "long answer") == 8192
    assert (
        answer_token_cap(cfg, "too big") == MAX_ANSWER_TOKENS
    )  # DocumentTooLarge is B1's definition
    assert answer_token_cap(cfg, "fine") == MAX_ANSWER_TOKENS
    assert answer_token_cap(SimpleNamespace(extra={}), "long answer") == MAX_ANSWER_TOKENS
