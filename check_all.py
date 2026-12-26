"""Run regressions in isolated test databases; sample evaluation separately."""
from pathlib import Path
import subprocess
import sys
import shutil
commands=[
    ["unittest","twiggy_catalog.test_catalog","twiggy_search.test_api","twiggy_auth.test_auth","twiggy_orders.test_orders","-q"],
    ["twiggy_mcp.check"],["unittest","twiggy_recovery.test_recovery","-q"],["twiggy_genie","--check"],["twiggy_web.check"],["step10.check"],["step11.check"],["unittest","twiggy_ocr.test_ocr","twiggy_ocr.test_routes","-q"],
    ["evals.security"],["evals.combined"],["unittest","twiggy_meals.test_meals","-q"],["twiggy_meals.check"],["unittest","twiggy_memory.test_memory","-q"],["twiggy_memory.check"],["unittest","twiggy_semantic.test_semantic","-q"],["twiggy_semantic.check"],["unittest","twiggy_cache.test_cache","-q"],["twiggy_cache.bench","--rounds","3"],["unittest","twiggy_graph.test_graph","-q"],["twiggy_graph.check"],["unittest","twiggy_pareto.test_pareto","-q"],["twiggy_pareto.check"],["unittest","twiggy_negotiate.test_negotiate","-q"],["twiggy_negotiate.check"],["unittest","twiggy_whatif.test_whatif","-q"],["twiggy_whatif.check"],["unittest","twiggy_recommend.test_recommend","-q"],["twiggy_recommend.check"],["unittest","twiggy_guardrails.test_intents","-q"],["twiggy_guardrails.check"],["unittest","twiggy_alternatives.test_rank","-q"],["twiggy_alternatives.check"],["unittest","twiggy_perf.test_perf","-q"],["twiggy_perf.smoke"],["unittest","twiggy_perf.test_rank_scale","-q"],["twiggy_perf.rank_bench","--rounds","3"],["unittest","evals.test_audit","-q"],["unittest","evals.test_provider","-q"],["evals.check_provider"],["unittest","evals.test_orchestrator","-q"],["evals.check_orchestrator"],["unittest","twiggy_cartopt.test_rank","-q"],["twiggy_cartopt.check"],["unittest","twiggy_explain.test_evidence","-q"],["twiggy_explain.check"],["unittest","twiggy_explain.test_inspector","-q"],["twiggy_explain.inspector_check"],["unittest","twiggy_feedback.test_feedback","-q"],["twiggy_feedback.check"],["unittest","evals.test_model_router","-q"],["evals.check_model_router"],["unittest","twiggy_analytics.test_metrics","twiggy_analytics.test_trace","-q"],["twiggy_analytics.check"],["unittest","step12.test_ui_contract","-q"],["unittest","twiggy_concurrency.test_limits","-q"],["twiggy_concurrency.check"],["unittest","twiggy_deploy.test_deploy","twiggy_deploy.test_state_tools","-q"],["twiggy_deploy.check"],["unittest","twiggy_submission.test_submission","twiggy_submission.test_finalize","-q"],["unittest","twiggy_security.test_security","twiggy_security.test_boundary","-q"],["unittest","twiggy_benchmark.test_arena","-q"],["twiggy_benchmark"],["unittest","twiggy_benchmark.test_language","-q"],["unittest","twiggy_agent_eval.test_runner","-q"],["twiggy_agent_eval"],["evals.run"],["evals.audit"]]
root=Path(__file__).resolve().parent
for i,command in enumerate(commands,1):
    print(f"CHECK_STEP {i}/{len(commands)}: "+" ".join(command),flush=True)
    subprocess.run([sys.executable,"-m",*command],cwd=root,check=True)
if shutil.which("node"):
    for command in (["node","--check","step11/ui.js"],["node","step11/check_voice.cjs"],["node","step12/check_ui.cjs"]):
        subprocess.run(command,cwd=root,check=True)
print("FINAL_CHECKS_COMPLETE (see evals/results.json for sample scores)")
