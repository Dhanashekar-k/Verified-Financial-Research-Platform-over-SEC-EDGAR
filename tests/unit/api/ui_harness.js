// Runs app.js against a minimal fake DOM and a fake fetch: a smoke test that the page's code paths
// (gate, ask, render, citation drawer, feedback, follow-up) execute without a ReferenceError and do
// what the page promises. Not a browser: layout and styling are not exercised.
const fs = require("fs");
const path = require("path");
const STATIC = process.argv[2];

class El {
  constructor(tag, id) {
    this.tagName = tag; this.id = id || ""; this.children = []; this.hidden = false;
    this._text = ""; this.value = ""; this.disabled = false; this.listeners = {}; this.attrs = {};
    this.classList = { _s: new Set(), add: (c) => this.classList._s.add(c), remove: (c) => this.classList._s.delete(c),
      toggle: (c, on) => (on ? this.classList._s.add(c) : this.classList._s.delete(c)) };
  }
  get firstChild() { return this.children[0] || null; }
  removeChild(c) { this.children.splice(this.children.indexOf(c), 1); }
  appendChild(c) { this.children.push(c); return c; }
  set textContent(v) { this._text = String(v); this.children = []; }
  get textContent() { return this._text + this.children.map((c) => c.textContent).join(""); }
  setAttribute(k, v) { this.attrs[k] = v; }
  addEventListener(ev, fn) { (this.listeners[ev] = this.listeners[ev] || []).push(fn); }
  async fire(ev, arg) { for (const fn of this.listeners[ev] || []) await fn(arg || { preventDefault() {} }); }
  scrollIntoView() {}
  focus() {}
}
const ids = ["gate","gate-form","code","gate-msg","app","examples","ask-form","q","count","ask-btn","status","error","answer",
  "banner","answer-text","refusal","found","missing","caveats","caveat-list","details","detail-list","feedback","up","down",
  "comment","send-fb","fb-msg","follow-form","fq","new-q","about","about-btn","about-close","drawer","drawer-title",
  "drawer-close","drawer-body"];
const els = {};
ids.forEach((i) => (els[i] = new El("div", i)));
["gate", "about", "answer", "refusal", "caveats", "banner", "status", "error", "drawer", "comment", "send-fb"].forEach((i) => (els[i].hidden = true));
global.document = {
  getElementById: (i) => els[i],
  createElement: (t) => new El(t),
  createTextNode: (t) => { const e = new El("#text"); e._text = t; return e; },
  querySelectorAll: () => [els["ask-btn"]],
  addEventListener() {},
};
const store = {};
global.window = { localStorage: { getItem: (k) => store[k] || null, setItem: (k, v) => (store[k] = v), removeItem: (k) => delete store[k] } };
global.window.EQA = require(path.join(STATIC, "lib.js"));
global.setInterval = () => 0; global.clearInterval = () => {};

const calls = [];
const RESPONSE = {
  request_id: "req_1", trace_id: "t", route: { label: "hybrid", source: "planner", confidence: null },
  plan: { intent: "hybrid", metrics: ["operating_margin"] }, answer_markdown: "Margin **25.0%** [1]. Text [2].",
  claims: [{ id: "c1", text: "x", verification: null }, { id: "c2", text: "y", verification: null }],
  citations: [
    { n: 1, kind: "fact", fact_ids: [9001], label: "Example", source_url: "https://sec.gov/a" },
    { n: 2, kind: "chunk", chunk_id: "c#1", label: "Example 10-K", section: "7", quote: "Operating income increased", source_url: "https://sec.gov/b" },
  ],
  caveats: ["A caveat."], verification: null, refusal: { reason: "Partial.", found: ["f1"], missing: ["m1"] },
  usage: { llm_calls: 1, input_tokens: 10, output_tokens: 5, cost_usd: 0.01 }, latency_ms: { total: 5 },
  corpus_version: 7, engine_version: "x", cached: false,
};
global.fetch = async (url, opts) => {
  calls.push({ url, opts });
  const json = (status, body) => ({ status, ok: status < 400, json: async () => body, headers: { get: () => null } });
  if (url === "/v1/keys/redeem") return json(200, { api_key: "eqa_test" });
  if (url === "/v1/ask") return json(200, RESPONSE);
  if (url.startsWith("/v1/chunks/")) return json(200, { text: "Fiscal results. Operating income increased on revenue.", source_url: "https://sec.gov/b" });
  if (url.startsWith("/v1/facts/")) return json(200, { tag: "OperatingIncomeLoss", value: "1000000000", uom: "USD", fiscal_year: 2023, fiscal_period: "FY", form: "10-K", filed: "2023-11-01", accession: "a" });
  if (url === "/v1/feedback") return { status: 204, ok: true, json: async () => null, headers: { get: () => null } };
  return json(404, {});
};

const out = {};
const settle = () => new Promise((r) => setTimeout(r, 30));
(async () => {
  eval(fs.readFileSync(path.join(STATIC, "app.js"), "utf8"));
  out.gate_shown = !els.gate.hidden && els.app.hidden;
  els.code.value = "EQA-AAAA-BBBB";
  await els["gate-form"].fire("submit"); await settle();
  out.key_stored = store.edgarqa_key === "eqa_test" && els.gate.hidden && !els.app.hidden;
  out.examples = els.examples.children.length;
  els.q.value = "What was the margin?";
  await els["ask-form"].fire("submit"); await settle();
  out.answer_shown = !els.answer.hidden && els["answer-text"].textContent.includes("25.0%");
  out.cite_buttons = els["answer-text"].children[0].children.filter((c) => c.className === "cite").length;
  out.refusal_panel = !els.refusal.hidden && els.found.textContent.includes("f1") && els.missing.textContent.includes("m1");
  out.caveats = els["caveat-list"].textContent;
  const cite2 = els["answer-text"].children[0].children.filter((c) => c.className === "cite")[1];
  await cite2.listeners.click[0](); await settle();
  out.drawer_open = !els.drawer.hidden;
  const quote = els["drawer-body"].children.find((c) => c.tagName === "blockquote");
  out.quote_highlighted = !!quote && quote.children.some((c) => c.tagName === "mark" && c._text === "Operating income increased");
  const sent = () => calls.filter((c) => c.url === "/v1/feedback").map((c) => JSON.parse(c.opts.body));
  await els.up.fire("click"); await settle();
  out.click_saves_at_once = sent().length === 1 && sent()[0].rating === 1 && !("comment" in sent()[0]) && els["fb-msg"].textContent === "Saved. Thank you.";
  els.comment.value = "good";
  await els.comment.fire("change"); await settle();
  out.comment_updates = sent().length === 2 && sent()[1].comment === "good" && sent()[1].rating === 1 && sent()[1].request_id === sent()[0].request_id;
  await els.down.fire("click"); await settle();
  out.second_thumb_saves = sent().length === 3 && sent()[2].rating === -1;
  els.fq.value = "And for revenue?";
  await els["follow-form"].fire("submit"); await settle();
  const follow = JSON.parse(calls.filter((c) => c.url === "/v1/ask").pop().opts.body);
  out.follow_up_sends_previous = follow.previous.question === "What was the margin?" && follow.previous.plan.intent === "hybrid";
  out.auth_header = calls.filter((c) => c.url === "/v1/ask")[0].opts.headers.Authorization === "Bearer eqa_test";
  console.log(JSON.stringify(out));
})().catch((e) => { console.log(JSON.stringify({ crash: String(e && e.stack || e) })); process.exit(1); });
