"""The router's data shapes (05_data_contracts.md section 6, "Router training files")."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict

CLASSES: tuple[str, ...] = ("numeric", "narrative", "hybrid", "out_of_scope")
Label = Literal["numeric", "narrative", "hybrid", "out_of_scope"]
N_FEATURES = 384  # bge-small


class PoolQuestion(BaseModel):
    """A row of ``router_pool.jsonl`` or ``router_oos.jsonl``: no label."""

    model_config = ConfigDict(extra="forbid")

    id: str
    question: str
    source: str


class LabeledQuestion(BaseModel):
    """A row of ``data/router/labels.jsonl``: the planner's intent is the label."""

    model_config = ConfigDict(extra="forbid")

    id: str
    question: str
    source: str
    label: Label
    planner_intent: Label
    planner_model: str
    group: str
