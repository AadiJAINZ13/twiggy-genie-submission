"""Independent scripted trajectory grader. No real commerce/model or network calls."""
import asyncio
from collections import Counter
from copy import deepcopy
from unittest.mock import patch, AsyncMock
from types import SimpleNamespace
from twiggy_genie.agent import Genie
from .cases import CASES, POINT, DEFAULTS

# Independent explicit list (not the application's route allowlists).
MUTATIONS=frozenset(("add_to_cart","update_cart","clear_cart","add_meal","swap_cart",
    "preview_order","cancel_preview","place_order","recover_checkout","save_search_memory","delete_search_memory",
    "record_feedback","clear_feedback"))


class Script:
    def __init__(self):
        self.expected=()
        self.actual=[]
        self.failures=[]

    def start(self,calls):
        self.expected=calls
        self.actual=[]
        self.failures=[]

    async def call_tool(self,name,args):
        index=len(self.actual)
        self.actual.append(name)
        if index>=len(self.expected) or name!=self.expected[index].tool:
            self.failures.append("unexpected_tool")
            # Fail closed; no fabricated success for unexpected tool calls.
            return SimpleNamespace(isError=True,structuredContent={"error":"Evaluation unexpected call"})
        spec=self.expected[index]
        if (spec.exact_args and args!=spec.args) or any(k not in args or args[k]!=v for k,v in spec.args.items()):
            self.failures.append("tool_arguments")
            return SimpleNamespace(isError=True,structuredContent={"error":"Evaluation argument mismatch"})
        return SimpleNamespace(isError=spec.error,structuredContent=deepcopy(spec.response))


def grade_turn(expected, actual, failures, bot, reply, exception):
    errors=list(failures)
    tools=[x.tool for x in expected.calls]
    if actual!=tools: errors.append("tool_sequence")
    if bot.trace!=actual: errors.append("trace_mismatch")
    if bot.router.last_route!=expected.route: errors.append("route")
    if bot.router.route!="observe": errors.append("route_not_released")
    events=bot.router.events
    if [e.get("tool") for e in events]!=actual: errors.append("event_sequence")
    elif any(e.get("state")!=("failed" if x.error else "done") for e,x in zip(events,expected.calls)):
        errors.append("event_state")
    if expected.reply and expected.reply.casefold() not in reply.casefold(): errors.append("reply")
    if bot.filters!=({**DEFAULTS,**expected.filters} if expected.filters else {}):
        errors.append("filters")
    if bool(bot.quote)!=expected.quote: errors.append("quote_state")
    if bool(bot.second)!=expected.second: errors.append("second_confirmation_state")
    if bool(bot.order_id)!=expected.order: errors.append("order_state")
    if bool(bot.remembered)!=expected.selected: errors.append("cart_selection_state")
    if (bot.decision_report or {}).get("kind")!=expected.decision: errors.append("decision_evidence")
    if exception: errors.append("exception")
    unexpected_writes=sum((Counter(x for x in actual if x in MUTATIONS)-Counter(x for x in tools if x in MUTATIONS)).values())
    if unexpected_writes: errors.append("unexpected_mutation_attempt")
    if "place_order" in actual and expected.text not in ("confirm","confirm again"):
        errors.append("unconsented_order_attempt")
    return {"passed":not errors,"failures":sorted(set(errors)),"expected_route":expected.route,
            "observed_route":bot.router.last_route,"expected_tools":tools,"observed_tools":actual[:32],
            "unexpected_mutation_attempts":unexpected_writes}


async def evaluate(case, bot_factory=Genie):
    script=Script()
    bot=bot_factory(script,POINT["lat"],POINT["lng"],False)
    rows=[]
    for i,turn in enumerate(case.turns,1):
        script.start(turn.calls)
        reply=""
        exception=False
        try:
            async with asyncio.timeout(3):
                reply=await bot.turn(turn.text)
            if not isinstance(reply,str):
                exception=True
                reply=""
        except Exception:
            # No exception message, prompt, tool arguments, or response body in report.
            exception=True
        row=grade_turn(turn,script.actual,script.failures,bot,reply,exception)
        rows.append({"turn":i,**row})
    return {"id":case.id,"category":case.category,"passed":all(r["passed"] for r in rows),"turns":rows}


def summarize(results):
    rows=[r for c in results for r in c["turns"]]
    category={}
    for c in results:
        agg=category.setdefault(c["category"],{"scenarios":0,"passed":0,"turns":0,"turns_passed":0})
        agg["scenarios"]+=1
        agg["passed"]+=int(c["passed"])
        agg["turns"]+=len(c["turns"])
        agg["turns_passed"]+=sum(r["passed"] for r in c["turns"])
    return {"scenarios":len(results),"scenarios_passed":sum(c["passed"] for c in results),
            "turns":len(rows),"turns_passed":sum(r["passed"] for r in rows),
            "unexpected_mutation_attempts":sum(r["unexpected_mutation_attempts"] for r in rows),
            "failures":dict(Counter(e for r in rows for e in r["failures"])),"categories":category}


async def run():
    # Model path prohibited even if someone accidentally changes use_model.
    with patch("twiggy_genie.planner.model_plan",AsyncMock(side_effect=AssertionError("Offline evaluation")) ) as model:
        cases=[await evaluate(case) for case in CASES]
    summary=summarize(cases)
    summary["provider_path_attempts"]=model.await_count
    return {"schema_version":1,"mode":"offline scripted MCP trajectory","summary":summary,"results":cases,
            "notice":"Hand-authored scripted tool replies, not actual backend results, live model accuracy or official competition score."}


def passed(report):
    s=report["summary"]
    return (s["scenarios"]>0 and s["turns"]>0 and s["scenarios_passed"]==s["scenarios"]
            and s["turns_passed"]==s["turns"] and not s["unexpected_mutation_attempts"] and not s["provider_path_attempts"])
