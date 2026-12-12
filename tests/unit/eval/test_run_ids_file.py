"""``eval.run --ids-file`` (P1-B00.5): the smoke list resolves against the real test split, a
conversation id keeps all its turns, and an id that matches nothing is refused, not dropped."""

from __future__ import annotations

from pathlib import Path

import pytest

from eval import run
from eval.schemas import SET_FILES

REPO = Path(__file__).resolve().parents[3]
SMOKE = REPO / "eval/smoke/smoke60.txt"


def test_ids_file_narrows_the_loaded_split_keeps_conversation_turns_and_refuses_unknown_ids(
    tmp_path: Path,
) -> None:
    ids = run.read_ids_file(SMOKE)
    assert len(ids) == 60 and len(set(ids)) == 60  # comments and blanks are not ids

    sets = [*SET_FILES, "analyst"]
    names = [n for s in sets for n in (run.ANALYST_ALL if s == "analyst" else (s,))]
    items = run._load_rows(
        list(dict.fromkeys(names)), "test", REPO / "eval/sets", REPO / "eval/sets/splits.json"
    )
    kept = run.filter_by_ids(items, ids)

    # every listed id was found; a conversation contributes its turns, so kept >= listed
    assert len(kept) >= 60
    assert {getattr(i[1], "conversation_id", i[1].id) for i in kept} == set(ids)  # type: ignore[attr-defined]
    turns = [i[1] for i in kept if getattr(i[1], "conversation_id", None)]
    assert turns and all(t.id.startswith(t.conversation_id + "#t") for t in turns)  # type: ignore[attr-defined]

    bad = tmp_path / "ids.txt"
    bad.write_text("# comment\n\nnot-a-real-id\n")
    with pytest.raises(SystemExit, match="not-a-real-id"):
        run.filter_by_ids(items, run.read_ids_file(bad))
