"""Helpers shared by the API tests."""

from __future__ import annotations

import threading
import time
from decimal import Decimal
from typing import Any

from app.api.config import Settings
from app.api.engines import EngineRun, canned_answer
from app.engine.previous import PreviousTurn
from app.llm.types import Usage

PEPPER = "test-pepper"


def bearer(key: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {key}"}


def wait_for(predicate: Any, timeout: float = 5.0) -> bool:
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if predicate():
            return True
        time.sleep(0.02)
    return False


class FakeEngine:
    """The LLM boundary: canned answers, a per-call cost, a call counter, an optional gate."""

    version = "fake-1"

    def __init__(self, cost: str = "0.01", gate: threading.Event | None = None) -> None:
        self.cost, self.gate = Decimal(cost), gate
        self.calls: list[tuple[str, PreviousTurn | None]] = []
        self.fail = False
        self._lock = threading.Lock()

    def run(self, question: str, previous: PreviousTurn | None, composer: str) -> EngineRun:
        with self._lock:
            self.calls.append((question, previous))
        if self.gate is not None:
            self.gate.wait(10)
        if self.fail:
            raise RuntimeError("boom: secret internals /app/engine.py line 12")
        answer, plan = canned_answer(question, previous)
        usage = Usage(
            model="claude-sonnet-5-5", input_tokens=1000, cache_write_tokens=0,
            cache_read_tokens=0, output_tokens=100, cost_usd=self.cost, latency_ms=5,
        )  # fmt: skip
        return EngineRun(answer=answer, plan=plan, usage=[usage], timings_ms={"plan": 3.0})

    def close(self) -> None:
        pass


def make_settings(**over: Any) -> Settings:
    base: dict[str, Any] = {
        "pepper": PEPPER, "admin_token": "admin-secret", "engine": "mock",
        "default_cost_estimate_usd": Decimal("0.05"), "singleflight_wait_s": 5.0,
    }  # fmt: skip
    return Settings(**{**base, **over})
