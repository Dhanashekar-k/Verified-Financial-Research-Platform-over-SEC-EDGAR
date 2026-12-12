# V2 pre-registration (SKELETON, frozen in P1-B01)

Status: **skeleton.** Written by P1-B00.7 so the pin and its test exist before any V2 change is tested. It decides nothing. Every section body below is "to be frozen in P1-B01". Do not fill a section in elsewhere and cite it: a rule counts only once it is written here, hashed in `planning/v2/prereg_pin.json` and the pin test (`tests/unit/eval/test_prereg_v2_pin.py`) passes against it.

How the pin works (same idea as `eval/gen/analyst_v2_prereg.json` and its guard `eval/gen/analyst/guards.py`): `prereg_pin.json` holds the SHA-256 of this file. If this file changes without a new pin, the pin test fails. P1-B01 replaces the section bodies, then recomputes the hash and records the commit that adds the final text. Never regenerate the pin to make the test pass without re-reading what changed (`WORKFLOW.md` rule 3: holdouts, thresholds and acceptance rules are never changed to pass a test).

## Sets

To be frozen in P1-B01.

## Scoring rules

To be frozen in P1-B01.

## Arms

To be frozen in P1-B01.

## Thresholds

To be frozen in P1-B01.

## Analysis plan

To be frozen in P1-B01.

## Regression limits

To be frozen in P1-B01.

## Stopping rules

To be frozen in P1-B01.
