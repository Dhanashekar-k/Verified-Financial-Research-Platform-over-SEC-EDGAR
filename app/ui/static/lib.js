/* Pure helpers of the UI (no DOM): tested with node in tests/unit/api/test_ui_lib.py. */
(function (root) {
  "use strict";

  /* Split a line into text, **bold** and [n] citation tokens. Nothing is ever HTML. */
  function tokenize(text) {
    var out = [];
    var re = /(\*\*[^*]+\*\*|\[\d+\])/g;
    var last = 0, m;
    while ((m = re.exec(text)) !== null) {
      if (m.index > last) out.push({ t: "text", v: text.slice(last, m.index) });
      var tok = m[0];
      if (tok.charAt(0) === "[") out.push({ t: "cite", v: parseInt(tok.slice(1, -1), 10) });
      else out.push({ t: "bold", v: tok.slice(2, -2) });
      last = m.index + tok.length;
    }
    if (last < text.length) out.push({ t: "text", v: text.slice(last) });
    return out;
  }

  /* Paragraphs (blank-line separated) and "- " lists. */
  function blocks(markdown) {
    var out = [];
    String(markdown || "").split(/\n{2,}/).forEach(function (chunk) {
      var lines = chunk.split("\n").filter(function (l) { return l.trim() !== ""; });
      if (!lines.length) return;
      if (lines.every(function (l) { return /^\s*[-*] /.test(l); })) {
        out.push({ type: "ul", items: lines.map(function (l) { return l.replace(/^\s*[-*] /, ""); }) });
      } else {
        out.push({ type: "p", text: lines.join(" ") });
      }
    });
    return out;
  }

  /* Where `quote` sits in `text`, ignoring differences in whitespace: {start, end} or null. */
  function findQuote(text, quote) {
    if (!text || !quote) return null;
    var map = [], flat = "", prevSpace = true;
    for (var i = 0; i < text.length; i++) {
      var ch = text.charAt(i);
      if (/\s/.test(ch)) {
        if (!prevSpace) { flat += " "; map.push(i); }
        prevSpace = true;
      } else { flat += ch; map.push(i); prevSpace = false; }
    }
    var q = quote.replace(/\s+/g, " ").trim();
    var at = flat.indexOf(q);
    if (at < 0 || !q) return null;
    return { start: map[at], end: map[at + q.length - 1] + 1 };
  }

  /* A reported value for the drawer: USD with separators, shares and ratios plain. */
  function formatValue(value, uom) {
    var n = Number(value);
    if (!isFinite(n)) return String(value);
    var abs = Math.abs(n);
    if (uom === "USD") {
      var s = abs >= 1e9 ? (abs / 1e9).toFixed(2) + " billion" : abs >= 1e6 ? (abs / 1e6).toFixed(1) + " million" : abs.toLocaleString("en-US");
      return (n < 0 ? "-$" : "$") + s;
    }
    return n.toLocaleString("en-US", { maximumFractionDigits: 4 }) + (uom ? " " + uom : "");
  }

  /* The body of POST /v1/ask. `last` is the previous turn the page kept (stateless follow-ups):
     the server keeps no conversation, so the question and its plan travel with the request. */
  function buildRequest(question, last) {
    var body = { question: question.trim() };
    if (last && last.question) {
      body.previous = { question: last.question };
      if (last.plan) body.previous.plan = last.plan;
      if (last.answer) body.previous.answer = String(last.answer).slice(0, 4000);
    }
    return body;
  }

  /* A friendly sentence for an error response (problem+json); never a stack trace. */
  function describeError(status, body, retryAfter) {
    var code = body && body.code;
    if (status === 401) return "Your invite key was not accepted. Please enter your invite code again.";
    if (code === "rate_limited") return "That was a lot of questions in a short time. Please wait " + (retryAfter || "a little") + " seconds.";
    if (code === "daily_cap_reached") return (body && body.detail) || "You have used today's questions. Try again tomorrow.";
    if (code === "spend_cap_reached") return "The service has reached its daily budget for answers. Please try again tomorrow.";
    if (code === "invalid_question") return (body && body.detail) || "That question could not be read.";
    if (code === "busy") return "The service is busy. Please try again in a moment.";
    return "Something went wrong on our side" + (body && body.request_id ? " (reference " + body.request_id + ")" : "") + ". Please try again.";
  }

  var api = { tokenize: tokenize, blocks: blocks, findQuote: findQuote, formatValue: formatValue, buildRequest: buildRequest, describeError: describeError };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.EQA = api;
})(typeof window !== "undefined" ? window : this);
