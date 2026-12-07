"""From an engine run to the 200 response of ``POST /v1/ask`` (05_data_contracts.md section 5).

Citation ``n`` is the claim's position (1-based): the composer's ``[n]`` markers cite claims by
position (``answer_markdown`` rule 7, and ``calc.py`` renumbers them the same way).
"""

from __future__ import annotations

import re

from app.api.engines import EngineRun
from app.api.evidence import ChunkInfo, Evidence, FactInfo, chunk_url, filing_url
from app.api.schemas import (
    AskResponse,
    Citation,
    ClaimOut,
    ClaimVerification,
    Route,
    UsageOut,
    VerificationOut,
)
from app.engine.answer import CalcProvenance, ChunkProvenance, Claim, ExprProvenance
from app.engine.compose.fill import fill_placeholders


def _period(f: FactInfo) -> str:
    return (
        f"FY{f.fiscal_year}" if f.fiscal_period == "FY" else f"{f.fiscal_period} FY{f.fiscal_year}"
    )


def _fact_label(f: FactInfo) -> str:
    return f"{f.company or f'CIK {f.cik}'} {f.tag}, {_period(f)} ({f.form})"


def _fact_ids(claim: Claim) -> list[int]:
    p = claim.provenance
    if isinstance(p, ExprProvenance):
        return list(p.fact_ids)
    if isinstance(p, CalcProvenance):
        return [i.fact_id for i in p.inputs if i.fact_id is not None]
    return []


def _chunk_refs(claim: Claim) -> list[tuple[str, str]]:
    """(chunk_id, quote) pairs a claim rests on."""
    p = claim.provenance
    if isinstance(p, ChunkProvenance):
        return [(p.chunk_id, p.quote)]
    if isinstance(p, CalcProvenance):
        return [(i.chunk_id, i.quote) for i in p.inputs if i.chunk_id and i.quote]
    return []


def citation_for(
    n: int, claim: Claim, facts: dict[int, FactInfo], chunks: dict[str, ChunkInfo]
) -> Citation:
    ids = _fact_ids(claim)
    refs = _chunk_refs(claim)
    found = [facts[i] for i in ids if i in facts]
    if refs:  # a text claim, or a calc that reads a number from a passage
        chunk_id, _ = refs[0]
        info = chunks.get(chunk_id)
        quote = " ... ".join(q for _, q in refs)
        where = (
            f"{info.company or ''} {info.form or ''} {info.fiscal_year or ''}, "
            f"{info.section_title or info.section or 'filing text'}".strip()
            if info
            else "filing text"
        )
        return Citation(
            n=n,
            kind="chunk",
            fact_ids=ids,
            chunk_id=chunk_id,
            label=where,
            section=info.section if info else None,
            quote=quote,
            source_url=chunk_url(info, refs[0][1]) if info else None,
        )
    label = " / ".join(dict.fromkeys(_fact_label(f) for f in found)) or "reported XBRL facts"
    if isinstance(claim.provenance, CalcProvenance):
        label = f"calculation {claim.provenance.expr} over {label}"
    return Citation(
        n=n,
        kind="fact",
        fact_ids=ids,
        label=label,
        source_url=filing_url(found[0].cik, found[0].accession) if found else None,
    )


_MARKER = re.compile(r"\s*\[(\d+)\]")


def with_cited(markdown: str, citations: list[Citation], limit: int) -> list[Citation]:
    """The first ``limit`` citations plus every one a ``[n]`` marker in the text points to."""
    marked = {int(n) for n in _MARKER.findall(markdown)}
    return [c for i, c in enumerate(citations) if i < limit or c.n in marked]


def build_response(
    run: EngineRun,
    evidence: Evidence,
    *,
    request_id: str,
    trace_id: str,
    corpus_version: int | None,
    engine_version: str,
    max_citations: int,
    include_plan: bool,
    total_ms: float,
) -> AskResponse:
    answer, _ = fill_placeholders(run.answer)  # the engine already did; no `{cN}` reaches a user
    fact_ids = {i for c in answer.claims for i in _fact_ids(c)}
    chunk_ids = {cid for c in answer.claims for cid, _ in _chunk_refs(c)}
    facts, chunks = evidence.facts(fact_ids), evidence.chunks(chunk_ids)
    results = {r.claim_id: r for r in run.verification.results} if run.verification else {}
    claims = [
        ClaimOut(
            **c.model_dump(),
            verification=(
                ClaimVerification(status=r.status, action=r.action, checks=r.checks)
                if (r := results.get(c.id))
                else None
            ),
        )
        for c in answer.claims
    ]
    # a marker with no claim behind it points at nothing and is removed
    markdown = _MARKER.sub(
        lambda m: m[0] if 1 <= int(m[1]) <= len(answer.claims) else "", answer.answer_markdown
    )
    answer = answer.model_copy(update={"answer_markdown": markdown})
    citations = [citation_for(i, c, facts, chunks) for i, c in enumerate(answer.claims, start=1)]
    citations = with_cited(markdown, citations, max_citations)
    v = run.verification
    t = run.timings_ms
    latency = {
        "total": round(total_ms),
        "plan": round(t.get("plan", 0)),
        "sql": round(t.get("compile", 0)),
        "retrieval": round(t.get("retrieve", 0)),
        "compose": round(t.get("compose", 0)),
        "verify": round(t.get("verify", 0)),
    }
    usage = UsageOut(
        llm_calls=len(run.usage),
        input_tokens=sum(
            u.input_tokens + u.cache_write_tokens + u.cache_read_tokens for u in run.usage
        ),
        output_tokens=sum(u.output_tokens for u in run.usage),
        cost_usd=float(sum(u.cost_usd for u in run.usage)),
    )
    return AskResponse(
        request_id=request_id,
        trace_id=trace_id,
        route=Route(label=run.plan.intent if run.plan else "unrouted", source="planner"),
        plan=run.plan if include_plan else None,
        answer_markdown=answer.answer_markdown,
        claims=claims,
        citations=citations,
        caveats=answer.caveats,
        verification=(
            VerificationOut(
                status=v.status,
                claims_total=v.claims_total,
                claims_verified=v.claims_verified,
                claims_dropped=v.claims_dropped,
            )
            if v
            else None
        ),
        refusal=answer.refusal,
        usage=usage,
        latency_ms=latency,
        corpus_version=corpus_version,
        engine_version=engine_version,
        cached=False,
    )
