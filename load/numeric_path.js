// T8a: numeric questions through the real pipeline (entity resolution, the plan compiler's SQL over
// facts) with the model calls stubbed (X-Stub-LLM). One run per rate:
//   for r in 25 50 100 150 200 300 400; do
//     k6 run -e BASE_URL=... -e API_KEY=... -e ADMIN_TOKEN=... -e RATE=$r load/numeric_path.js; done
// then `python -m load.parse_k6 --test T8a --p99-ms 150 --max-error-rate 0.01` writes
// load/results/T8a.json with the highest rate that met the thresholds.
import { ask, numericQuestion, scenario, summarize, TREND_STATS } from "./lib.js";
import exec from "k6/execution";

export const options = {
  scenarios: scenario(),
  summaryTrendStats: TREND_STATS,
  thresholds: { http_req_failed: ["rate<0.01"], http_req_duration: ["p(99)<150"] },
};

export default function () {
  ask(numericQuestion(exec.scenario.iterationInTest), { route: "numeric" });
}

export function handleSummary(data) {
  return summarize("T8a", data);
}
