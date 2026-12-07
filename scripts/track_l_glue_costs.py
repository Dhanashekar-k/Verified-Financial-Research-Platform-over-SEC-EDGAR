"""Track L: T1, T2, T2b computed from the RECORDED Glue job runs of M1 to M3 (not re-runs).

    eval "$(aws configure export-credentials --profile edgarqa --format env)"
    export AWS_REGION=us-east-2
    unset AWS_PROFILE
    python scripts/track_l_glue_costs.py --out docs/milestones/track_l_glue_costs.json

Everything here is read-only: `glue:GetJobRuns`, Cost Explorer (us-east-1 endpoint), `s3:ListBucket`
and Athena SELECTs over Iceberg metadata. Nothing starts a run.

  cost of a run = max(DPUSeconds, 60 x DPUs) / 3600 x rate in infra/pricing/glue.yaml (billed per
  second, one-minute minimum), the same functions as pipelines/cloud/job_metrics.py.

The records in docs/milestones/job-metrics/ are the input. Each is compared with a fresh GetJobRun
(state and DPUSeconds must match), every Glue run in the account is listed so a run without a record
shows up, and the per-day DPU-hours are compared with Cost Explorer's `UsageQuantity` for
USE2-ETL-DPU-Hour. Cost allocation tags cannot be activated in this account (member account of an
Organization), so the cross-check is by usage type and UTC day, not by tag; that is recorded in the
output. A figure that could not be read is the string NOT MEASURED.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import time
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import boto3

from pipelines.cloud.job_metrics import billed_dpu_seconds, cost_usd, load_rate

NOT_MEASURED = "NOT MEASURED"
RECORDS = Path("docs/milestones/job-metrics")
BUCKET = "edgarqa-lake-019593222039"
WORKGROUP = "edgarqa"

# Pinned runs: the full-history rebuild (T2) and the four embedding waves of the served run (T2b).
T2_RUNS = {
    "edgarqa-fsds-to-iceberg": "jr_53d15c9a6d5f4780cf53c1181c2f7d42caa2014808ef05701393c87eaefd1627",  # noqa: E501
    "edgarqa-normalize-facts": "jr_0882a5887e8eb5455ba27811b8f9e8e3b89323a87f5a2a4f498a8d8a980f6c6e",  # noqa: E501
}
T2B_RUNS = [
    "jr_e3ee826605df6057de42b4a4da69aaeeb37aa357a82c194e297507fa58a83922",  # wave 1
    "jr_d3e472e5ed1d037550de55f5aa590d58df8975eb5c889ba70bb783f6b00d5a22",  # wave 2
    "jr_92cfccf3f2d93fb398bffbc4b791ac0f86ab9778b6d322eea9069832b0fe8079",  # wave 3
    "jr_7bbcec480f8f1a546dfdbd9c69ca2da53ac54a8010a58eb7a2762dc8adcbd340",  # wave 4
]
MILESTONE = {  # which milestone each job belongs to (by the runbooks)
    "edgarqa-fsds-to-iceberg": "M1",
    "edgarqa-normalize-facts": "M1",
    "edgarqa-load-filings-html": "M2",
    "edgarqa-parse-filings": "M2",
    "edgarqa-build-companies": "M2",
    "edgarqa-embed-chunks": "M3",
    "edgarqa-export-serving": "M3",
}


def run_cost(rec: dict[str, Any], rate: float) -> tuple[float, float]:
    """(billed DPU-seconds, USD) of one record."""
    billed = billed_dpu_seconds(
        rec["dpu_seconds"], rec.get("number_of_workers"), rec.get("worker_type")
    )
    return billed, cost_usd(billed, rate)


def athena(client: Any, sql: str) -> list[list[str]]:
    qid = client.start_query_execution(QueryString=sql, WorkGroup=WORKGROUP)["QueryExecutionId"]
    while True:
        st = client.get_query_execution(QueryExecutionId=qid)["QueryExecution"]["Status"]
        if st["State"] in {"SUCCEEDED", "FAILED", "CANCELLED"}:
            break
        time.sleep(1.5)
    if st["State"] != "SUCCEEDED":
        raise RuntimeError(f"{st['State']}: {st.get('StateChangeReason')} for {sql}")
    rows = client.get_query_results(QueryExecutionId=qid)["ResultSet"]["Rows"]
    return [[c.get("VarCharValue", "") for c in r["Data"]] for r in rows[1:]]


def prefix_bytes(s3: Any, prefix: str) -> dict[str, Any]:
    n = size = 0
    for page in s3.get_paginator("list_objects_v2").paginate(Bucket=BUCKET, Prefix=prefix):
        for obj in page.get("Contents", []):
            n += 1
            size += obj["Size"]
    return {"prefix": f"s3://{BUCKET}/{prefix}", "objects": n, "bytes": size}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, default=Path("docs/milestones/track_l_glue_costs.json"))
    args = ap.parse_args()

    rate = load_rate()
    records = {}
    for f in sorted(RECORDS.glob("*.json")):
        rec = json.loads(f.read_text(encoding="utf-8"))
        records[rec["job_run_id"]] = rec

    glue = boto3.client("glue", region_name="us-east-2")
    live: dict[str, dict[str, Any]] = {}
    # glue:GetJobs is denied by the Organization SCP, so runs are discovered per job name: the jobs
    # named by the records plus any other job `ListJobs` shows (also tried, may be denied).
    jobs = {r["job"] for r in records.values()}
    jobs_listing = "ListJobs not tried"
    try:
        jobs |= {n for p in glue.get_paginator("list_jobs").paginate() for n in p["JobNames"]}
        jobs_listing = "ListJobs answered"
    except Exception as e:  # noqa: BLE001
        jobs_listing = f"ListJobs refused: {type(e).__name__}"
    for job in sorted(jobs):
        for page in glue.get_paginator("get_job_runs").paginate(JobName=job):
            for r in page["JobRuns"]:
                live[r["Id"]] = r

    # 1. Each record against the live GetJobRun.
    verify = []
    for rid, rec in records.items():
        lv = live.get(rid)
        billed, usd = run_cost(rec, rate)
        verify.append(
            {
                "job": rec["job"],
                "run": rid,
                "state_record": rec["state"],
                "state_live": lv["JobRunState"] if lv else NOT_MEASURED,
                "dpu_seconds_record": rec["dpu_seconds"],
                "dpu_seconds_live": lv.get("DPUSeconds") if lv else NOT_MEASURED,
                "match": bool(
                    lv
                    and lv["JobRunState"] == rec["state"]
                    and lv.get("DPUSeconds") == rec["dpu_seconds"]
                ),
                "billed_dpu_seconds": billed,
                "cost_usd": usd,
                "started_utc": datetime.fromisoformat(rec["started_on"])
                .astimezone(UTC)
                .isoformat(),
                "execution_seconds": rec["execution_seconds"],
            }
        )
    by_run = {v["run"]: v for v in verify}

    # 2. Runs in the account with no record.
    unrecorded = []
    for rid, r in live.items():
        if rid in records:
            continue
        ds = r.get("DPUSeconds")
        if ds is None:
            unrecorded.append({"job": r["JobName"], "run": rid, "dpu_seconds": NOT_MEASURED})
            continue
        billed = billed_dpu_seconds(ds, r.get("NumberOfWorkers"), r.get("WorkerType"))
        unrecorded.append(
            {
                "job": r["JobName"],
                "run": rid,
                "state": r["JobRunState"],
                "started_utc": r["StartedOn"].astimezone(UTC).isoformat(),
                "dpu_seconds": ds,
                "billed_dpu_seconds": billed,
                "cost_usd": cost_usd(billed, rate),
            }
        )

    # 3. T2, T2b, per-milestone totals.
    for rid in [*T2_RUNS.values(), *T2B_RUNS]:
        v = by_run[rid]
        if v["state_live"] != "SUCCEEDED" or not v["match"]:
            raise SystemExit(f"pinned run {rid} is not a matching SUCCEEDED run: {v}")
    t2_parts = [by_run[rid] for rid in T2_RUNS.values()]
    t2 = {
        "scope": "full-history rebuild of raw.fsds_* and curated.facts on Glue 5.0 (ADR-027), "
        "25 quarters 2020q1-2026q1 (the quarters the run was given; not 2009q2 onward)",
        "runs": {
            p["job"]: {
                k: p[k]
                for k in (
                    "run",
                    "state_live",
                    "dpu_seconds_live",
                    "billed_dpu_seconds",
                    "cost_usd",
                    "execution_seconds",
                )
            }
            for p in t2_parts
        },
        "dpu_hours": sum(p["billed_dpu_seconds"] for p in t2_parts) / 3600,
        "cost_usd": sum(p["cost_usd"] for p in t2_parts),
        "execution_seconds_sum": sum(p["execution_seconds"] for p in t2_parts),
        "note": "execution seconds are Glue's own per-run figure; the two jobs were started "
        "separately, so the sum is run time, not elapsed time between them",
    }
    waves = []
    for rid in T2B_RUNS:
        p, rec = by_run[rid], records[rid]
        waves.append(
            {
                **{
                    k: p[k]
                    for k in (
                        "run",
                        "state_live",
                        "dpu_seconds_live",
                        "billed_dpu_seconds",
                        "cost_usd",
                        "execution_seconds",
                    )
                },
                "chunks": rec["chunks"],
            }
        )
    chunks = sum(w["chunks"] for w in waves)
    t2b_cost = sum(w["cost_usd"] for w in waves)
    t2b_secs = sum(w["execution_seconds"] for w in waves)
    t2b = {
        "scope": "embedding of the served scope (10-K, 10-K/A, FinanceBench) in 4 waves, 20 x G.1X",
        "waves": waves,
        "chunks": chunks,
        "dpu_hours": sum(w["billed_dpu_seconds"] for w in waves) / 3600,
        "cost_usd": t2b_cost,
        "usd_per_100k_chunks": t2b_cost / chunks * 100_000,
        "chunks_per_minute_whole_runs": chunks / t2b_secs * 60,
        "note": "whole job runs including startup, table scan and model load; excludes the smoke "
        "runs, the failed control run and the idempotency re-run (listed under all_recorded_runs)",
    }
    per_milestone: dict[str, dict[str, float]] = defaultdict(
        lambda: {"runs": 0, "dpu_hours": 0.0, "cost_usd": 0.0}
    )
    for v in verify:
        m = per_milestone[MILESTONE.get(v["job"], "?")]
        m["runs"] += 1
        m["dpu_hours"] += v["billed_dpu_seconds"] / 3600
        m["cost_usd"] += v["cost_usd"]
    total_recorded_dpu_h = sum(v["billed_dpu_seconds"] for v in verify) / 3600

    # 4. Cost Explorer: DPU-hours and dollars per UTC day for Glue ETL.
    ce = boto3.client("ce", region_name="us-east-1")
    ce_days: dict[str, dict[str, float]] = {}
    ce_err = None
    try:
        resp = ce.get_cost_and_usage(
            TimePeriod={"Start": "2026-11-19", "End": "2026-11-27"},
            Granularity="DAILY",
            Metrics=["UsageQuantity", "UnblendedCost"],
            Filter={"Dimensions": {"Key": "USAGE_TYPE", "Values": ["USE2-ETL-DPU-Hour"]}},
        )
        for d in resp["ResultsByTime"]:
            tot = d["Total"]
            ce_days[d["TimePeriod"]["Start"]] = {
                "dpu_hours": float(tot["UsageQuantity"]["Amount"]),
                "unblended_usd_before_credits": float(tot["UnblendedCost"]["Amount"]),
            }
    except Exception as e:  # noqa: BLE001 - recorded, not hidden
        ce_err = f"{type(e).__name__}: {e}"
    live_by_day: dict[str, float] = defaultdict(float)
    for r in live.values():
        if r.get("DPUSeconds") is not None and r.get("StartedOn"):
            live_by_day[r["StartedOn"].astimezone(UTC).date().isoformat()] += (
                billed_dpu_seconds(r["DPUSeconds"], r.get("NumberOfWorkers"), r.get("WorkerType"))
                / 3600
            )
    cmp_days = [
        {
            "day_utc": day,
            "cost_explorer_dpu_hours": ce_days[day]["dpu_hours"],
            "glue_runs_dpu_hours_by_start_day": live_by_day.get(day, 0.0),
        }
        for day in sorted(ce_days)
        if ce_days[day]["dpu_hours"] or live_by_day.get(day)
    ]
    ce_total = sum(v["dpu_hours"] for v in ce_days.values())
    ce_usd = sum(v["unblended_usd_before_credits"] for v in ce_days.values())
    live_total_window = sum(v for k, v in live_by_day.items() if "2026-11-19" <= k <= "2026-11-26")
    tags = {
        "list_cost_allocation_tags": NOT_MEASURED,
        "reason": "Cost Explorer get-tags returns no tags and ListCostAllocationTags answers "
        "'Linked account doesn't have access to cost allocation tags' (member account); "
        "the cross-check is by usage type and UTC day",
    }

    # 5. T1: rows and bytes, read-only.
    ath = boto3.client("athena", region_name="us-east-2")
    s3 = boto3.client("s3", region_name="us-east-2")
    t1: dict[str, Any] = {"scope": "Iceberg tables written by the full-history run"}
    try:
        t1["raw.fsds_num_rows"] = int(athena(ath, 'SELECT count(*) FROM "raw"."fsds_num"')[0][0])
        t1["curated.facts_rows"] = int(athena(ath, 'SELECT count(*) FROM "curated"."facts"')[0][0])
        for db, tb in (("raw", "fsds_num"), ("curated", "facts")):
            r = athena(ath, f'SELECT count(*), sum(file_size_in_bytes) FROM "{db}"."{tb}$files"')[0]
            t1[f"{db}.{tb}_current_snapshot_data_files"] = {"files": int(r[0]), "bytes": int(r[1])}
            t1[f"{db}.{tb}_s3_prefix_all_versions"] = prefix_bytes(s3, f"warehouse/{db}.db/{tb}/")
        t1["raw.fsds_num_s3_prefix_all_versions"]["note"] = (
            "includes data and metadata of every snapshot still in S3, not only the current one"
        )
    except Exception as e:  # noqa: BLE001
        t1["error"] = f"{type(e).__name__}: {e}"
    # raw FSDS zip bytes the downloader staged (the source size)
    try:
        t1["raw_fsds_zips_s3"] = prefix_bytes(s3, "raw/fsds/")
    except Exception as e:  # noqa: BLE001
        t1["raw_fsds_zips_s3"] = f"{type(e).__name__}: {e}"

    if isinstance(t1.get("curated.facts_rows"), int) and t1["curated.facts_rows"]:
        t2["usd_per_million_facts"] = t2["cost_usd"] / t1["curated.facts_rows"] * 1_000_000
    else:
        t2["usd_per_million_facts"] = NOT_MEASURED

    out = {
        "generated_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "git_head": subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, check=False
        ).stdout.strip(),
        "method": "computed from the recorded Glue job runs (docs/milestones/job-metrics/*.json), "
        "re-read with GetJobRuns; no run was started",
        "rate_usd_per_dpu_hour": rate,
        "rate_source": "infra/pricing/glue.yaml",
        "T1": t1,
        "T2": t2,
        "T2b": t2b,
        "per_milestone_glue": {k: dict(v) for k, v in sorted(per_milestone.items())},
        "total_recorded": {
            "runs": len(verify),
            "dpu_hours": total_recorded_dpu_h,
            "cost_usd": total_recorded_dpu_h * rate,
        },
        "records_matching_live": f"{sum(v['match'] for v in verify)} of {len(verify)}",
        "job_discovery": {"jobs_queried": sorted(jobs), "listing": jobs_listing},
        "unrecorded_edgarqa_glue_runs": [u for u in unrecorded if u["job"].startswith("edgarqa-")],
        "other_glue_jobs_in_account": {
            "note": "jobs whose name does not start with edgarqa-; excluded from every figure "
            "(not checked what they belong to)",
            "runs": [u for u in unrecorded if not u["job"].startswith("edgarqa-")],
        },
        "cost_explorer": {
            "usage_type": "USE2-ETL-DPU-Hour",
            "window": "2026-11-19..2026-11-26 (UTC days)",
            "error": ce_err,
            "total_dpu_hours": ce_total,
            "total_usd_before_credits": ce_usd,
            "usd_at_pricing_rate": ce_total * rate,
            "all_glue_runs_in_window_dpu_hours": live_total_window,
            "by_day": cmp_days,
            "by_tag": tags,
        },
        "all_recorded_runs": verify,
    }
    args.out.write_text(json.dumps(out, indent=1, default=str) + "\n", encoding="utf-8")
    print(args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
