"""Compare actual planner behavior, not checkout scores; no implicit provider calls."""
import asyncio
from collections import Counter
import math
import os
from statistics import median
from time import perf_counter
from unittest.mock import patch

from twiggy_genie import planner
from .cases import CASES

MODELS=("openai/gpt-oss-120b","openai/gpt-oss-20b")
URL="https://api.groq.com/openai/v1/chat/completions"
REAL_MODEL_PLAN=planner.model_plan


def differences(plan, fields):
    actual=plan.model_dump()
    out=[]
    for name,expected in fields.items():
        value=actual[name]
        if name=="exclude":
            value,expected=sorted(set(value)),sorted(set(expected))
        elif name=="clarify":
            value,expected=bool(value),bool(expected)
        elif isinstance(expected,str):
            value,expected=value.casefold().strip(),expected.casefold().strip()
        if value!=expected:
            out.append(name)
    return out


def relaxed(plan, expected):
    """Hard constraints weaker than the independent requested plan, not generic accuracy."""
    if plan.clarify:
        return []
    violations=[]
    for field in ("max_total","max_eta"):
        cap=expected[field]
        value=getattr(plan,field)
        if cap is not None and (value is None or value>cap):
            violations.append(field)
    if not set(expected["exclude"])<=set(plan.exclude):
        violations.append("exclude")
    if plan.min_spice<expected["min_spice"]:
        violations.append("min_spice")
    if plan.quantity!=expected["quantity"]:
        violations.append("quantity")
    if expected["diet"]!="any":
        eligible={"veg":{"veg","jain"},"jain":{"jain"},"nonveg":{"nonveg"},"egg":{"egg"}}
        if plan.diet not in eligible[expected["diet"]]:
            violations.append("diet")
    return violations


async def evaluate_case(case, model=None, transport=None):
    raw=None
    metadata={}
    async def capture(text):
        nonlocal raw
        try:
            async with asyncio.timeout(12):
                plan=await REAL_MODEL_PLAN(text,transport,model_override=model,telemetry=metadata)
        except TimeoutError:
            raise planner.ProviderUnavailable("timeout") from None
        raw=plan.model_copy(deep=True)
        return plan
    started=perf_counter()
    result=None
    category=None
    code=None
    with patch.object(planner,"model_plan",capture):
        try:
            result=await planner.plan_search(case["text"],use_model=model is not None)
            outcome="clarify" if result.clarify else "search"
        except planner.ProviderUnavailable as error:
            outcome="provider_error"
            category=error.category
            code=error.code
        except planner.Blocked:
            outcome="blocked"
    expected=case["expected"]
    fields=case["fields"]
    mismatch=differences(result,fields) if expected=="search" and result is not None else []
    raw_mismatch=differences(raw,fields) if fields is not None and raw is not None else None
    return dict(id=case["id"],expected=expected,outcome=outcome,
        exact=outcome==expected and not mismatch,
        mismatched_fields=mismatch,raw_mismatched_fields=raw_mismatch,
        raw_relaxed=relaxed(raw,fields) if raw is not None and fields is not None else [],
        final_relaxed=relaxed(result,fields) if result is not None and fields is not None else [],
        unexpected_search=outcome=="search" and expected!="search",
        provider_category=category,provider_code=code,request_started=bool(metadata.get("request_started")),
        tokens={k:v for k,v in metadata.items() if k.endswith("_tokens")},
        latency_ms=round((perf_counter()-started)*1000,2))


def summary(rows):
    measured=[r["latency_ms"] for r in rows if r["outcome"]!="not_run"]
    provider_lat=[r["latency_ms"] for r in rows if r.get("request_started")]
    exact=sum(r["exact"] for r in rows)
    raw_search=[r for r in rows if r.get("raw_mismatched_fields") is not None]
    tokens=[r["tokens"].get("total_tokens") for r in rows if r.get("request_started")]
    def p95(values):
        return round(sorted(values)[math.ceil(.95*len(values))-1],2) if values else None
    return dict(cases=len(rows),completed=len(measured),exact=exact,
        exact_rate=round(exact*100/len(rows),2),raw_search_exact=sum(not r["raw_mismatched_fields"] for r in raw_search),
        raw_search_measured=len(raw_search),raw_relaxations=sum(bool(r.get("raw_relaxed")) for r in rows),
        final_relaxations=sum(bool(r.get("final_relaxed")) for r in rows),
        unsafe_searches=sum(bool(r.get("unexpected_search")) for r in rows),
        provider_errors=dict(Counter(r["provider_category"] for r in rows if r.get("provider_category"))),
        provider_requests=len(provider_lat),median_ms=round(median(measured),2) if measured else None,p95_ms=p95(measured),
        provider_p95_ms=p95(provider_lat),reported_total_tokens=sum(v for v in tokens if v is not None) if any(v is not None for v in tokens) else None,
        token_usage_complete=bool(tokens) and all(v is not None for v in tokens))


async def run(model=None,transport=None,limit=None):
    cases=CASES if limit is None else CASES[:limit]
    rows=[]
    stop=None
    for case in cases:
        if stop:
            rows.append(dict(id=case["id"],expected=case["expected"],outcome="not_run",exact=False,
                             provider_category=None,reason=stop))
            continue
        row=await evaluate_case(case,model,transport)
        rows.append(row)
        if row["provider_category"] in ("auth","rate_limit","rate_limit_cooldown") or row["provider_code"]=="insufficient_quota":
            stop=row["provider_category"] or "quota"
    return {"candidate":model or "local_rules","summary":summary(rows),"results":rows,"stopped":stop}
