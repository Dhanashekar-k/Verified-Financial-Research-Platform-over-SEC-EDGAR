"""The ``analyst_v2`` eval-set generator (docs/review/05_eval_design.md, ADR-055).

One module per family (``family_a`` ... ``family_g``), a ``FactSource`` interface for the data,
and ``eval/gen/make_analyst_set.py`` as the entry point. Gold numbers come from SQL / Python over
the ``FactSource`` only, never from the engine's plan compiler (a unit test enforces it).
"""
