"""The one-page UI: its pure helpers run under node, the scripts parse, and no script writes HTML.

Node is on every developer machine and on GitHub's runners; a missing node is a failure, not a
skip (a skipped UI test is a silent hole).
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

STATIC = Path(__file__).resolve().parents[3] / "app" / "ui" / "static"


def node(script: str) -> object:
    exe = shutil.which("node")
    if exe is None:
        pytest.fail("node is not installed; the UI tests need it", pytrace=False)
    out = subprocess.run(
        [exe, "-e", f"const E=require({json.dumps(str(STATIC / 'lib.js'))});{script}"],
        capture_output=True, text=True, check=True,
    )  # fmt: skip
    return json.loads(out.stdout)


def test_tokenize_finds_bold_and_citation_markers() -> None:
    got = node("console.log(JSON.stringify(E.tokenize('Margin was **29.8%** [1] and up [12].')))")
    assert got == [
        {"t": "text", "v": "Margin was "},
        {"t": "bold", "v": "29.8%"},
        {"t": "text", "v": " "},
        {"t": "cite", "v": 1},
        {"t": "text", "v": " and up "},
        {"t": "cite", "v": 12},
        {"t": "text", "v": "."},
    ]


def test_html_in_an_answer_stays_text() -> None:
    got = node("console.log(JSON.stringify(E.tokenize('<img src=x onerror=alert(1)> [2]')))")
    assert got[0] == {"t": "text", "v": "<img src=x onerror=alert(1)> "}  # no markup tokens


def test_blocks_split_paragraphs_and_lists() -> None:
    got = node("console.log(JSON.stringify(E.blocks('One\\nstill one\\n\\n- a\\n- b')))")
    assert got == [{"type": "p", "text": "One still one"}, {"type": "ul", "items": ["a", "b"]}]


def test_find_quote_ignores_whitespace_differences() -> None:
    text = "Results.  Operating   income\nincreased on higher revenue. Cash was steady."
    call = f"E.findQuote({json.dumps(text)}, 'Operating income increased')"
    got = node(f"console.log(JSON.stringify({call}))")
    assert isinstance(got, dict)
    assert text[got["start"] : got["end"]].split() == ["Operating", "income", "increased"]
    assert (
        node(f"console.log(JSON.stringify(E.findQuote({json.dumps(text)}, 'not there')))") is None
    )


def test_a_follow_up_request_carries_the_previous_turn_and_the_first_does_not() -> None:
    plan = {"intent": "numeric", "metrics": ["revenue"]}
    last = json.dumps({"question": "Q1", "plan": plan, "answer": "A" * 5000})
    follow = node(f"console.log(JSON.stringify(E.buildRequest(' And for income? ', {last})))")
    assert follow["question"] == "And for income?"
    assert follow["previous"]["plan"] == plan and len(follow["previous"]["answer"]) == 4000
    assert node("console.log(JSON.stringify(E.buildRequest('Hello', null)))") == {
        "question": "Hello"
    }


def test_error_messages_are_friendly_and_never_technical() -> None:
    msg = node(
        "console.log(JSON.stringify(E.describeError(500,{code:'internal',request_id:'req_1'},null)))"
    )
    assert "req_1" in msg and "Traceback" not in msg
    assert "wait 30" in node(
        "console.log(JSON.stringify(E.describeError(429,{code:'rate_limited'},'30')))"
    )
    assert "daily budget" in node(
        "console.log(JSON.stringify(E.describeError(503,{code:'spend_cap_reached'},null)))"
    )


def test_scripts_parse_and_never_assign_html() -> None:
    exe = shutil.which("node")
    assert exe is not None
    for name in ("lib.js", "app.js"):
        subprocess.run([exe, "--check", str(STATIC / name)], check=True)
        source = (STATIC / name).read_text()
        assert not re.search(r"innerHTML|outerHTML|insertAdjacentHTML|document\.write", source), (
            name
        )


def test_the_page_is_phone_ready_and_has_the_required_parts() -> None:
    html = (STATIC / "index.html").read_text()
    assert 'name="viewport"' in html
    for part in (
        "gate-form",
        "examples",
        "ask-form",
        "follow-form",
        "drawer",
        "feedback",
        "refusal",
    ):
        assert f'id="{part}"' in html, part
    assert "not investment advice" in html.lower() and "FinanceBench" in html
    assert "@media (max-width: 640px)" in (STATIC / "style.css").read_text()


def test_the_page_code_runs_the_whole_flow_against_a_fake_dom() -> None:
    """Gate, ask, render, citation drawer with the quote marked, feedback and a follow-up."""
    exe = shutil.which("node")
    assert exe is not None, "node is required for the UI tests"
    harness = Path(__file__).with_name("ui_harness.js")
    out = subprocess.run([exe, str(harness), str(STATIC)], capture_output=True, text=True)
    assert out.returncode == 0, out.stdout + out.stderr
    result = json.loads(out.stdout.strip().splitlines()[-1])
    assert result["examples"] == 4 and result["cite_buttons"] == 2
    assert result["caveats"] == "A caveat."
    flags = {k: v for k, v in result.items() if isinstance(v, bool)}
    assert flags and all(flags.values()), flags
