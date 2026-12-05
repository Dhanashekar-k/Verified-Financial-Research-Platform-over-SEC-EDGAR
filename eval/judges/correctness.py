"""Correctness judge: the system's answer against the gold answer (FinanceBench).

The judge sees the question, the gold answer, and the system's ``answer_markdown``. It never
sees citations or evidence: correctness is judged against gold, support against evidence, in
separate prompts (M04 pitfall). A refusal's ``found`` / ``missing`` lists are evidence-derived,
so they are never sent either.

Abstentions are decided in code, not by the LLM: an answer with no claim is deterministic, so the
judge returns ``refused`` without a model call (zero cost). An answer with at least one claim is
always judged on its content, whatever refusal or caveats it carries (ADR-051; rubric v3, which
dropped v2's "refused even if it mentions partial findings"). The LLM's "refused" label remains
for answers that decline in prose.

This is the headline judge, the one the 30 calibration labels measure (Cohen's kappa,
``eval/judges/calibrate.py``).
"""

from __future__ import annotations

from decimal import Decimal
from typing import Literal

from pydantic import BaseModel

from app.engine.answer import Answer
from app.llm.client import LLMClient
from app.llm.types import Usage

# Part of the system prompt, so a rubric change changes the cassette key (no stale replays).
RUBRIC_VERSION = "correctness-v3"

SYSTEM = f"""You grade answers to questions about SEC filings against a gold answer.
Rubric version: {RUBRIC_VERSION}

Return exactly one label:
- "refused": the answer says it cannot answer from the filings and states none of the gold
  answer's key fact(s). If it states the key fact(s) and also says something else is missing,
  assumed or uncertain, judge what it states: "correct" or "incorrect", never "refused".
- "correct": the answer states the gold answer's key fact(s). For numbers, accept differences of
  rounding and unit convention when the magnitudes agree: "$1577.00" (USD millions) matches
  "$1.58 billion" and "1,577 million"; a ratio of 0.298 matches "29.8%". The sign and the
  period (fiscal year or quarter) must match. Extra correct context does not make it wrong.
- "incorrect": anything else, including a wrong number beyond rounding (more than about 1%
  relative unless the gold itself is rounded more coarsely), the wrong period, the wrong
  company, a hedge between several values, or a reasoning question answered with the wrong
  conclusion.

Judge only against the gold answer. Do not use outside knowledge to overrule the gold answer.
Give a one-sentence reason."""


class CorrectnessVerdict(BaseModel):
    label: Literal["correct", "incorrect", "refused"]
    reason: str


SHORT_CIRCUIT_MODEL = "none (refusal decided in code)"


def _content(question: str, gold_answer: str, answer_markdown: str) -> str:
    return (
        f"<question>\n{question}\n</question>\n"
        f"<gold_answer>\n{gold_answer}\n</gold_answer>\n"
        f"<system_answer>\n{answer_markdown}\n</system_answer>"
    )


def build_user_message(question: str, gold_answer: str, answer: Answer) -> str:
    return _content(question, gold_answer, answer.answer_markdown)


def judge_markdown(
    client: LLMClient, question: str, gold_answer: str, answer_markdown: str
) -> tuple[CorrectnessVerdict, Usage]:
    """The model call, on the answer text alone. ``judge_correctness`` decides abstentions first;
    ``eval.rejudge`` calls this for old results files that stored the text but not the claims."""
    messages = [{"role": "user", "content": _content(question, gold_answer, answer_markdown)}]
    return client.structured("judge", SYSTEM, messages, CorrectnessVerdict, max_tokens=1024)


def judge_correctness(
    client: LLMClient, question: str, gold_answer: str, answer: Answer
) -> tuple[CorrectnessVerdict, Usage]:
    if not answer.claims:
        reason = answer.refusal.reason if answer.refusal else "the answer makes no claim"
        verdict = CorrectnessVerdict(label="refused", reason=f"abstained: {reason}")
        usage = Usage(
            model=SHORT_CIRCUIT_MODEL,
            input_tokens=0,
            cache_write_tokens=0,
            cache_read_tokens=0,
            output_tokens=0,
            cost_usd=Decimal(0),
            latency_ms=0,
        )
        return verdict, usage
    return judge_markdown(client, question, gold_answer, answer.answer_markdown)
