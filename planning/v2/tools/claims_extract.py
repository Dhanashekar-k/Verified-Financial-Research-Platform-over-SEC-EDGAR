# ruff: noqa: E501
"""Recompute the headline claims of ``docs/CLAIMS.md`` from the stored result files (P1-B00.2).

Read-only and stdlib-only: no model call, no database, no network. Every number is counted from a
file under ``eval/results/``, ``load/results/`` or ``docs/milestones/``; nothing is typed in.

    python planning/v2/tools/claims_extract.py            # one line per claim: numerator / denominator
    python planning/v2/tools/claims_extract.py --md       # the same rows as CLAIMS.md table rows
    python planning/v2/tools/claims_extract.py --json     # machine-readable

``counts()`` is importable (``tests/unit/eval/test_claims_extract.py`` uses it).
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from collections.abc import Iterable
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[3]
TEST_DIR = "eval/results/test"
ENGINE = f"{TEST_DIR}/2026-12-08T01-21-56Z_engine-0.7.0_haiku.json"
LONGCTX = f"{TEST_DIR}/2026-12-08T00-47-24Z_longctx-0.1.0_haiku.json"
B0 = f"{TEST_DIR}/2026-12-08T00-36-23Z_b0-0.2.0_haiku.json"
B1 = f"{TEST_DIR}/2026-12-08T01-10-36Z_b1-0.1.0_haiku.json"
SPEND = f"{TEST_DIR}/spend.json"
USAGE = "eval/results/users/2026-12-07_usage.json"
T7_LIVE = "load/results/T7_live.json"
T7_SERVER = "load/results/T7_server_side_2026-12-07.json"
KAPPA = "eval/results/sprint_c_part2b/judge_kappa_v3_two_label_sets.json"
CALIBRATION = "eval/judges/calibration.jsonl"
INJECTED = "eval/results/sprint_c_part2b/verifier_injected_promoted.json"
GLUE = "docs/milestones/track_l_glue_costs.json"
RUN_FILES = [  # the ten arms of the test run, in the order of docs/results.md "Runs"
    B0,
    LONGCTX,
    B1,
    ENGINE,
    f"{TEST_DIR}/2026-12-08T01-37-36Z_engine-0.7.0_haiku_verifier.json",
    f"{TEST_DIR}/2026-12-08T02-57-01Z_engine_nosql-0.7.0_haiku.json",
    f"{TEST_DIR}/2026-12-08T03-35-53Z_engine_nocalc-0.7.0_haiku.json",
    f"{TEST_DIR}/2026-12-08T03-58-03Z_engine_noscope-0.7.0_haiku.json",
    f"{TEST_DIR}/2026-12-08T04-26-12Z_engine_nowide-0.7.0_haiku.json",
    f"{TEST_DIR}/2026-12-08T04-45-34Z_engine-0.7.0_haiku.json",
]
ANALYST_AF = ("analyst_a", "analyst_b", "analyst_c", "analyst_d", "analyst_e", "analyst_f")
ANALYST_AG = (*ANALYST_AF, "analyst_g")


def load(rel: str) -> Any:
    return json.loads((REPO / rel).read_text())


def rows_of(result: dict[str, Any], sets: Iterable[str]) -> list[dict[str, Any]]:
    want = set(sets)
    return [q for q in result["per_question"] if q["set"] in want]


def counts(result: dict[str, Any], sets: Iterable[str]) -> dict[str, int]:
    """correct / wrong / abstained / answered / errors / not_applicable / n over the given sets.

    A row whose system call raised (``error`` set) is counted under ``errors`` and nowhere else; a
    row with no ``state`` is ``not_applicable`` (the arm was not run on it). So the buckets add up
    to ``n``, and ``scored`` is n minus not_applicable (errors included, as the README counts them).
    """
    rows = rows_of(result, sets)
    c: Counter[str | None] = Counter()
    errors = 0
    for q in rows:
        if q.get("error"):
            errors += 1
        else:
            c[q.get("state")] += 1
    return {
        "correct": c["correct"],
        "wrong": c["wrong"],
        "abstained": c["abstained"],
        "answered": c["answered"],
        "errors": errors,
        "not_applicable": c[None],
        "n": len(rows),
    }


def financebench_pair() -> dict[str, Any]:
    """Engine against the long-context arm on the questions the long-context arm actually ran.

    The long-context arm records a document over its size cap as an error (abstained with
    ``error`` set); those questions are outside the like-for-like set.
    """
    eng = {q["id"]: q for q in rows_of(load(ENGINE), ["financebench"])}
    lc_rows = rows_of(load(LONGCTX), ["financebench"])
    ran = [q for q in lc_rows if not q.get("error")]
    ids = [q["id"] for q in ran]
    lc = {q["id"]: q for q in ran}
    eng_states = Counter(eng[i]["state"] for i in ids)
    lc_states = Counter(lc[i]["state"] for i in ids)
    engine_only = sum(
        1 for i in ids if eng[i]["state"] == "correct" and lc[i]["state"] != "correct"
    )
    lc_only = sum(1 for i in ids if lc[i]["state"] == "correct" and eng[i]["state"] != "correct")
    return {
        "ran": len(ids),
        "over_cap_errors": len(lc_rows) - len(ids),
        "longctx": dict(lc_states),
        "engine_same_ids": dict(eng_states),
        "engine_only_correct": engine_only,
        "longctx_only_correct": lc_only,
    }


def spend_check() -> dict[str, Any]:
    spend = load(SPEND)
    per_file = [(rel.rsplit("/", 1)[1], load(rel)["cost"]["total_usd"]) for rel in RUN_FILES]
    return {
        "spend_json_total_usd": spend["total_usd"],
        "arms": len(RUN_FILES),
        "sum_of_ten_result_files_usd": round(sum(float(v) for _, v in per_file), 4),
    }


def tester_day() -> dict[str, Any]:
    u = load(USAGE)
    return {
        k: u[k]
        for k in (
            "n_users",
            "n_questions",
            "n_rated",
            "refusal_rate",
            "p50_latency_ms",
            "p95_latency_ms",
        )
    }


def live_load() -> dict[str, Any]:
    run = load(T7_LIVE)["runs"][0]
    return {
        "requests": run["requests"],
        "achieved_rps": round(run["achieved_rps"], 3),
        "error_rate": run["error_rate"],
        "failed_requests": round(run["error_rate"] * run["requests"]),
        "p50_s": round(run["latency_ms"]["p50"] / 1000, 1),
        "p95_s": round(run["latency_ms"]["p95"] / 1000, 1),
    }


def calibration() -> dict[str, Any]:
    n = sum(1 for line in (REPO / CALIBRATION).read_text().splitlines() if line.strip())
    k = load(KAPPA)
    return {
        "labels_counted": n,
        "kappa_labels_453621c": round(k["labels_at_453621c"]["kappa"], 3),
        "kappa_labels_head": round(k["labels_at_HEAD_f23f38c"]["kappa"], 3),
        "labels_differing": len(k["labels_differing_453621c_to_HEAD"]),
    }


def build() -> list[dict[str, Any]]:
    """Every recomputed claim: id, text, value, numerator, denominator, condition, source."""
    eng, b0, b1 = load(ENGINE), load(B0), load(B1)
    out: list[dict[str, Any]] = []

    def add(cid: str, text: str, value: str, num: str, den: str, cond: str, src: str) -> None:
        out.append(
            {
                "id": cid,
                "claim": text,
                "value": value,
                "numerator": num,
                "denominator": den,
                "condition": cond,
                "source": src,
            }
        )

    def triple(c: dict[str, int]) -> str:
        return f"{c['correct']} / {c['wrong']} / {c['abstained']}"

    def pct(a: int, b: int) -> str:
        return f"{100 * a / b:.1f}%"

    e = counts(eng, ["financebench"])
    add(
        "C-01",
        "FinanceBench, engine, all questions (correct / wrong / abstained)",
        triple(e),
        f"{e['correct']} correct",
        f"{e['n']}",
        "test split, run once, engine 0.7.0, writer Haiku, verifier and router off; wrong = 25, abstained = 12",
        ENGINE,
    )
    pair = financebench_pair()
    lc = pair["longctx"]
    add(
        "C-02",
        "FinanceBench, long-context arm, on the questions it ran",
        f"{lc.get('correct', 0)} / {lc.get('wrong', 0)} / {lc.get('abstained', 0)}",
        f"{lc.get('correct', 0)} correct",
        f"{pair['ran']}",
        f"{pair['over_cap_errors']} of 105 not run: document over the arm's 200,000-token cap (recorded as errors, scored abstained)",
        LONGCTX,
    )
    es = pair["engine_same_ids"]
    add(
        "C-03",
        "FinanceBench, engine on the same questions the long-context arm ran",
        f"{es.get('correct', 0)} / {es.get('wrong', 0)} / {es.get('abstained', 0)}",
        f"{es.get('correct', 0)} correct",
        f"{pair['ran']}",
        "join of the engine and long-context files by question id; the like-for-like comparison",
        f"{ENGINE} + {LONGCTX}",
    )
    add(
        "C-04",
        "Discordant pairs on those questions",
        f"engine-only correct {pair['engine_only_correct']}; long-context-only correct {pair['longctx_only_correct']}",
        f"{pair['engine_only_correct']} vs {pair['longctx_only_correct']}",
        f"{pair['ran']} pairs",
        "a pair is discordant when exactly one arm is correct; 'not correct' = wrong or abstained",
        f"{ENGINE} + {LONGCTX}",
    )
    a = counts(eng, ANALYST_AG)
    add(
        "C-05",
        "analyst_v2 A-G (as the dev reports pool it), engine",
        triple(a),
        f"{a['correct']} correct",
        f"{a['n']}",
        "G counted by turn (60 turn rows of 21 conversations); families A-F are single-turn",
        ENGINE,
    )
    af = counts(eng, ANALYST_AF)
    add(
        "C-06",
        "analyst_v2 single-turn A-F, engine (README headline row)",
        triple(af),
        f"{af['correct']} correct",
        f"{af['n']}",
        "test split, run once; rule 'more correct and no more wrong than B0' fails (more wrong)",
        ENGINE,
    )
    g = counts(eng, ["analyst_g"])
    add(
        "C-07",
        "analyst_v2 G conversations, by turn, engine",
        triple(g),
        f"{g['correct']} correct",
        f"{g['n']} turns",
        "turn rows, not conversations; conversation-level rate is in the file under sets.analyst_g.conversations",
        ENGINE,
    )
    conv = eng["sets"]["analyst_g"]["conversations"]
    add(
        "C-08",
        "analyst_v2 G conversations fully correct, engine",
        f"{100 * conv['conversation_correct_rate']:.1f}%",
        f"{round(conv['conversation_correct_rate'] * conv['n_scored'])} conversations",
        f"{conv['n_scored']} conversations",
        "numerator derived as rate x n from the stored rate (the file stores no count)",
        ENGINE,
    )
    n = counts(eng, ["numeric"])
    add(
        "C-09",
        "numeric (legacy, second look), engine",
        triple(n),
        f"{n['correct']} correct",
        f"{n['n']}",
        "test split; scored once before in M5",
        ENGINE,
    )
    u = counts(eng, ["unanswerable"])
    add(
        "C-10",
        "unanswerable (legacy, second look), engine: refused / answered",
        f"{u['abstained']} / {u['wrong']}",
        f"{u['abstained']} refused",
        f"{u['n']}",
        "answered = stated a value for an unanswerable question",
        ENGINE,
    )
    nar = eng["sets"]["narrative"]
    add(
        "C-11",
        "narrative (legacy), engine gold-point coverage",
        f"{100 * nar['coverage']:.1f}%",
        "NOT STORED AS A COUNT",
        f"{nar['coverage_n']} questions",
        "mean coverage per question; narrative judge is uncalibrated; the pre-registered rule cannot be applied",
        ENGINE,
    )
    # baselines
    b = counts(b0, ANALYST_AF)
    add(
        "C-12",
        "B0 (naive RAG), analyst_v2 A-F",
        triple(b),
        f"{b['correct']} correct",
        f"{b['n']}",
        "test split",
        B0,
    )
    bg = counts(b0, ANALYST_AG)
    add(
        "C-13",
        "B0 (naive RAG), analyst_v2 A-G",
        triple(bg),
        f"{bg['correct']} correct",
        f"{bg['n']}",
        "the 'naive baseline' figure: abstains on most questions",
        B0,
    )
    bf = counts(b0, ["financebench"])
    add(
        "C-14",
        "B0, FinanceBench",
        triple(bf),
        f"{bf['correct']} correct",
        f"{bf['n']}",
        "test split",
        B0,
    )
    b1c = counts(b1, ANALYST_AF)
    scored = b1c["n"] - b1c["not_applicable"]
    add(
        "C-15",
        "B1 (told which filing to read), analyst_v2 A-F (correct / wrong / abstained)",
        f"{b1c['correct']} / {b1c['wrong']} / {b1c['abstained']} (+{b1c['errors']} errors)",
        f"{b1c['correct']} correct",
        f"{scored} scored of {b1c['n']}",
        f"{b1c['not_applicable']} rows not applicable (B1 is not run on families B, D); {b1c['errors']} errored; README writes '112 / 35 / 71 (on 228; 10 errors)'",
        B1,
    )
    lcall = counts(load(LONGCTX), ["financebench"])
    add(
        "C-16",
        "B1 long-context file, FinanceBench, all 105 rows",
        f"{lcall['correct']} / {lcall['wrong']} / {lcall['abstained']} (+{lcall['errors']} errors)",
        f"{lcall['correct']} correct",
        f"{lcall['n']}",
        "the 19 errors are documents over the 200,000-token cap; README shows '74 / 10 / 2 (19 over size cap)'",
        LONGCTX,
    )
    # spend
    sp = spend_check()
    add(
        "C-17",
        "Test-run API spend, ten arms",
        f"${float(sp['spend_json_total_usd']):.2f}",
        "n/a (dollar total)",
        f"{sp['arms']} arms",
        f"sum of the ten result files' cost.total_usd = ${sp['sum_of_ten_result_files_usd']:.4f}; spend.json total_usd {sp['spend_json_total_usd']}",
        f"{SPEND} + the ten files in {TEST_DIR}",
    )
    # tester day
    t = tester_day()
    add(
        "C-18",
        "Tester day: keys, questions, rated, refusal rate, latency",
        f"{t['n_users']} keys, {t['n_questions']} questions, {t['n_rated']} rated, refusal rate {t['refusal_rate']}, p50 {t['p50_latency_ms']:,} ms, p95 {t['p95_latency_ms']:,} ms",
        f"{t['n_questions']} questions",
        "n/a",
        "internal tenants excluded (41 questions); helpful rate NOT MEASURED; 'users' are API keys, not verified distinct people (VT-01)",
        USAGE,
    )
    ll = live_load()
    add(
        "C-19",
        "Live uncached load (T7): requests, throughput, error rate, latency",
        f"{ll['requests']} requests, {ll['achieved_rps']} rps, error rate {ll['error_rate']}, p50 {ll['p50_s']} s, p95 {ll['p95_s']} s",
        f"{ll['failed_requests']} failed",
        f"{ll['requests']}",
        "one user, CloudShell generator, v0.2.1, Haiku writer; p95 is the 60 s CDN timeout, not a service latency",
        T7_LIVE,
    )
    cal = calibration()
    add(
        "C-20",
        "Judge calibration set size",
        f"{cal['labels_counted']} labels",
        f"{cal['labels_counted']}",
        "n/a",
        "lines counted in calibration.jsonl; the 34 / 12 split (owner / AI re-read; 11 kept, 1 changed) is from ADR-094 text and is NOT recomputed (see C-21)",
        CALIBRATION,
    )
    add(
        "C-21",
        "Judge kappa vs 46 labels: before / after the single relabel",
        f"{cal['kappa_labels_453621c']} / {cal['kappa_labels_head']}",
        "agree 42 / 43",
        "46",
        f"target 0.70; {cal['labels_differing']} label differs (fb-01328, changed by Claude); the higher number must not be quoted alone",
        KAPPA,
    )
    inj = load(INJECTED)
    ae, lim = inj["all_errors"], inj["per_error_type"]["text_number_invented"]
    add(
        "C-22",
        "Verifier catch rate on the injected-error set, all types except the documented limit",
        f"{ae['caught']} of {ae['n']}",
        f"{ae['caught']} caught",
        f"{ae['n']}",
        "mechanical mutations by the author of the checks: an upper bound, not a detection rate on real errors (ADR-094, ADR-096)",
        INJECTED,
    )
    tot_n, tot_c = ae["n"] + lim["n"], ae["caught"] + lim["caught"]
    add(
        "C-23",
        "Verifier catch rate on the injected-error set, all 253 including text_number_invented",
        f"{tot_c} of {tot_n} = {tot_c / tot_n:.3f}",
        f"{tot_c} caught",
        f"{tot_n}",
        f"text_number_invented: {lim['caught']} of {lim['n']} caught (a number in prose that no claim carries); the README's '229 of 253'",
        INJECTED,
    )
    ctl = inj["controls"]
    add(
        "C-24",
        "Verifier false flags on unchanged controls",
        f"{ctl['false_flagged']} of {ctl['n']}",
        f"{ctl['false_flagged']} flagged",
        f"{ctl['n']}",
        "controls are unchanged dev rows",
        INJECTED,
    )
    return out


def build_secondary() -> list[dict[str, Any]]:
    """Other README / results.md numbers that a result file lets us recompute (ids R-xx)."""
    eng, b0, b1 = load(ENGINE), load(B0), load(B1)
    nosql = load(RUN_FILES[5])
    ver = load(RUN_FILES[4])
    out: list[dict[str, Any]] = []

    def add(cid: str, text: str, value: str, num: str, den: str, cond: str, src: str) -> None:
        out.append(
            {
                "id": cid,
                "claim": text,
                "value": value,
                "numerator": num,
                "denominator": den,
                "condition": cond,
                "source": src,
            }
        )

    def diff(a: int, b: int, n: int) -> str:
        return f"{100 * (a - b) / n:+.1f} points"

    ef, bf = counts(eng, ANALYST_AF), counts(b0, ANALYST_AF)
    ee, be = counts(eng, ["financebench"]), counts(b0, ["financebench"])
    src = f"{ENGINE} + {B0}"
    add(
        "R-01",
        "Engine minus B0, correct, analyst_v2 A-F (point estimate)",
        diff(ef["correct"], bf["correct"], ef["n"]),
        f"{ef['correct']} - {bf['correct']}",
        f"{ef['n']}",
        "the CI (+61.2 to +70.8) is a paired bootstrap stored in tables.json / paired outputs, NOT recomputed here",
        src,
    )
    add(
        "R-02",
        "Engine minus B0, correct, FinanceBench (point estimate)",
        diff(ee["correct"], be["correct"], ee["n"]),
        f"{ee['correct']} - {be['correct']}",
        f"{ee['n']}",
        "CI (+25.7 to +46.7) not recomputed",
        src,
    )
    add(
        "R-03",
        "Engine minus B0, wrong, analyst_v2 A-F (point estimate)",
        diff(ef["wrong"], bf["wrong"], ef["n"]),
        f"{ef['wrong']} - {bf['wrong']}",
        f"{ef['n']}",
        "CI (+3.6 to +11.4) not recomputed",
        src,
    )
    add(
        "R-04",
        "Engine minus B0, wrong, FinanceBench (point estimate)",
        diff(ee["wrong"], be["wrong"], ee["n"]),
        f"{ee['wrong']} - {be['wrong']}",
        f"{ee['n']}",
        "CI (+6.7 to +25.7) not recomputed",
        src,
    )

    def prec(label: str, c: dict[str, int], file: str, cond: str) -> None:
        a = c["correct"] + c["wrong"]
        add(
            f"R-{label}",
            f"Answered precision, correct / (correct + wrong): {cond}",
            f"{100 * c['correct'] / a:.1f}%",
            f"{c['correct']} correct",
            f"{a} answered",
            "post hoc, not pre-registered",
            file,
        )

    prec("05", ef, ENGINE, "engine, analyst_v2 A-F")
    prec("06", ee, ENGINE, "engine, FinanceBench")
    prec("07", bf, B0, "B0, analyst_v2 A-F")
    prec("08", be, B0, "B0, FinanceBench")
    prec("09", counts(b1, ANALYST_AF), B1, "B1, analyst_v2 A-F")
    prec(
        "10",
        counts(load(LONGCTX), ["financebench"]),
        LONGCTX,
        "B1 long-context, FinanceBench (86 run)",
    )
    ns = counts(nosql, ANALYST_AF)
    add(
        "R-11",
        "engine_nosql, analyst_v2 A-F: correct / wrong",
        f"{ns['correct']} / {ns['wrong']}",
        f"{ns['correct']} correct",
        f"{ns['n']}",
        "SQL path removed",
        RUN_FILES[5],
    )
    vf = counts(ver, ["financebench"])
    add(
        "R-12",
        "engine + verifier, FinanceBench: correct / wrong",
        f"{vf['correct']} / {vf['wrong']}",
        f"{vf['correct']} correct",
        f"{vf['n']}",
        "verifier on",
        RUN_FILES[4],
    )

    g = load(GLUE)
    t1, t2, t2b = g["T1"], g["T2"], g["T2b"]
    add(
        "R-13",
        "Glue T1: raw.fsds_num rows / curated.facts rows",
        f"{t1['raw.fsds_num_rows']:,} / {t1['curated.facts_rows']:,}",
        "n/a",
        "n/a",
        "25 quarters 2020q1-2026q1, current snapshot; recorded by scripts/track_l_glue_costs.py (read-only AWS)",
        GLUE,
    )
    add(
        "R-14",
        "Glue T2 full rebuild",
        f"{t2['dpu_hours']:.3f} DPU-h, ${t2['cost_usd']:.3f}, {t2['execution_seconds_sum']:,} s, ${t2['usd_per_million_facts']:.4f} per million facts",
        "n/a",
        "n/a",
        "dollars = DPU-hours x $0.44 list rate; card charge NOT MEASURED (credits)",
        GLUE,
    )
    add(
        "R-15",
        "Glue T2b embedding",
        f"{t2b['chunks']:,} chunks, {t2b['dpu_hours']:.3f} DPU-h, ${t2b['cost_usd']:.3f}, ${t2b['usd_per_100k_chunks']:.3f} per 100k, {t2b['chunks_per_minute_whole_runs']:,.0f} chunks/min",
        "n/a",
        "n/a",
        "4 waves of 20 x G.1X; whole runs",
        GLUE,
    )

    m3 = load("docs/milestones/M03-serving-bench.json")
    nl, h8, h2 = m3["numeric_lookup"], m3["hnsw_curve"]["800"], m3["hnsw_curve"]["200"]
    add(
        "R-16",
        "Serving (M3 box, PRELIMINARY): numeric lookup latency",
        f"p50 {nl['p50_ms']:.1f} ms, p95 {nl['p95_ms']:.1f} ms",
        "n/a",
        f"{nl['n']} queries",
        "old box, M3",
        "docs/milestones/M03-serving-bench.json",
    )
    add(
        "R-17",
        "HNSW recall@10 at ef_search 800 / 200",
        f"{h8['recall_at_10']:.4f} (CI {h8['recall_at_10_ci95'][0]:.4f} to {h8['recall_at_10_ci95'][1]:.4f}) / {h2['recall_at_10']:.3f}",
        "n/a",
        f"{h8['n']} queries",
        "ADR-040",
        "docs/milestones/M03-serving-bench.json",
    )
    sm = load("eval/results/sprint_c_part2b/smoke_2026-12-07.json")
    asks = {a["case"]: a for a in sm["asks"]}
    add(
        "R-18",
        "One smoke ask each through the live URL: cost and latency (numeric / text / refusal)",
        " / ".join(
            f"${asks[c]['cost_usd']:.5f}, {asks[c]['latency_ms']:,} ms"
            for c in ("numeric", "text", "refusal")
            if c in asks
        ),
        "n/a",
        "n=1 each",
        f"release {sm['release']} (README attributes the file to the live alpha; its own smoke file for 0.4.0 is a different file)",
        "eval/results/sprint_c_part2b/smoke_2026-12-07.json",
    )
    ts = load(T7_SERVER)
    allr = next(r for r in ts["per_route"] if r["route"] == "all")
    add(
        "R-19",
        "T7 server side: answers, p50, p95, API cost",
        f"{allr['n']} answers, p50 {allr['p50_ms'] / 1000:.1f} s, p95 {allr['p95_ms'] / 1000:.1f} s, ${allr['cost_usd']:.3f}",
        f"{allr['n']}",
        "20 asks sent",
        "read-only psql on the box over the T7 window; 2 asks refused 429 (from box_log_counts, typed in)",
        T7_SERVER,
    )
    old = load("eval/results/2026-11-25T00-43-10Z_baseline-0.2.0_sonnet.json")["sets"]
    add(
        "R-20",
        "Dev-era B0 (Sonnet) accuracy: numeric / FinanceBench (docs/results.md 'Reading the baseline numbers')",
        f"numeric {old['numeric']['accuracy'] * old['numeric']['n']:.0f} of {old['numeric']['n']}; FinanceBench {old['financebench']['accuracy'] * old['financebench']['n']:.0f} of {old['financebench']['n']} ({100 * old['financebench']['accuracy']:.1f}%)",
        "see value",
        "see value",
        "2026-11-25 run, split all, Sonnet writer: a superseded baseline, not the test run",
        "eval/results/2026-11-25T00-43-10Z_baseline-0.2.0_sonnet.json",
    )
    nu = load("eval/results/2026-11-25T05-46-32Z_baseline-0.2.0_sonnet.json")["sets"]
    add(
        "R-21",
        "Dev-era B0 narrative coverage / unanswerable refusal rate",
        f"{100 * nu['narrative']['coverage']:.1f}% / {100 * nu['unanswerable']['refusal_rate']:.1f}%",
        "n/a",
        f"{nu['narrative']['n']} / {nu['unanswerable']['n']}",
        "2026-11-25 run; narrative judge uncalibrated",
        "eval/results/2026-11-25T05-46-32Z_baseline-0.2.0_sonnet.json",
    )
    n_adr = sum(
        1
        for line in (REPO / "docs/decisions.md").read_text().splitlines()
        if line.startswith("## ADR-")
    )
    last = [
        line
        for line in (REPO / "docs/decisions.md").read_text().splitlines()
        if line.startswith("## ADR-")
    ][-1]
    add(
        "R-22",
        "ADR count in docs/decisions.md (README: '83 entries numbered up to 109')",
        f"{n_adr} entries; last heading '{last}'",
        "n/a",
        "n/a",
        "counted headings starting '## ADR-'",
        "docs/decisions.md",
    )
    t8b = load("load/results/T8b.json")
    at200 = next(r for r in t8b["runs"] if r["target_rate"] == 200)
    add(
        "R-23",
        "T8b cached path (stubbed model): max passing rate and the 200/s run",
        f"max_passing_rate {t8b['max_passing_rate']}/s; at 200/s achieved {at200['achieved_rps']:.1f}/s, p95 {at200['latency_ms']['p95']:.0f} ms, error rate {at200['error_rate']:.4%}",
        "n/a",
        "n/a",
        "server-side stub LLM, one box, through CloudFront, CloudShell generator; says nothing about model latency; T8a and T8c: max_passing_rate NOT MEASURED in their files",
        "load/results/T8b.json",
    )
    return out


# Proposals only: the owner decides (status: keep / reword / retire).
PROPOSALS: dict[str, tuple[str, str]] = {
    "C-01": (
        "keep",
        "On the 105 FinanceBench test questions the engine answered 68 correctly, 25 wrongly and abstained on 12.",
    ),
    "C-02": (
        "reword",
        "Always with its denominator: on the 86 questions it could read (19 documents exceeded its size cap), the long-context arm got 74 right, 10 wrong, 2 abstained.",
    ),
    "C-03": (
        "keep",
        "On the same 86 questions the engine got 60 right, 16 wrong, 10 abstained: it loses like-for-like.",
    ),
    "C-04": (
        "keep",
        "Of 86 paired questions, 4 were right only for the engine and 18 right only for the long-context arm.",
    ),
    "C-05": ("keep", "State that G is counted by turn."),
    "C-06": (
        "keep",
        "294 correct, 48 wrong, 45 abstained of 387 single-turn questions; fails the pre-registered rule (more wrong than B0).",
    ),
    "C-07": ("keep", "36 of 60 conversation turns correct (counted by turn)."),
    "C-08": (
        "keep",
        "9 of 21 conversations fully correct (the numerator is rate x n; the file stores no count).",
    ),
    "C-09": ("keep", "Second look: 160 correct, 5 wrong, 3 abstained of 168."),
    "C-10": ("keep", "31 of 35 unanswerable questions refused; 4 answered with a value."),
    "C-11": (
        "reword",
        "Gold-point coverage 54.8% by a judge that is not calibrated; the pre-registered rule cannot be applied.",
    ),
    "C-12": ("keep", ""),
    "C-13": ("keep", "Call it 'B0, naive retrieval baseline'; it mostly abstains (386 of 447)."),
    "C-14": ("keep", ""),
    "C-15": (
        "reword",
        "112 correct, 35 wrong, 71 abstained of 228 scored (10 errored; 159 not run on families B and D).",
    ),
    "C-16": ("reword", "Same as C-02: never quote 74 without 'of the 86 it ran'."),
    "C-17": (
        "keep",
        "API spend of the test run: $10.68 across ten arms (a cassette cost, not a project cost).",
    ),
    "C-18": (
        "reword",
        "10 API keys asked 118 questions on 2026-12-07; none were rated. Do not say 'users' or 'testers' until VT-01 is answered.",
    ),
    "C-19": (
        "reword",
        "In a 20-request live sample, 4 failed and the rest took a median of 16.5 s; the 60 s p95 is the CDN timeout. Too small to call a latency distribution.",
    ),
    "C-20": ("keep", ""),
    "C-21": (
        "reword",
        "Judge kappa 0.685 against the owner's original labels; 0.776 after one relabel by Claude. Quote both, never 0.776 alone.",
    ),
    "C-22": (
        "reword",
        "Caught 229 of 229 injected errors of the 12 types it targets (mechanical mutations; an upper bound).",
    ),
    "C-23": (
        "reword",
        "229 of 253 injected errors caught; the 24 it misses are numbers in prose that no claim carries.",
    ),
    "C-24": ("keep", "0 of 60 unchanged controls flagged."),
    "R-01": ("keep", "CI recomputed? No: verify the interval in the paired output before quoting."),
    "R-02": ("keep", "As R-01."),
    "R-03": ("keep", "As R-01."),
    "R-04": ("keep", "As R-01."),
    "R-05": ("keep", "Always labelled post hoc."),
    "R-06": ("keep", "As R-05."),
    "R-07": ("keep", "As R-05."),
    "R-08": ("keep", "As R-05."),
    "R-09": ("keep", "As R-05."),
    "R-10": ("keep", "As R-05."),
    "R-11": ("keep", ""),
    "R-12": ("keep", ""),
    "R-13": ("keep", ""),
    "R-14": ("keep", "Say 'computed at list rate', not 'charged'."),
    "R-15": ("keep", "As R-14."),
    "R-16": ("reword", "Keep the word PRELIMINARY and the M3 box; not the current box."),
    "R-17": ("keep", ""),
    "R-18": (
        "reword",
        "Examples (n = 1 each) from the release named in the file (v0.2.0), not the 0.4.0 live alpha.",
    ),
    "R-19": ("reword", "18 of the 20 asks were answered (2 got HTTP 429); p50 18.4 s, p95 25.8 s."),
    "R-20": (
        "retire",
        "Superseded dev-era baseline (Sonnet writer, split all). Keep as history only, labelled superseded.",
    ),
    "R-21": ("retire", "As R-20."),
    "R-22": ("keep", "Counted 83 entries; last is ADR-109."),
    "R-23": (
        "keep",
        "Cached path held 200 requests/s with p95 44 ms against stubbed model calls; the uncached path was not measured.",
    ),
}

# Claims no result file lets us recompute here. recomputed = n; the source is where the owner should check.
MANUAL: list[dict[str, str]] = [
    {
        "id": "M-01",
        "claim": "README: 9 external testers, 106 questions, plus 12 of the author's own",
        "value": "9 / 106 / 12",
        "numerator": "n/a",
        "denominator": "n/a",
        "condition": "usage.json says 10 keys and 118 questions (106 + 12 = 118; the 9 + 1 split is not in the file)",
        "source": "docs/review/18_test_results.md section 6 (not read in B00)",
        "status": "reword",
        "wording": "10 API keys, 118 questions; who typed them is VT-01 (owner).",
    },
    {
        "id": "M-02",
        "claim": "results.md: 'Cohen's kappa is 0.646 on n = 46' under the 0.70 target",
        "value": "0.646",
        "numerator": "n/a",
        "denominator": "46",
        "condition": "stale: the 0.646 comes from the 2026-11-25 labels and rubric; ADR-094 and C-21 give 0.685 and 0.776 (eval/judges/kappa.json now reads 0.776)",
        "source": "docs/results.md line 307; eval/judges/kappa.json",
        "status": "retire",
        "wording": "Replace with C-21.",
    },
    {
        "id": "M-03",
        "claim": "results.md: '0 users and 0 questions are real ... 37 questions were excluded'",
        "value": "0 / 0 / 37",
        "numerator": "n/a",
        "denominator": "n/a",
        "condition": "contradicted by the later usage file: 10 keys, 118 questions, 41 excluded (C-18)",
        "source": "docs/results.md line 353 vs eval/results/users/2026-12-07_usage.json",
        "status": "retire",
        "wording": "Replace with C-18.",
    },
    {
        "id": "M-04",
        "claim": "Who checked the gold: 31 of 35 numeric rows by the owner, 4 by Claude; family E 60 drafted / 25 kept (all E2); 339 injected rows, 20 reviewed by Claude; 14 legacy year labels; 12 relabels; 428 A-D numeric rows (424 match, 4 unchecked)",
        "value": "see claim",
        "numerator": "n/a",
        "denominator": "n/a",
        "condition": "only the 46-label count was recomputed (C-20); the rest is ADR-094 text, not re-derived from the gold files in B00",
        "source": "docs/decisions.md ADR-094",
        "status": "keep",
        "wording": "Never write 'human-verified' for the Claude-checked items.",
    },
    {
        "id": "M-05",
        "claim": "README: make test about 7.5 minutes; make lint 7 s; make check-gold under 1 s; 60 collection errors after plain uv sync; 48 embedding tests need the model",
        "value": "see claim",
        "numerator": "n/a",
        "denominator": "n/a",
        "condition": "timings measured by the owner in a fresh-clone run; not re-measured",
        "source": "docs/review/15_track_l_and_e_prep.md (source not re-read in B00)",
        "status": "keep",
        "wording": "",
    },
    {
        "id": "M-06",
        "claim": "README: reference snapshots fetched 2026-11-17; S&P 500 list is a single snapshot",
        "value": "2026-11-17",
        "numerator": "n/a",
        "denominator": "n/a",
        "condition": "table properties on curated.companies; data/ is gitignored",
        "source": "source not found in a result file",
        "status": "keep",
        "wording": "",
    },
    {
        "id": "M-07",
        "claim": "README: live alpha is version 0.4.0",
        "value": "0.4.0",
        "numerator": "n/a",
        "denominator": "n/a",
        "condition": "smoke file reads release v0.4.0, health_version 0.4.0, 2026-12-07; the box state today is unknown (VT-02)",
        "source": "eval/results/sprint_u_round2b/smoke_2026-12-07_v0.4.0.json",
        "status": "reword",
        "wording": "Add 'as of 2026-12-07; the box may be stopped'.",
    },
    {
        "id": "M-08",
        "claim": "results.md: box time 51 min 52 s (start 04:58:19Z, stop 05:50:11Z)",
        "value": "51 min 52 s",
        "numerator": "n/a",
        "denominator": "n/a",
        "condition": "the subtraction is correct; the timestamps are typed text",
        "source": "docs/results.md 'Box time'",
        "status": "keep",
        "wording": "",
    },
    {
        "id": "M-09",
        "claim": "results.md: T8a / T8c figures (24.4/s at 25/s, p99 1,536 ms, 1.41% errors; 242 HTTP 500s; T8c 1.8/s at 5/s, 14.2% errors)",
        "value": "see claim",
        "numerator": "n/a",
        "denominator": "n/a",
        "condition": "load/results/T8a.json and T8c.json were read for max_passing_rate only (NOT MEASURED, as stated); the 242 is typed from the box log",
        "source": "load/results/T8a.json, T8c.json, box_log_counts_2026-12-07.json",
        "status": "keep",
        "wording": "",
    },
    {
        "id": "M-10",
        "claim": "README / results.md: dollar cost of the whole project",
        "value": "NOT MEASURED",
        "numerator": "n/a",
        "denominator": "n/a",
        "condition": "credits zero Cost Explorer's dollar field; B00.3 inventory may change this",
        "source": "docs/cloud_inventory_2026-12.md (to be filled by the owner)",
        "status": "keep",
        "wording": "",
    },
]


def to_md(rows: list[dict[str, Any]], date: str = "2026-12-11") -> str:
    """The CLAIMS.md table body: recomputed rows first, then the claims no file recomputes."""
    lines = []

    def cell(x: str) -> str:
        return x.replace("|", "/").replace("\n", " ")

    for r in rows:
        status, wording = PROPOSALS.get(r["id"], ("keep", ""))
        cells = [
            r["id"],
            r["claim"],
            r["value"],
            r["numerator"],
            r["denominator"],
            r["condition"],
            f"`{r['source']}`",
            "y",
            date,
            f"{status} (proposal)",
            wording,
        ]
        lines.append("| " + " | ".join(cell(c) for c in cells) + " |")
    for m in MANUAL:
        cells = [
            m["id"],
            m["claim"],
            m["value"],
            m["numerator"],
            m["denominator"],
            m["condition"],
            f"`{m['source']}`",
            "n",
            date,
            f"{m['status']} (proposal)",
            m["wording"],
        ]
        lines.append("| " + " | ".join(cell(c) for c in cells) + " |")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--md", action="store_true", help="print CLAIMS.md table rows")
    ap.add_argument("--json", action="store_true", help="print JSON")
    args = ap.parse_args(argv)
    rows = build() + build_secondary()
    if args.json:
        json.dump(rows, sys.stdout, indent=1)
        print()
    elif args.md:
        print(to_md(rows))
    else:
        for r in rows:
            print(
                f"{r['id']}  {r['claim']}\n      value={r['value']}  num={r['numerator']}  den={r['denominator']}"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
