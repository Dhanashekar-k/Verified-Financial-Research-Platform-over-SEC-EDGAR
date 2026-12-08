#!/bin/bash
# Sprint D: one run per arm on the TEST split, batch mode, writer pinned on every arm.
# Usage: bash docs/review/run_sprint_d.sh <arm>     (one arm per call; never rerun a finished arm)
# Needs EDGARQA_SERVING_DSN (port-forward) and EDGARQA_ANTHROPIC_API_KEY.
set -u
ALL="analyst,financebench,numeric,narrative,unanswerable"
OUT=eval/results/test
CAP=(--retry-failed $OUT/inputs/answer_cap_8192.json --max-answer-tokens 8192)
# the baselines run beside the engine arms, so they keep their own batch state and cassettes
BASE=(--cassettes eval/cassettes/test_baselines)
COMMON=(--split test --mode batch --out $OUT)
E=(--system engine --composer haiku --sets $ALL --corpus-version 1)
case "$1" in
  engine)          ARGS=("${E[@]}") ;;
  engine_verifier) ARGS=("${E[@]}" --verifier on) ;;
  engine_nosql)    ARGS=(--system engine_nosql --composer haiku --sets $ALL --corpus-version 1) ;;
  engine_nocalc)   ARGS=(--system engine_nocalc --composer haiku --sets $ALL --corpus-version 1) ;;
  engine_noscope)  ARGS=(--system engine_noscope --composer haiku --sets $ALL --corpus-version 1) ;;
  engine_nowide)   ARGS=(--system engine_nowide --composer haiku --sets $ALL --corpus-version 1) ;;
  engine_router)   ARGS=("${E[@]}" --router onnx+llm@0.7) ;;
  engine_sonnet)   ARGS=(--system engine --composer sonnet --sets $ALL --corpus-version 1) ;;
  b0)              ARGS=(--system b0 --composer haiku --sets $ALL --corpus-version 1 "${CAP[@]}" "${BASE[@]}") ;;
  b1_analyst)      ARGS=(--system b1 --composer haiku --sets analyst --corpus-version 1 "${CAP[@]}" "${BASE[@]}") ;;
  b1_financebench) ARGS=(--system longctx --composer haiku --sets financebench --request-timeout 600 "${CAP[@]}" "${BASE[@]}") ;;
  *) echo "unknown arm: $1"; exit 2 ;;
esac
uv run python docs/review/sprint_d_records.py corpus "$1 start"
uv run python -m eval.run "${ARGS[@]}" "${COMMON[@]}"
code=$?
uv run python docs/review/sprint_d_records.py corpus "$1 end"
exit $code
