// T8b and T7-cached: repeated questions served from the answer cache. setup() asks each of N fixed
// questions once (a cache miss, outside the measurement); the run then asks them again, so every
// measured request is a hit. Target: p95 <= 100 ms through CloudFront to the box.
//   for r in 50 100 200 400; do
//     k6 run -e BASE_URL=... -e API_KEY=... -e ADMIN_TOKEN=... -e RATE=$r load/cached_path.js; done
// The hit path is the same code with the stub or the real engine (the engine is not reached), so the
// stub is used here: a live cached run would trip the per-key rate limit (5 burst, 20 an hour).
import { ask, numericQuestion, scenario, summarize, TREND_STATS } from "./lib.js";

const N = 20;
const fixed = () => Array.from({ length: N }, (_, i) => numericQuestion(i).replace(/ \(load .*\)$/, ` (cached ${i})`));

export const options = {
  scenarios: scenario(),
  summaryTrendStats: TREND_STATS,
  thresholds: { http_req_failed: ["rate<0.01"], http_req_duration: ["p(95)<100"] },
};

export function setup() {
  fixed().forEach((q) => ask(q, { phase: "warmup" }));
}

export default function () {
  const qs = fixed();
  const res = ask(qs[Math.floor(Math.random() * N)], { route: "cached" });
  if (res.status === 200 && !res.json("cached")) {
    console.warn("a measured request was not a cache hit");
  }
}

export function handleSummary(data) {
  return summarize("T8b", data);
}
