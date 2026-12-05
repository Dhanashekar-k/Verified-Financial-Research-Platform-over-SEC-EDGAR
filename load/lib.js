// Shared by the k6 scripts (M8 section 3.7). Run k6 from a machine in the same region as the box
// (CloudShell in us-east-2), never from a laptop: the point is the server's latency, not Wi-Fi.
//
//   BASE_URL     https://<id>.cloudfront.net        (or the box's address)
//   API_KEY      a key for a dedicated load tenant (make invite-codes NAME=load)
//   ADMIN_TOKEN  EDGARQA_API_ADMIN_TOKEN; with it, requests carry X-Stub-LLM: 1 (see STUB)
//   STUB         "1" (default): the stub path, no model call, not rate limited, free
//   RATE         requests per second for a constant-rate run (unset: the ramp)
//   DURATION     seconds at that rate (default 60)
//   RUN_ID       any string; keeps the questions of one run unique
//   OUT          where the summary JSON is written (default load/results/raw/<name>.json)
import http from "k6/http";
import { check } from "k6";

export const BASE_URL = __ENV.BASE_URL || "http://localhost:8000";
export const STUB = (__ENV.STUB || "1") === "1";
export const RUN_ID = __ENV.RUN_ID || String(Date.now());

export function headers() {
  const h = { "Content-Type": "application/json", Authorization: `Bearer ${__ENV.API_KEY}` };
  if (STUB) {
    h["X-Stub-LLM"] = "1";
    h["X-Admin-Token"] = __ENV.ADMIN_TOKEN || "";
  }
  if (__ENV.ORIGIN_VERIFY) h["X-Origin-Verify"] = __ENV.ORIGIN_VERIFY;
  return h;
}

const COMPANIES = ["Apple", "Microsoft", "Amazon", "Alphabet", "Nvidia", "Walmart", "Exxon Mobil", "Pfizer"];
const METRICS = ["revenue", "net income", "operating income", "gross margin", "operating margin"];
const YEARS = [2020, 2021, 2022, 2023, 2024];

// A numeric question that is unique per iteration (so it is never a cache hit).
export function numericQuestion(i) {
  const c = COMPANIES[i % COMPANIES.length];
  const m = METRICS[Math.floor(i / COMPANIES.length) % METRICS.length];
  const y = YEARS[Math.floor(i / 7) % YEARS.length];
  return `What was ${c}'s ${m} in fiscal ${y}? (load ${RUN_ID}-${i})`;
}

// A narrative question, unique per iteration.
export function narrativeQuestion(i) {
  const c = COMPANIES[i % COMPANIES.length];
  const y = YEARS[Math.floor(i / 5) % YEARS.length];
  return `Describe the main risks ${c} discusses in its fiscal ${y} annual report (load ${RUN_ID}-${i})`;
}

export function ask(question, tags) {
  const res = http.post(`${BASE_URL}/v1/ask`, JSON.stringify({ question }), {
    headers: headers(),
    tags: tags || {},
  });
  check(res, { "status is 200": (r) => r.status === 200 });
  return res;
}

// Scenario: a constant rate (RATE) or, with no RATE, a ramp from 25 to 400 requests per second.
export function scenario() {
  const base = { executor: "ramping-arrival-rate", preAllocatedVUs: 200, maxVUs: 1000, timeUnit: "1s" };
  if (__ENV.RATE) {
    const rate = Number(__ENV.RATE);
    return {
      load: {
        executor: "constant-arrival-rate",
        rate,
        timeUnit: "1s",
        duration: `${__ENV.DURATION || 60}s`,
        preAllocatedVUs: Math.max(20, Math.ceil(rate / 2)),
        maxVUs: Math.max(100, rate * 4),
      },
    };
  }
  return {
    load: {
      ...base,
      startRate: 25,
      stages: [
        { target: 100, duration: "60s" },
        { target: 200, duration: "60s" },
        { target: 300, duration: "60s" },
        { target: 400, duration: "60s" },
      ],
    },
  };
}

export const TREND_STATS = ["avg", "med", "p(90)", "p(95)", "p(99)", "max"];

// The summary the parser reads (load/parse_k6.py): one small JSON per run.
export function summarize(name, data) {
  const d = data.metrics.http_req_duration.values;
  const out = {
    test: name,
    base_url: BASE_URL,
    stub: STUB,
    target_rate: __ENV.RATE ? Number(__ENV.RATE) : null,
    duration_s: data.state.testRunDurationMs / 1000,
    requests: data.metrics.http_reqs.values.count,
    achieved_rps: data.metrics.http_reqs.values.rate,
    error_rate: data.metrics.http_req_failed ? data.metrics.http_req_failed.values.rate : null,
    check_pass_rate: data.metrics.checks ? data.metrics.checks.values.rate : null,
    dropped_iterations: data.metrics.dropped_iterations ? data.metrics.dropped_iterations.values.count : 0,
    latency_ms: { avg: d.avg, p50: d.med, p90: d["p(90)"], p95: d["p(95)"], p99: d["p(99)"], max: d.max },
  };
  const file = __ENV.OUT || `load/results/raw/${name}${__ENV.RATE ? "_" + __ENV.RATE : ""}.json`;
  return { [file]: JSON.stringify(out, null, 2), stdout: `${name}: p95 ${d["p(95)"]} ms, p99 ${d["p(99)"]} ms, ${out.achieved_rps} req/s\n` };
}
