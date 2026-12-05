// T8c: narrative questions through hybrid retrieval (Postgres FTS + HNSW + fusion, real embedder)
// with the model calls and the reranker stubbed. The cross-encoder is measured separately (pairs
// per second on the box's CPU); this run says what the retrieval path itself sustains.
//   for r in 5 10 20 40 60 80; do
//     k6 run -e BASE_URL=... -e API_KEY=... -e ADMIN_TOKEN=... -e RATE=$r load/retrieval_stubbed.js; done
import { ask, narrativeQuestion, scenario, summarize, TREND_STATS } from "./lib.js";
import exec from "k6/execution";

export const options = {
  scenarios: scenario(),
  summaryTrendStats: TREND_STATS,
  thresholds: { http_req_failed: ["rate<0.01"] },
};

export default function () {
  ask(narrativeQuestion(exec.scenario.iterationInTest), { route: "narrative" });
}

export function handleSummary(data) {
  return summarize("T8c", data);
}
