# Step 53 — Agent trajectory evaluation
This release adds an independent, deterministic evaluator for the actual Genie
agent. Existing planner benchmarks, real MCP/backend tests and organizer sample
evaluation remain separate and unchanged; this is an additional regression gate.

## Run
```powershell
.\.venv\Scripts\python.exe -m unittest twiggy_agent_eval.test_runner -v
.\.venv\Scripts\python.exe -m twiggy_agent_eval
```
Expected marker: AGENT_EVAL_OK. The second command generates
`evals/agent_trajectory_local.json` (not shipped as source). A failing scenario
returns a nonzero exit code. `check_all.py` includes both checks.
`python -m twiggy_submission.check --full` includes the new summary in the
generated submission evidence only after a successful full regression.

## Evaluation design
- 19 hand-authored scenarios, 80 sequential turns across six categories.
- A fresh actual Genie instance per scenario; no model selected and provider
  planner path patched to fail if invoked. Synthetic MCP responses delivered by
  a scripted in-process transport, not by the actual MCP server.
- Independent expected routes and ordered tool sequences (not derived from
  application allowlists). Exact argument dictionaries for primary searches
  and selected checkout operations, required-argument assertions for other calls.
- Expected reply substrings (not complete natural-language quality), exact
  filter state, quote and second-confirmation state, order and remembered-cart
  state, decision kind, event sequence/status, route release.
- The scripted transport refuses unexpected tools or invalid expected arguments;
  mutation attempts are recorded even if rejected. Independent explicit mutation
  list covers writes including preview and cancellation; expected authorized
  writes are allowed only in their scenario. Reports keep scenario IDs, route
  and tool labels, failure types, and aggregates, not raw prompts or responses.
- Scenario pass requires every turn pass. Test suite exercises negative controls:
  wrong route, ordering, filter, argument, extra argument, unexpected attempted
  order, exception, empty suite, provider attempt. Repeated runs must agree.
- No external provider, database writes, payment, or real order occurs in this
  evaluation. Simulated checkout inputs are fixtures, not genuine prices.

## Workspace result
19/19 scenarios, 80/80 turns, zero unexpected mutation attempts and zero provider
path attempts. Six categories: confirmation/consent (34 turns), refinement (6),
counterfactuals (14), memory/feedback (9), guardrails (9), failures (8).
Nine evaluator unit tests passed; prior focused suite passed 86 tests and
submission checks passed three unit tests. Planner benchmark 24/24. This is
not a hidden benchmark, not coverage of all routes or all model responses,
not an official competition score, and not proof of production security.
The Step 52 screenshot showed FINAL_CHECKS_COMPLETE on Windows; the new
Step 53 full backend, Docker, device/browser and live provider results remain pending.
