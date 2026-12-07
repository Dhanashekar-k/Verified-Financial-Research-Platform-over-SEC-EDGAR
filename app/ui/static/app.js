/* The one-page UI. Text is inserted as text nodes only; the page never builds markup from data. */
(function () {
  "use strict";
  var E = window.EQA;
  var $ = function (id) { return document.getElementById(id); };

  var EXAMPLES = [
    { kind: "numeric", q: "What was Apple's operating margin in fiscal 2023?" },
    { kind: "text", q: "What risks does Nvidia describe about export controls?" },
    { kind: "numeric + text", q: "How did Microsoft's operating margin change from fiscal 2022 to 2023, and what drove it?" },
    { kind: "should refuse", q: "What will Tesla's stock price be next year?" }
  ];

  // The key lives in localStorage when allowed, else in memory for this page view.
  var memoryKey = null;
  function getKey() {
    try { return window.localStorage.getItem("edgarqa_key") || memoryKey; } catch (e) { return memoryKey; }
  }
  function setKey(k) {
    memoryKey = k;
    try { if (k) window.localStorage.setItem("edgarqa_key", k); else window.localStorage.removeItem("edgarqa_key"); } catch (e) { /* private mode */ }
  }

  var last = null;      // the previous turn: {question, plan, answer}; sent back with a follow-up
  var current = null;   // the response on screen
  var rating = 0;

  function show(el, on) { el.hidden = !on; }
  function clear(el) { while (el.firstChild) el.removeChild(el.firstChild); }
  function h(tag, text, cls) {
    var el = document.createElement(tag);
    if (text != null) el.textContent = text;
    if (cls) el.className = cls;
    return el;
  }

  async function call(path, opts) {
    var headers = { "Content-Type": "application/json" };
    var key = getKey();
    if (key) headers["Authorization"] = "Bearer " + key;
    var res = await fetch(path, Object.assign({ headers: headers }, opts || {}));
    var body = null;
    if (res.status !== 204) { try { body = await res.json(); } catch (e) { body = null; } }
    return { status: res.status, ok: res.ok, body: body, retryAfter: res.headers.get("Retry-After") };
  }

  function route() {
    show($("gate"), !getKey());
    show($("app"), !!getKey() && $("about").hidden);
  }

  // --- invite redemption ---------------------------------------------------------------------
  $("gate-form").addEventListener("submit", async function (ev) {
    ev.preventDefault();
    $("gate-msg").textContent = "";
    var r = await call("/v1/keys/redeem", { method: "POST", body: JSON.stringify({ invite_code: $("code").value }) });
    if (r.ok) { setKey(r.body.api_key); $("code").value = ""; route(); }
    else $("gate-msg").textContent = r.status === 429 ? "Too many attempts. Please wait a few minutes." : "That invite code is not valid.";
  });

  // --- asking --------------------------------------------------------------------------------
  EXAMPLES.forEach(function (ex) {
    var b = h("button", ex.q, "chip");
    b.type = "button";
    b.appendChild(h("small", ex.kind));
    b.addEventListener("click", function () { $("q").value = ex.q; updateCount(); ask(ex.q, false); });
    $("examples").appendChild(b);
  });
  function updateCount() { $("count").textContent = $("q").value.length + " / 500"; }
  $("q").addEventListener("input", updateCount);
  $("ask-form").addEventListener("submit", function (ev) { ev.preventDefault(); ask($("q").value, false); });
  $("follow-form").addEventListener("submit", function (ev) { ev.preventDefault(); ask($("fq").value, true); });
  $("new-q").addEventListener("click", function () {
    last = null; current = null; show($("answer"), false); $("q").value = ""; updateCount(); $("q").focus();
  });

  var stages = ["Reading your question and planning", "Looking up the filed numbers and passages", "Writing and checking the answer"];
  var stageTimer = null;
  function startProgress() {
    var i = 0;
    $("status").textContent = stages[0] + "...";
    show($("status"), true);
    stageTimer = setInterval(function () { i = Math.min(i + 1, stages.length - 1); $("status").textContent = stages[i] + "..."; }, 2500);
  }
  function stopProgress() { clearInterval(stageTimer); show($("status"), false); }

  async function ask(question, isFollowUp) {
    if (!question.trim()) return;
    show($("error"), false);
    document.querySelectorAll("#ask-btn, #follow-form button[type=submit]").forEach(function (b) { b.disabled = true; });
    startProgress();
    var body = E.buildRequest(question, isFollowUp ? last : null);
    try {
      var r = await call("/v1/ask", { method: "POST", body: JSON.stringify(body) });
      if (r.status === 401) { setKey(null); route(); }
      if (!r.ok) { $("error").textContent = E.describeError(r.status, r.body, r.retryAfter); show($("error"), true); return; }
      current = r.body;
      last = { question: question.trim(), plan: current.plan, answer: current.answer_markdown };
      renderAnswer(current);
      $("fq").value = "";
    } catch (e) {
      $("error").textContent = "The service could not be reached. Please check your connection and try again.";
      show($("error"), true);
    } finally {
      stopProgress();
      document.querySelectorAll("#ask-btn, #follow-form button[type=submit]").forEach(function (b) { b.disabled = false; });
    }
  }

  // --- the answer ----------------------------------------------------------------------------
  function appendInline(parent, text) {
    E.tokenize(text).forEach(function (tok) {
      if (tok.t === "text") parent.appendChild(document.createTextNode(tok.v));
      else if (tok.t === "bold") parent.appendChild(h("strong", tok.v));
      else {
        var b = h("button", "[" + tok.v + "]", "cite");
        b.type = "button";
        b.setAttribute("aria-label", "Open source " + tok.v);
        b.addEventListener("click", function () { openCitation(tok.v); });
        parent.appendChild(b);
      }
    });
  }

  function list(el, items) {
    clear(el);
    items.forEach(function (t) { el.appendChild(h("li", t)); });
  }

  function renderAnswer(r) {
    var box = $("answer-text");
    clear(box);
    E.blocks(r.answer_markdown).forEach(function (b) {
      if (b.type === "ul") {
        var ul = document.createElement("ul");
        b.items.forEach(function (t) { var li = document.createElement("li"); appendInline(li, t); ul.appendChild(li); });
        box.appendChild(ul);
      } else { var p = document.createElement("p"); appendInline(p, b.text); box.appendChild(p); }
    });

    var refused = !!r.refusal;
    var partial = refused && r.claims.length > 0;
    var banner = $("banner");
    if (refused && !partial) { banner.textContent = "The filings do not support an answer to this question."; show(banner, true); }
    else if (partial) { banner.textContent = "Only part of this question could be answered from the filings."; show(banner, true); }
    else if (r.verification && r.verification.status === "partially_verified") { banner.textContent = "Some claims failed an automatic check and were removed."; show(banner, true); }
    else show(banner, false);

    show($("refusal"), refused);
    if (refused) {
      var found = (r.refusal.found || []).slice();
      if (!found.length && r.claims.length) found = r.claims.map(function (c) { return c.text; });
      if (!found.length) found = ["Nothing in the filings that answers this."];
      list($("found"), [r.refusal.reason].concat(found));
      list($("missing"), (r.refusal.missing && r.refusal.missing.length) ? r.refusal.missing : ["No further detail was recorded."]);
    }
    show($("caveats"), (r.caveats || []).length > 0);
    list($("caveat-list"), r.caveats || []);

    var d = $("detail-list");
    clear(d);
    var rows = [
      ["Route", r.route.label + " (" + r.route.source + ")"],
      ["Checked by the verifier", r.verification ? r.verification.status + ", " + r.verification.claims_verified + " of " + r.verification.claims_total + " claims" : "not run"],
      ["Cost", "$" + r.usage.cost_usd.toFixed(4) + (r.cached ? " (cached answer)" : "")],
      ["Tokens", r.usage.input_tokens + " in, " + r.usage.output_tokens + " out, " + r.usage.llm_calls + " calls"],
      ["Latency", Object.keys(r.latency_ms).map(function (k) { return k + " " + r.latency_ms[k] + " ms"; }).join(", ")],
      ["Corpus / engine", String(r.corpus_version) + " / " + r.engine_version],
      ["Trace", r.trace_id]
    ];
    rows.forEach(function (row) { d.appendChild(h("dt", row[0])); d.appendChild(h("dd", row[1])); });

    rating = 0; $("comment").value = ""; show($("comment"), false); show($("send-fb"), false);
    $("fb-msg").textContent = ""; $("up").classList.remove("on"); $("down").classList.remove("on");
    show($("answer"), true);
    $("answer").scrollIntoView({ behavior: "smooth", block: "start" });
  }

  // --- citations -----------------------------------------------------------------------------
  function closeDrawer() { show($("drawer"), false); }
  $("drawer-close").addEventListener("click", closeDrawer);
  document.addEventListener("keydown", function (ev) { if (ev.key === "Escape") closeDrawer(); });

  function link(url, label) {
    var a = h("a", label);
    a.href = url; a.target = "_blank"; a.rel = "noopener noreferrer";
    return a;
  }

  async function openCitation(n) {
    var c = current && current.citations.filter(function (x) { return x.n === n; })[0];
    if (!c) return;
    var body = $("drawer-body");
    clear(body);
    $("drawer-title").textContent = "Source [" + n + "]";
    body.appendChild(h("p", c.label));
    var claim = current.claims[n - 1];
    if (claim && claim.verification) {
      var ok = claim.verification.action === "keep";
      body.appendChild(h("span", ok ? "checked: passed" : "checked: removed", "badge " + (ok ? "ok" : "bad")));
    } else {
      body.appendChild(h("span", current.verification ? "not individually checked" : "verifier not run", "badge"));
    }
    show($("drawer"), true);

    if (c.kind === "chunk") {
      body.appendChild(h("h3", c.section ? "Item " + c.section : "Filing text"));
      var bq = h("blockquote", "Loading the passage...");
      body.appendChild(bq);
      var r = await call("/v1/chunks/" + encodeURIComponent(c.chunk_id));
      clear(bq);
      if (r.ok && r.body.text) {
        var at = E.findQuote(r.body.text, c.quote);
        if (at) {
          bq.appendChild(document.createTextNode(r.body.text.slice(0, at.start)));
          bq.appendChild(h("mark", r.body.text.slice(at.start, at.end)));
          bq.appendChild(document.createTextNode(r.body.text.slice(at.end)));
        } else { bq.textContent = r.body.text; }
      } else { bq.textContent = c.quote || "The passage could not be loaded."; }
      if (c.source_url) body.appendChild(link(c.source_url, "Open on SEC.gov"));
    } else {
      var dl = document.createElement("dl");
      body.appendChild(dl);
      for (var i = 0; i < c.fact_ids.length; i++) {
        var f = await call("/v1/facts/" + c.fact_ids[i]);
        if (!f.ok) continue;
        var x = f.body;
        dl.appendChild(h("dt", x.tag));
        dl.appendChild(h("dd", E.formatValue(x.value, x.uom) + ", " + (x.fiscal_period === "FY" ? "FY" + x.fiscal_year : x.fiscal_period + " FY" + x.fiscal_year) + ", " + x.form + " filed " + x.filed + ", accession " + x.accession));
      }
      if (c.source_url) body.appendChild(link(c.source_url, "Open the filing on SEC.gov"));
    }
  }

  // --- feedback ------------------------------------------------------------------------------
  // A thumbs click saves at once. A comment updates the same record when it is sent or left.
  async function saveFeedback() {
    if (!current || !rating) return;
    var asked = current.request_id;
    var payload = { request_id: asked, rating: rating };
    if ($("comment").value.trim()) payload.comment = $("comment").value.trim();
    var ok = false;
    try { ok = (await call("/v1/feedback", { method: "POST", body: JSON.stringify(payload) })).ok; } catch (e) { ok = false; }
    if (current && current.request_id === asked) {
      $("fb-msg").textContent = ok ? (payload.comment ? "Saved with your comment. Thank you." : "Saved. Thank you.") : "Feedback could not be saved.";
    }
  }
  function pick(v) {
    rating = v;
    $("up").classList.toggle("on", v === 1); $("down").classList.toggle("on", v === -1);
    show($("comment"), true); show($("send-fb"), true);
    return saveFeedback();
  }
  $("up").addEventListener("click", function () { return pick(1); });
  $("down").addEventListener("click", function () { return pick(-1); });
  $("send-fb").addEventListener("click", saveFeedback);
  $("comment").addEventListener("change", saveFeedback);
  $("comment").addEventListener("keydown", function (ev) { if (ev.key === "Enter") { ev.preventDefault(); return saveFeedback(); } });

  // --- about ---------------------------------------------------------------------------------
  $("about-btn").addEventListener("click", function () { show($("about"), true); show($("app"), false); show($("gate"), false); });
  $("about-close").addEventListener("click", function () { show($("about"), false); route(); });

  updateCount();
  route();
})();
