"""The three generator guards: pre-registration, no engine compiler, drafts-only output."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from eval.gen import make_analyst_set
from eval.gen.analyst import guards
from eval.gen.analyst.guards import GuardError

REPO = Path(__file__).resolve().parents[3]
COMPILER = "app.engine.plan.compiler"


# --- guard 1: pre-registration -----------------------------------------------------------------


def _root(
    tmp_path: Path, text: str = "the design", *, sha: str | None = None, commit: str = "c0"
) -> Path:
    (tmp_path / "docs/review").mkdir(parents=True)
    (tmp_path / "eval/gen").mkdir(parents=True)
    (tmp_path / "docs/review/05_eval_design.md").write_text(text)
    pin = {
        "design_file": "docs/review/05_eval_design.md",
        "pinned_commit": commit,
        "content_sha256": sha or hashlib.sha256(text.encode()).hexdigest(),
    }
    (tmp_path / "eval/gen/analyst_v2_prereg.json").write_text(json.dumps(pin))
    return tmp_path


def test_a_matching_design_file_passes_and_returns_the_pin(tmp_path: Path) -> None:
    root = _root(tmp_path)
    pin = guards.check_prereg(root=root, git_lookup=lambda p: "c0")
    assert pin["pinned_commit"] == "c0" and pin["design_file"].endswith("05_eval_design.md")


def test_a_changed_design_file_is_refused(tmp_path: Path) -> None:
    root = _root(tmp_path)
    (root / "docs/review/05_eval_design.md").write_text("the design, edited")
    with pytest.raises(GuardError, match="changed since it was pre-registered"):
        guards.check_prereg(root=root, git_lookup=lambda p: "c0")


def test_a_later_commit_on_the_design_file_is_refused(tmp_path: Path) -> None:
    root = _root(tmp_path)
    with pytest.raises(GuardError, match="pin says"):
        guards.check_prereg(root=root, git_lookup=lambda p: "c1")


@pytest.mark.parametrize("answer", ["", "   "])
def test_an_unknown_git_answer_fails_closed(tmp_path: Path, answer: str) -> None:
    root = _root(tmp_path)
    with pytest.raises(GuardError, match="fail closed"):
        guards.check_prereg(root=root, git_lookup=lambda p: answer.strip())


def test_the_lookup_is_asked_about_the_design_file(tmp_path: Path) -> None:
    asked: list[str] = []
    root = _root(tmp_path)
    guards.check_prereg(root=root, git_lookup=lambda p: asked.append(p) or "c0")
    assert asked == ["docs/review/05_eval_design.md"]


def test_missing_pin_or_design_file_is_refused(tmp_path: Path) -> None:
    with pytest.raises(GuardError, match="pin"):
        guards.check_prereg(root=tmp_path, git_lookup=lambda p: "c0")
    root = _root(tmp_path / "a")
    (root / "docs/review/05_eval_design.md").unlink()
    with pytest.raises(GuardError, match="design file"):
        guards.check_prereg(root=root, git_lookup=lambda p: "c0")


def test_a_malformed_pin_is_refused(tmp_path: Path) -> None:
    root = _root(tmp_path)
    (root / "eval/gen/analyst_v2_prereg.json").write_text('{"design_file": "x"}')
    with pytest.raises(GuardError):
        guards.check_prereg(root=root, git_lookup=lambda p: "c0")


def test_the_real_design_file_matches_its_real_pin() -> None:
    pin = json.loads((REPO / "eval/gen/analyst_v2_prereg.json").read_text())
    got = guards.check_prereg(root=REPO, git_lookup=lambda p: pin["pinned_commit"])
    assert got["content_sha256"] == pin["content_sha256"]


def test_generate_refuses_before_reading_any_data(tmp_path: Path) -> None:
    class Boom:
        def __getattr__(self, name: str):
            raise AssertionError("the source must not be touched")

    root = _root(tmp_path)
    (root / "docs/review/05_eval_design.md").write_text("edited")
    with pytest.raises(GuardError):
        make_analyst_set.generate(
            Boom(),  # type: ignore[arg-type]
            out_dir=root / "eval/sets/drafts/analyst_v2",
            pool_out=root / "eval/sets/drafts/router_pool.jsonl",
            drafts_root=root / "eval/sets/drafts",
            root=root,
            git_lookup=lambda p: "c0",
        )
    assert not (root / "eval/sets").exists()


# --- guard 2: no engine compiler ---


def _analyst_modules() -> list[str]:
    mods = ["eval.gen.make_analyst_set", "eval.gen.analyst", "eval.analyst_scorers"]
    for p in sorted((REPO / "eval/gen/analyst").glob("*.py")):
        if p.stem != "__init__":
            mods.append(f"eval.gen.analyst.{p.stem}")
    return mods


def test_nothing_in_the_generator_imports_the_plan_compiler_transitively() -> None:
    reached = guards.reachable_modules(_analyst_modules(), REPO)
    assert "eval.gen.analyst.family_a" in reached  # the walk really followed the imports
    assert "eval.gen.make_numeric_set" in reached and "app.engine.plan.catalog" in reached
    assert COMPILER not in reached
    assert guards.forbidden_imports(_analyst_modules(), root=REPO) == set()


def test_every_family_module_is_covered_by_the_walk() -> None:
    reached = guards.reachable_modules(["eval.gen.make_analyst_set"], REPO)
    for fam in "abcdefg":
        assert f"eval.gen.analyst.family_{fam}" in reached


def test_the_checker_finds_a_compiler_import_however_indirect(tmp_path: Path) -> None:
    for pkg in ("app", "app/engine", "app/engine/plan", "eval", "eval/gen"):
        (tmp_path / pkg).mkdir(parents=True, exist_ok=True)
        (tmp_path / pkg / "__init__.py").write_text("")
    (tmp_path / "app/engine/plan/compiler.py").write_text("X = 1\n")
    (tmp_path / "eval/gen/leaf.py").write_text("from app.engine.plan import compiler\n")
    (tmp_path / "eval/gen/mid.py").write_text("from eval.gen import leaf\n")
    (tmp_path / "eval/gen/entry.py").write_text("import eval.gen.mid\n")
    (tmp_path / "eval/gen/clean.py").write_text("import json\n")
    assert guards.forbidden_imports(["eval.gen.entry"], root=tmp_path) == {COMPILER}
    assert guards.forbidden_imports(["eval.gen.clean"], root=tmp_path) == set()


def test_the_checker_handles_relative_and_plain_imports(tmp_path: Path) -> None:
    for pkg in ("app", "app/engine", "app/engine/plan", "eval", "eval/gen", "eval/gen/analyst"):
        (tmp_path / pkg).mkdir(parents=True, exist_ok=True)
        (tmp_path / pkg / "__init__.py").write_text("")
    (tmp_path / "app/engine/plan/compiler.py").write_text("")
    (tmp_path / "eval/gen/analyst/a.py").write_text("from . import b\n")
    (tmp_path / "eval/gen/analyst/b.py").write_text("import app.engine.plan.compiler\n")
    assert guards.forbidden_imports(["eval.gen.analyst.a"], root=tmp_path) == {COMPILER}


# --- guard 3: drafts only ---


def _drafts(tmp_path: Path) -> Path:
    root = tmp_path / "eval/sets/drafts"
    root.mkdir(parents=True)
    return root


def test_paths_inside_the_drafts_root_are_allowed(tmp_path: Path) -> None:
    root = _drafts(tmp_path)
    assert (
        guards.confine_output(root / "analyst_v2", drafts_root=root)
        == (root / "analyst_v2").resolve()
    )
    assert guards.confine_output(root, drafts_root=root) == root.resolve()


@pytest.mark.parametrize(
    "rel", ["../analyst_v2", "../../..", "..", "analyst_v2/../../analyst_v2", "../drafts_evil"]
)
def test_paths_that_leave_the_drafts_root_are_refused(tmp_path: Path, rel: str) -> None:
    root = _drafts(tmp_path)
    with pytest.raises(GuardError, match="outside"):
        guards.confine_output(root / rel, drafts_root=root)


def test_the_gold_directory_and_a_symlink_into_it_are_refused(tmp_path: Path) -> None:
    root = _drafts(tmp_path)
    gold = tmp_path / "eval/sets/analyst_v2"
    gold.mkdir()
    with pytest.raises(GuardError):
        guards.confine_output(gold, drafts_root=root)
    (root / "link").symlink_to(gold)
    with pytest.raises(GuardError):
        guards.confine_output(root / "link" / "family_a.jsonl", drafts_root=root)
    with pytest.raises(GuardError):
        guards.safe_write_text(root / "link" / "family_a.jsonl", "x", drafts_root=root)
    assert not (gold / "family_a.jsonl").exists()


def test_safe_write_text_writes_inside_and_creates_parents(tmp_path: Path) -> None:
    root = _drafts(tmp_path)
    out = guards.safe_write_text(root / "a/b/c.txt", "hi", drafts_root=root)
    assert out.read_text() == "hi"


def test_the_cli_refuses_the_gold_directory_and_dot_dot_before_touching_the_database(
    capsys,
) -> None:
    for bad in ("eval/sets/analyst_v2", "../..", "eval/sets/drafts/../analyst_v2"):
        rc = make_analyst_set.main(["--dsn", "postgresql://nowhere/none", "--out", bad])
        assert rc == 2
        assert "outside" in capsys.readouterr().out
    rc = make_analyst_set.main(
        ["--dsn", "postgresql://nowhere/none", "--pool-out", "eval/sets/numeric_auto.jsonl"]
    )
    assert rc == 2


def test_generate_refuses_an_out_path_outside_the_drafts_root(tmp_path: Path) -> None:
    root = _root(tmp_path)
    drafts = _drafts(root)

    class Boom:
        def __getattr__(self, name: str):
            raise AssertionError("the source must not be touched")

    for bad in (root / "eval/sets/analyst_v2", drafts / ".." / ".."):
        with pytest.raises(GuardError):
            make_analyst_set.generate(
                Boom(),  # type: ignore[arg-type]
                out_dir=bad,
                pool_out=drafts / "router_pool.jsonl",
                drafts_root=drafts,
                root=root,
                git_lookup=lambda p: "c0",
            )
    assert not (root / "eval/sets/analyst_v2").exists()
