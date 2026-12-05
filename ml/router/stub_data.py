"""Stub router data: planted questions with known labels, for tests and ``--stub`` runs. Nothing
here is a measurement; a run on it writes ``"stub": true`` and is never quoted."""

from __future__ import annotations

import random

from eval.gen.analyst.pool import HYBRID, NARRATIVE, NUMERIC, TOPICS
from ml.router.data import group_of
from ml.router.oos import TEMPLATES as OOS_TEMPLATES
from ml.router.schemas import LabeledQuestion

COMPANIES = ("Alpha Corp", "Beta Inc", "Gamma Co", "Delta Ltd", "Epsilon plc", "Zeta Group")
METRICS = ("revenue", "net income", "operating income", "total assets", "capital expenditures")


def stub_labeled(seed: int = 13, per_class: int = 160) -> list[LabeledQuestion]:
    rng = random.Random(seed)
    banks = {"numeric": NUMERIC, "narrative": NARRATIVE, "hybrid": HYBRID}
    rows: list[LabeledQuestion] = []
    seen: set[str] = set()

    def add(q: str, source: str, label: str) -> None:
        if q in seen:
            return
        seen.add(q)
        rows.append(
            LabeledQuestion(
                id=f"stub-{len(rows) + 1:05d}",
                question=q,
                source=source,
                label=label,  # type: ignore[arg-type]
                planner_intent=label,  # type: ignore[arg-type]
                planner_model="stub",
                group=group_of(q, source, label),
            )
        )

    for label, bank in banks.items():
        made, tries = 0, 0
        while made < per_class and tries < per_class * 50:
            tries += 1
            co, co2, co3 = rng.sample(COMPANIES, 3)
            fy = rng.choice(range(2020, 2026))
            before = len(rows)
            add(
                rng.choice(bank).format(
                    co=co,
                    co2=co2,
                    co3=co3,
                    tk=co.split()[0].upper(),
                    m=rng.choice(METRICS),
                    r="current ratio",
                    fy=fy,
                    py=fy - 1,
                    y3=fy - 3,
                    t=rng.choice(TOPICS),
                ),  # fmt: skip
                f"template_{label}",
                label,
            )
            made += len(rows) - before
    made, tries = 0, 0
    while made < per_class and tries < per_class * 50:
        tries += 1
        _, tpl = rng.choice(OOS_TEMPLATES)
        before = len(rows)
        add(
            tpl.format(
                co=rng.choice(COMPANIES),
                pr="Acme Private",
                fy=rng.choice(range(2020, 2031)),
                country="Peru",
            ),  # fmt: skip
            "template_out_of_scope",
            "out_of_scope",
        )
        made += len(rows) - before
    return rows
