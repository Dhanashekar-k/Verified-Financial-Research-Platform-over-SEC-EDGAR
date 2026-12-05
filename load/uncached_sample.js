// T7 (uncached, live): the real models, one question at a time, at most 50 questions. This spends
// real money (Track L caps it at $1 for the sample): run it only when told to, with STUB=0. The
// questions are the generic numeric and narrative templates of lib.js (Track L may swap in a dev sample).
// The per-route p50/p95 and the stage breakdown are read afterwards from the server:
//   make latency-report      (usage_log and api_stage_log)
// The per-key rate limit (5 burst, 20 an hour) applies to a live key: use a tester with
// a raised rate (EDGARQA_API_RATE_CAPACITY / _REFILL_PER_HOUR on the box) for this run.
import { ask, numericQuestion, narrativeQuestion, summarize, TREND_STATS } from "./lib.js";
import exec from "k6/execution";

const MAX = Math.min(Number(__ENV.N || 50), 50);

export const options = {
  scenarios: { sample: { executor: "shared-iterations", vus: 1, iterations: MAX, maxDuration: "30m" } },
  summaryTrendStats: TREND_STATS,
};

export default function () {
  const i = exec.scenario.iterationInTest;
  const q = i % 2 === 0 ? numericQuestion(i) : narrativeQuestion(i);
  ask(q.replace(/ \(load .*\)$/, ""), { route: i % 2 === 0 ? "numeric" : "narrative" });
}

export function handleSummary(data) {
  return summarize("T7_live", data);
}
