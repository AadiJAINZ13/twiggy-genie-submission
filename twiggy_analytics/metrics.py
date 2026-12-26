"""Bounded sign-in session observability. No prompts, credentials, order IDs or private account fields."""
from collections import Counter, deque
from math import ceil, isfinite
from copy import deepcopy
from statistics import median

WINDOW = 100
MAX_TOOL_ATTEMPTS = 64
TOKEN_FIELDS = ("prompt_tokens", "completion_tokens", "total_tokens")
PLANNERS = {"not_used","local_rules","local_fallback","live_planner","live_backup","provider_error","planner_blocked"}
MODEL_OUTCOMES = {"schema_valid","configuration","rate_limit","rate_limit_cooldown","timeout","network",
                  "provider_server","provider_rejected","auth","invalid_json_or_envelope","invalid_schema","interrupted"}


def percentile95(values):
    if not values:
        return None
    return sorted(values)[ceil(.95*len(values))-1]


def rounded(value):
    return None if value is None else round(value,1)


def safe_ms(value):
    return round(max(0,value),1) if type(value) in (int,float) and isfinite(value) else None


def safe_count(value):
    return value if type(value) is int and 0 <= value <= 10**9 else None


def model_attempts(report):
    attempts = []
    for index, a in enumerate(report.get("attempts",[])[:2]):
        if a.get("outcome") not in MODEL_OUTCOMES:
            continue
        status = a.get("status")
        attempts.append({
            "slot": "primary" if index == 0 else "backup",
            "outcome": a["outcome"],
            "status": status if type(status) is int and 100 <= status <= 599 else None,
            "request_started": a["request_started"] if type(a.get("request_started")) is bool else None,
            "duration_ms": safe_ms(a.get("duration_ms")),
            **{field:safe_count(a.get(field)) for field in TOKEN_FIELDS}
        })
    return attempts


class Metrics:
    def __init__(self):
        self._turns = deque(maxlen=WINDOW)
        self._sequence = 0

    def record(self, *, elapsed_ms, tools, planner, model_route, provider_error, interrupted, no_matches, new_order,
               route="not_started", read_retries=0, recovery_pending=False, dropped_attempts=0):
        # Tool labels must come from the application's capability map, not user input.
        from twiggy_genie.orchestrator import TOOL_OWNERS, ROUTES
        calls = []
        for tool, state, ms in tools[:MAX_TOOL_ATTEMPTS]:
            if tool in TOOL_OWNERS and state in ("done","failed"):
                calls.append((tool, TOOL_OWNERS[tool].name, state, safe_ms(ms) or 0))
        attempts = model_attempts(model_route)
        self._sequence += 1
        self._turns.append({
            "turn":self._sequence, "ms":safe_ms(elapsed_ms) or 0, "tools":tuple(calls),
            "route":route if route in ROUTES else "not_started",
            "read_retries":safe_count(read_retries) or 0,
            "recovery_pending":bool(recovery_pending),
            "dropped_attempts":(safe_count(dropped_attempts) or 0)+max(0,len(tools)-MAX_TOOL_ATTEMPTS),
            "model_attempts":attempts,
            "planner":planner if planner in PLANNERS else "not_used",
            "model_outcomes":tuple(a["outcome"] for a in attempts), "provider_error":bool(provider_error),
            "interrupted":bool(interrupted), "no_matches":bool(no_matches), "new_order":bool(new_order)
        })

    def snapshot(self):
        data = list(self._turns)
        latencies = [r["ms"] for r in data]
        agents = {}
        planners = Counter()
        outcomes = Counter()
        for row in data:
            planners[row["planner"]] += 1
            outcomes.update(row["model_outcomes"])
            for _,name,state,ms in row["tools"]:
                rec = agents.setdefault(name, {"calls":0,"failed":0,"ms":0.0})
                rec["calls"] += 1
                rec["failed"] += int(state=="failed")
                rec["ms"] += ms
        breakdown = [{"agent":name,"calls":rec["calls"],"failed":rec["failed"],
                      "mean_ms":rounded(rec["ms"]/rec["calls"])}
                     for name,rec in sorted(agents.items(),key=lambda item:(-item[1]["calls"],item[0]))]
        attempts = [a for r in data for a in r["model_attempts"]]
        requests = [a for a in attempts if a["request_started"] is True]
        with_usage = [a for a in requests if a["total_tokens"] is not None]
        return {
            "read_retries":sum(r["read_retries"] for r in data),
            "recovery_pending_turns":sum(r["recovery_pending"] for r in data),
            "dropped_tool_attempts":sum(r["dropped_attempts"] for r in data),
            "model_requests_started":len(requests),
            "model_request_state_unknown":sum(a["request_started"] is None for a in attempts),
            "model_requests_with_total_tokens":len(with_usage),
            "reported_total_tokens":sum(a["total_tokens"] for a in with_usage) if with_usage else None,
            "token_usage_complete":bool(requests) and len(with_usage)==len(requests) and all(a["request_started"] is not None for a in attempts),
            "window":WINDOW, "turns":len(data),
            "median_ms":rounded(median(latencies)) if latencies else None,
            "p95_ms":rounded(percentile95(latencies)),
            "tool_calls":sum(a["calls"] for a in breakdown),
            "tool_failures":sum(a["failed"] for a in breakdown),
            "provider_errors":sum(r["provider_error"] for r in data),
            "interrupted_turns":sum(r["interrupted"] for r in data),
            "no_matches":sum(r["no_matches"] for r in data),
            "simulated_orders_observed":sum(r["new_order"] for r in data),
            "backup_turns":planners["live_backup"],
            "local_retry_turns":planners["local_fallback"],
            "planner_modes":dict(planners),
            "model_candidate_outcomes":dict(outcomes),
            "agents":breakdown,
        }


    def trace_export(self):
        """Copy only allowlisted metadata, with no account identifiers or payloads."""
        turns=[]
        for row in self._turns:
            entry={k:deepcopy(v) for k,v in row.items() if k not in ("tools","model_outcomes")}
            entry["tool_attempts"]=[{"tool":tool,"agent":agent,"state":state,"duration_ms":ms}
                                    for tool,agent,state,ms in row["tools"]]
            turns.append(entry)
        return {"schema_version":1,"scope":"this_sign_in_only","summary":self.snapshot(),"turns":turns,
                "notice":"Observed dispatch attempts; token totals are provider-reported, not estimated billing."}
