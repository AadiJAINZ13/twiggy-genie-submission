# Step 61 — Account usability and browser verification

Cumulative Step 60 checkpoint. On Windows the user's screenshot showed
FINAL_RELEASE_GATE_OK and STEP 60 ALL CHECKS COMPLETE, with 35/40 full
local sample passes, 1 partial, 4 failures and 17 simulated orders.

Step 61 clarifies username vs email, adds input validation and password
visibility, and makes the finalizer show progress with explicit UTF-8 pipes.
The optional browser gate uses a generated temporary account and disposable
state; no login or manual checkout is required from the reviewer.

Run `python -m twiggy_submission.finalize` for the standard offline release.
For actual Chromium smoke as well, install Playwright in the environment
and use `python -m twiggy_submission.finalize --browser`. See
docs/STEP61_BROWSER.md for setup and limits.

---

# Step 60 — Final submission release gate (2026-12-26)

Use this cumulative checkpoint instead of earlier folders. The user's Step 59
Windows screenshot displayed STEP 59 ALL CHECKS COMPLETE. This confirms
completion of that regression run, not an official competition score.

1. Install dependencies in a fresh environment from requirements.txt.
2. Run `python -m twiggy_catalog`.
3. Run `python -m twiggy_submission.finalize` (full offline regression, fresh
   evidence, source-only ZIP). Success marker: FINAL_RELEASE_GATE_OK.
4. Read the generated Markdown/JSON and source ZIP in release/verified-*/.
5. Consult docs/STEP60_RELEASE.md and SUBMISSION_CHECKLIST.md.
6. Run `python run.py --local --port 8010` for a separate local demo.

Build workspace limitations: full Step 60 backend regression requires the
installed dependencies on the user's machine. No official score, public
deployment or actual Docker run is implied.

---

# Step 59 — Latest checkpoint (2026-12-26)

This cumulative release adds deployment state preflight, stronger readiness
checks, loopback-by-default binding and private SQLite recovery into a new
database. See docs/STEP59_DEPLOYMENT.md. Step 56 Windows confirmed;
Step 57/58 Windows results not supplied. Build workspace: 197 focused tests,
16 new deployment/recovery tests, 19/19 scenarios, 80/80 turns, 24/24 local
planner cases. Actual Docker, authenticated restart/recovery and Windows
regression remain pending. No public hosting or official score claim.

Run `python -m twiggy_catalog`, `python -m twiggy_submission.check`,
`python -m unittest twiggy_deploy.test_state_tools -v`,
`python -m twiggy_deploy.launch --check-only` and `python check_all.py`.
After verification, start a local demo with `python run.py --local --port 8010`.

# Step 58 — Latest checkpoint (2026-12-26)

Cumulative Step 57-based release. Adds exact O(n log n) Pareto frontier
and faster request-local graph construction/lazy evidence. See
docs/STEP58_SCALE.md. Step 56 Windows checks were confirmed; Step 57
Windows result not supplied. Build workspace: 181 focused tests, 12 new
scale tests, 48/48 concurrent ranking jobs, 19/19 scenarios, 80/80 turns,
24/24 local planner cases. Full Windows/backend regression remains pending.
Measured microbenchmark ratios are not official or live API scores.

Run `python -m twiggy_catalog`, `python -m twiggy_submission.check`,
`python -m unittest twiggy_perf.test_rank_scale -v`,
`python -m twiggy_perf.rank_bench --rounds 5`, and `python check_all.py`.

# Step 57 — Latest checkpoint (2026-12-26)

Use this cumulative package. Step 56 Windows screenshot confirmed
STEP 56 ALL CHECKS COMPLETE. Step 57 hardens request framing and typed
JSON boundaries, including provider output. See docs/STEP57_SECURITY.md.
Build workspace: 18 new security tests, 169 focused tests total; 19/19
scripted agent scenarios, 80/80 turns, 24/24 local planner cases.
Full Windows/authenticated backend regression remains pending.
No production security certification or official score claim.

Run `python -m twiggy_catalog`, `python -m twiggy_submission.check`,
`python -m unittest twiggy_security.test_boundary -v`,
`python check_all.py`.

# Step 56 — Latest checkpoint (2026-12-26)

Cumulative release based on Step 55 (Windows screenshot: STEP 55 ALL CHECKS
COMPLETE). Adds session analytics with actual dispatch attempts, read retries,
provider-reported token coverage and authenticated sanitized trace JSON.
See docs/STEP56_OBSERVABILITY.md. Build workspace: 12 new tests, 142 focused
tests total; 19/19 scenarios, 80/80 turns; 24/24 local planner benchmark.
Full Windows/backend regression remains pending. No official or live score claim.

Run `python -m twiggy_catalog`, `python -m twiggy_submission.check`,
`python -m unittest twiggy_analytics.test_trace -v`, `python check_all.py`.

# Step 55 — Latest checkpoint (2026-12-26)

Use this cumulative release based on Step 54 Fix1. User screenshot confirms
STEP 54 ALL CHECKS COMPLETE after the Windows SQLite cleanup fix. New cache
stores only immutable deterministic catalogue text features, never results,
prices or user data. See docs/STEP55_CACHE.md. Build workspace: 12 new cache
tests, 130 focused unit tests total; 96 old-version rank parity queries;
19/19 scripted agent scenarios, 80/80 turns and 24/24 local planner benchmark.
Actual API/Windows full regression for Step 55 remains pending.

Run `python -m twiggy_catalog`, `python -m twiggy_submission.check`,
`python -m unittest twiggy_cache.test_cache -v`,
`python -m twiggy_cache.bench --rounds 3`, `python check_all.py`.
Benchmark report: evals/cache_benchmark_local.json. No official score claim.

# Step 54 — Latest checkpoint (2026-12-26)

Use the cumulative Step 54 package. Adds bounded read-only retry, uncertain
checkout hold and explicit atomic exact-quote reconciliation. See
docs/STEP54_RECOVERY.md. New recovery suite 15/15; 113 focused tests total;
19/19 scripted scenarios and 80/80 turns; 24/24 local planner benchmark.
Step 52 final checks were shown on Windows. Step 53 was opened but final
Windows output has not been supplied. Step 54 full backend/Windows regression
is pending. No production or official judge claims.

Run `python -m twiggy_catalog`, `python -m twiggy_submission.check`,
`python -m unittest twiggy_recovery.test_recovery -v`,
`python -m twiggy_agent_eval`, `python check_all.py`.
Use "recover checkout" only if a simulated checkout outcome is uncertain.
This command may revoke an uncommitted quote and never places a new order.

# Step 53 — Latest checkpoint (2026-12-26)

Use the Step 53 cumulative package. Added independent scripted multi-turn
agent trajectory evaluation; see docs/STEP53_AGENT_EVAL.md. New evaluation:
19/19 scenarios, 80/80 turns, zero unexpected mutation attempts and zero
provider-path attempts in the build workspace. Nine new evaluator tests, 86
previous focused tests and three submission unit tests passed. The user
provided a screenshot showing Step 52 FINAL_CHECKS_COMPLETE on Windows.
Step 53 full Windows/backend regression is still pending. Scripted evaluation
uses synthetic MCP responses; no official judge result or live-model score claim.

Run `python -m twiggy_catalog`, `python -m twiggy_submission.check`,
`python -m unittest twiggy_agent_eval.test_runner -v`,
`python -m twiggy_agent_eval` and `python check_all.py`.
The trajectory report is generated as evals/agent_trajectory_local.json.

# Step 52 — Latest checkpoint (2026-12-26)

Use this cumulative ZIP, not older Step 47–51 folders. Optional local English
menu-image OCR is now integrated into the account UI; see docs/STEP52_OCR.md.
No API key or OCR dependency is required for the existing text/voice workflow.
Native OCR is opt-in and requires a separately installed Tesseract executable.
Workspace evidence: 13 OCR tests (including one real synthetic-image scan),
4 static UI tests, 69 previous focused unit tests, 24/24 planner benchmark,
JS voice/UI mocks, Python compilation. Step 51 Windows manifest passed (225
files), but its remaining checks and Step 52 authenticated runtime/Windows
full regression are not yet confirmed. The sample planner benchmark does not
represent an official competition score.

Run `python -m twiggy_catalog`, `python -m twiggy_submission.check`,
`python -m unittest twiggy_ocr.test_ocr twiggy_ocr.test_routes -v`, and
`python check_all.py` in the new virtual environment.
See docs/STEP52_OCR.md for optional activation and limitations.

# Step 51 continuation checkpoint
Cumulative source adds explicit, private feedback adaptation, bounded user-state migration and three MCP tools. See twiggy_feedback/README.md and docs/step51_checks.json. The Step 49 complete Windows marker was supplied; Step 50 full report has not yet been supplied. Step 51 full runtime testing remains pending. Run full regression in a fresh folder. Earlier handovers are historical.

---

# Step 50 continuation checkpoint
The cumulative source adds the read-only visual Decision Inspector account tab and per-turn evidence projection. The user screenshot shows STEP 49 ALL CHECKS COMPLETE; full Step 50 real backend/web regression remains pending. See twiggy_explain/INSPECTOR.md and docs/step50_checks.json. Historical handovers follow.

---

# Step 49 continuation checkpoint
The cumulative snapshot adds independent what-if comparisons, read-only what_if_compare MCP tool, tests and design references in twiggy_whatif/README.md. Step 48 focused real MCP passed per user screenshot, but its full regression completion was not yet available. Step 49 full integration is pending on Windows. Run check_all.py in a fresh folder. Historical handovers follow.

---

# Step 48 continuation checkpoint
This cumulative archive adds explicit preference negotiation, authenticated negotiation_options MCP tool and regression tests. The user’s Windows screenshot for Step 47 shows PARETO_CHECK_OK and FINAL_CHECKS_COMPLETE, and Step 46 full regression also completed. Step 48 backend runtime verification is pending. See twiggy_negotiate/README.md and docs/step48_checks.json. Historical handovers below are retained for prior context.

---

# Step 47 continuation checkpoint
This cumulative archive adds local Pareto multi-objective retrieval, explicit pareto chat mode, authenticated pareto_search MCP tool and tests. See twiggy_pareto/README.md and docs/step47_checks.json. Step 46 real graph integration was shown passing in the user’s Windows screenshot; the later full Step 46 regression was in progress in the latest screenshot, not yet confirmed complete. Run full Step 47 regression in a fresh folder. Prior handovers below are historical.

---

# Step 46 continuation checkpoint
The cumulative archive now includes the Step 46 local knowledge graph, explicit graph chat mode, authenticated graph_search MCP tool and tests. See twiggy_graph/README.md and docs/step46_checks.json. Prior Step 45 evidence remains historical; the Step 46 full backend regression is pending on Windows. Use a fresh folder, rebuild catalogue and run check_all.py. The following original Step 45 handover is retained for historical context; any proposed Step 46 instructions below are superseded by the new implementation, not a request to implement again.

---

# TWIGGY GENIE — Complete project handover to another AI account
**Checkpoint:** Step 45 completed in the assistant's build workspace on 24 December 2026. Handover assembled 25 December 2026 (India time).  
**Resume from:** Step 46 — Food Knowledge Graph / graph-grounded retrieval. Do not restart the project or repeat the previous incremental ZIP patches.

## 1. Paste this prompt into the new ChatGPT account

> You are continuing my competition project, Twiggy Genie. I am attaching the complete private Step 45 project snapshot, including this handover, code, tests, verified evidence and the original supplied dataset. First extract/open the ZIP, read START_HERE.md, README.md, ARCHITECTURE.md, EVALUATION.md, docs/verified_local.json and docs/benchmark_local.json. Inspect the actual source before deciding or writing code. This is an existing project, not a greenfield request. Keep all previous functionality and the existing organizer data unchanged. Verify the baseline. Then implement Step 46 — Food Knowledge Graph and graph-grounded retrieval, with meaningful integration, tests, documentation, and no regressions. Give me a downloadable cumulative update and exact Windows PowerShell commands. Work in simple Hinglish; do the coding and testing yourself. No browser opening or live API key needed for intermediate steps. Never invent test results or silently weaken any user constraints. Do not claim top-20 selection or official marks. Ask me only when information or authorization is genuinely missing.

If the new account cannot inspect a ZIP directly, extract it locally and upload START_HERE.md and the relevant source files, or attach the extracted project in a coding workspace. A different ChatGPT account does not inherit the old account's chat, tools, saved files or API configuration.

## 2. Project purpose and competition context

Twiggy Genie is a constraint-aware conversational food-ordering assistant, built for a competition Round 2. The entrant has cleared Round 1 and aims to be among the top 20 selected entrants. The system accepts natural-language meal preferences, searches the supplied catalogue, recommends valid dishes, helps the user manage the cart, previews an order, asks explicit confirmation and returns a simulated receipt/status. It has a web chat, real authenticated MCP protocol tools and independent commerce checks. The goal is a dependable, demonstrably differentiated project, not merely a chatbot with a large list of features.

The full expanded official problem brief, detailed scoring rubric, deadline, and submission specifications are **not established in this snapshot**. Obtain them from the organizer or entrant before final submission. Do not infer official marks from the sample evaluation. Orders, delivery timing and payments are simulated; no real restaurant or payment integration is claimed. The original supplied catalogue contains 120 restaurants, 3,000 dishes, and 40 sample intents. Menu tags do not guarantee real allergy safety.

## 3. What this ZIP contains and does not contain

- Complete runnable source tree assembled from the verified Step 45 overlay and its base files (not simply the old incremental Step 45 patch).
- Original unmodified organizer v1 data ZIP at data/1797832421911-twiggy_genie_v1.zip. SHA-256: c05d33d4d9099778d618b759b38c6c995690047e83b50cb12ba56ad35ce5c68f. Private transfer to the entrant's own account only; check organizer terms before any further redistribution, including public GitHub.
- Catalogue SQLite is intentionally not packed: create it with the verified importer. User/account/order databases, .env secrets, caches, virtual environments, logs, live-provider diagnostics and Git history are omitted. No real keys or passwords should be supplied to an AI chat.
- Source/docs manifest covers the full included source snapshot; original dataset is verified separately. Existing Step 45 application behavior is preserved. Handover adds documentation, fuller manifest, private report ignore rules, not a new feature.
- Recorded evidence is in docs/verified_local.json and docs/benchmark_local.json. Do not confuse with generated runtime files under evals/.
- Existing Windows repo was seen at C:\Users\91963\Desktop\twiggy-genie, earlier GitHub push to https://github.com/AadiJAINZ13/twiggy-genie.git succeeded. That was an earlier commit, not proof Step 45 is pushed. Local installation and Git status of current Windows repo are unknown. Preserve authentic Git history; this ZIP is not a repo clone and should not overwrite personal local changes blindly.

## 4. Stack and architecture

| Layer | Technology / files |
|---|---|
| Frontend | HTML, CSS, JavaScript, responsive account/chat UI in step12; web/stream adapter in twiggy_web and step11 |
| Backend | Python/FastAPI, Starlette ASGI, Uvicorn, one port; main.py and run.py |
| Catalogue | SQLite + SQLAlchemy, verified import from organizer JSON; twiggy_catalog and twiggy_search |
| User state | Separate SQLite database for identity, profiles, cart, quotes, receipts, saved search; twiggy_auth, twiggy_orders |
| Security | Argon2 password hashing; opaque hashed bearer tokens, private account scoping; bounded input and consent controls |
| MCP | Actual Streamable HTTP MCP SDK server and typed authenticated tools (21 in Step 45); twiggy_mcp/app.py |
| AI | Local rules by default for testing, optional Groq GPT-OSS 120B/20B for typed search planning; Pydantic validation, model routing |
| Retrieval | Sparse TF-IDF/cosine similarity, curated food concepts, history-based/rating-only deterministic ranking |
| Algorithms | Indexed SQL filters; DP for bounded single-restaurant group meals; ranking, constrained alternatives, cart comparison; deterministic specialist routing |
| Testing | unittest, real loopback MCP/HTTP integration, isolated DBs, optional Node mock DOM; evals, check_all.py |
| Packaging | Dockerfile/Compose, verified preflight, liveness/readiness, single-worker deployment preparation; no confirmed public deployment |

Flow: Browser -> web adapter -> typed planner + conversation state -> capability-scoped specialist route -> authenticated MCP -> FastAPI commerce -> verified catalogue and separately isolated user state. REST is also available through the unified app. MCP endpoint /mcp; web /account; Swagger /docs; /health liveness; /ready readiness. Local default port 8010. MCP uses bearer auth; OAuth discovery is absent. Model can suggest search filters only, not select write tools or order directly.

## 5. Implemented features and historical milestones

Earlier initial build (before Step 23): catalogue and SQLAlchemy import, commerce API, authenticated login/profile, typed MCP tools, chat/cart, order preview and explicit confirmation, repeat/status, LLM planner, multi-turn edits, account UI and 40-sample evaluation. Historical step labels from earlier patches are not fully documented; use current source rather than guessing the missing numbers.

| Checkpoint | Implemented feature | Main files / evidence |
|---|---|---|
| 23 | Group meal planning, bounded DP over servings and budget, atomic cart add | twiggy_meals |
| 24 | Explicit saved typed search, recall, forget, multiple constraint edits; private per account | twiggy_memory |
| 25 | Hybrid concept discovery, sparse TF-IDF and cosine, curated English/Hinglish concepts | twiggy_semantic |
| 26 | Opt-in personalized recommendations from own recent simulated orders; rating-only/cold start | twiggy_recommend |
| 27 | Checkout guardrails, last-mile revalidation and high-value confirmation | twiggy_guardrails |
| 28 | Constrained read-only alternatives when no matches; explicit opt-in to widen dish name only | twiggy_alternatives |
| 29 | SQL query optimization and local performance parity | twiggy_perf |
| 30 | Independent catalogue accuracy audit and diagnosis of sample shortfalls | evals/audit.py |
| 31 | Provider failure categories, cooldown, explicit retry local; strict/hybrid scores separate | planner, evals |
| 32 | Strict structured JSON provider output, Pydantic validation and diagnostic startup | planner, evals/live_run.py |
| 34 | Capability-scoped deterministic specialist orchestration and trace labels | twiggy_genie/orchestrator.py |
| 35 | Browser speech recognition and local voice playback; editable transcript and manual send | step11/voice.js, step12 UI |
| 36 | Smart cart comparison, explicit atomic switch, stale/different owner offers rejected | twiggy_cartopt |
| 37 | Explainable recommendations and effective constraint evidence | twiggy_explain |
| 38 | Same-provider bounded model backup and explicit offline recovery | twiggy_genie/model_router.py |
| 39 | Private bounded session analytics for timing/model/tool outcomes | twiggy_analytics |
| 40 | Responsive premium UI, themes, tabs and safer UI actions | step12 |
| 41 | Bounded chat/session admission, four-user parallel local checkout tests, cleanup | twiggy_concurrency |
| 42 | Deployment preflight, separate readiness, persistent state, non-root container recipe; Windows SQLite cleanup/stream release fix | twiggy_deploy |
| 43 | Reviewer pack, verification, full local evidence | twiggy_submission, docs |
| 44 | Unified request-body cap, response protection, redacted validation and bounded Git credential/private-path scan | twiggy_security |
| 45 | Independent 24-case planner benchmark, optional two-model live comparison, exact typed fields/raw vs guarded results, consented external calls, bounded timeout, token usage when reported | twiggy_benchmark |

Specialist routing is deterministic capability scoping, not autonomous multi-LLM workers. Voice availability depends on browser and vendor; no guarantee of Hindi parsing. Graph RAG, knowledge graph, Pareto optimization and the later proposed upgrades are NOT implemented yet.

## 6. Current verified results — prior assistant checkpoint

Step 45 run in Linux Python 3.12.16, recorded 24 Dec 2026:
- 137 unit tests passed across 21 suites plus local integration and JS mock checks. 142 package source files were manifest checked in the incremental patch; fresh full snapshot manifest will contain more.
- Organizer 40 sample intents, offline local rules: 35 pass, 1 partial, 4 fail; 17 simulated orders; 87.5% full-pass sample rate. Not official or hidden-test grade.
- Separate independent planner benchmark: 24/24 exact, zero detected final relaxation or unexpected search, zero provider requests; 16 search cases, 2 clarification, 6 block cases. This is parser/guardrail reliability, not end-to-end order success or live-model performance.
- Relevant benchmark + model-router unit tests: 13/13 passed. Packaged source security checks and local adversarial MCP checks passed. Security pattern scanner is heuristic, not a security certification.
- Earlier live run visible on user's Windows terminal: 11/40 pass, 1 partial, 28 fail, many model unavailable/invalid JSON. A later startup had “clarify should be empty” candidate mismatch. Do not claim that Step 45 fixed live accuracy: no current live rerun was performed.

Outstanding sample issues (see EVALUATION.md): case 5 partial, requested paneer biryani absent among open Pune restaurants and stored INR 400 budget independently conflicts with high-value expectation; high-value second confirmation is tested separately. Cases 15/29 no open requested chicken biryani in Delhi/Pune. Cases 20/34 no open restaurant classified in requested Desserts cuisine in Mumbai/Hyderabad; literal filters give zero before further restrictions. No dataset edit, hidden expectation change, budget or allergy relaxation, or invented order. These outcomes must remain honestly reported unless a legitimate code change and test demonstrates a different correct outcome.

Not yet verified: final live models, exact installed Windows Step 45 patch, official/hidden judges, real public hosting/TLS, actual Docker image/container, real browser/device compatibility, external OAuth client integration. Previous Windows screenshots had port conflicts, invalid keys, strict constraint mismatch, missing ZIP/module, SQLite temp-file lock and chat admission race; latest code includes the previously prepared deployment/concurrency fixes, but rerun on target Windows.

## 7. Fresh Windows setup / baseline reproduction

Handover packaging check, 25 Dec 2026: fresh catalogue rebuilt from the original archive (120 restaurants, 3,000 dishes, 3,133 allergen links, 40 intents), full-source manifest verified, offline planner benchmark 24/24, security/adversarial MCP checks passed. This is a targeted smoke verification of the new bundle; the 137-test full regression evidence above is the previous Step 45 run, not a newly repeated full run.

Extract this archive into a NEW folder, e.g. Desktop\twiggy-genie-handover. Open that folder in VS Code. Do not install over the live repo until you have compared changes and made a backup.

```powershell
Set-Location "$HOME\Desktop\twiggy-genie-handover"
py -3.12 -m venv .venv
& ".\.venv\Scripts\python.exe" -m pip install -r requirements.txt
& ".\.venv\Scripts\python.exe" -m twiggy_catalog
& ".\.venv\Scripts\python.exe" -m twiggy_submission.check
& ".\.venv\Scripts\python.exe" -m twiggy_benchmark
& ".\.venv\Scripts\python.exe" check_all.py
```

Python 3.12 is recommended from prior test environment; if py -3.12 is missing, use installed Python 3.12's executable or install it. Prior Windows Python 3.14 was used but not reverified on this checkpoint. Keep requirements pins for reproducibility; if a package is unavailable, inspect installed versions and run regressions before adjusting, never claim identical dependency environment. Node is optional for JS mock/syntax checks; absence means those tests are skipped, not passed. No API key or browser is needed for this baseline. Expected strings: catalogue CREATED_AND_VERIFIED or VERIFIED_EXISTING; SUBMISSION_CHECK_OK; BENCHMARK_LOCAL_OK; FINAL_CHECKS_COMPLETE. If any fails, inspect the exact traceback and fix it, do not just ignore errors.

Optional local demo AFTER tests:
```powershell
& ".\.venv\Scripts\python.exe" run.py --local
```
Open http://127.0.0.1:8010/account only when you want the demo; create a new account, choose Bengaluru, veg, exclude peanut; search "spicy veg under 300 within 30 minutes no peanut", add a result, preview, confirm manually, track order. All simulated. Stop with Ctrl+C in that server's terminal. If port 8010 is occupied, use run.py --local --port 8011; avoid killing unrelated processes.

Optional live commands (not required now, explicitly authorized by entrant only):
```powershell
python run.py
python -m twiggy_benchmark --live --allow-provider --limit 8
python -m evals.live_run --allow-provider
```
Each can contact Groq and may incur cost. Use the hidden prompt or a private environment variable; paste the entire active key, not the masked dashboard value. If lost, create a new key privately. The live comparison has no retry storm and reports failures/not-run cases, not fabricated scores. Keep provider outputs private. With --limit 24 the benchmark covers the full parser corpus. Live full-order eval and local benchmark are different measurements.

## 8. Non-negotiable engineering invariants

- Authoritative source catalogue IDs, prices, tags/open status and profile filters; no fabricated dishes, availability, ingredient claims or edits to official fixtures.
- Search eligibility (city, open restaurant, diet, allergens, budget including quantity, ETA, etc.) enforced independently before ranking. Never silently relax restrictions. Unknown ingredient/allergen restriction => clarify/refuse; menu tags are not proof of allergy safety.
- LLM produces typed validated search-only plan. No model-controlled tool selection/write authority or prompt injection bypass. Explicit user action to add/change cart, preview, confirm; high-value quote-bound second consent above INR 2,000. Preserve revision, idempotency and stale quote invalidation. No actual orders/payments.
- Authenticated user isolation throughout, no cross-user order/history/cache data, no unneeded personal info/credentials/logs in prompts or reports.
- New features should be additive and backward-compatible with original tool contract; unit tests, real integration, offline regression, reproducible metrics. No provider calls without explicit permission.
- Maintain manifest and docs appropriately after changes; don't manually edit recorded evidence to imply a test result. Keep source ZIP confidential unless organizer permits sharing.
- Git only after verifying actual status, staged changes, credential/private path checks and intended remote/visibility. Do not overwrite original repo history.

## 9. NEXT IMPLEMENTATION — Step 46 (not yet built)

Goal: meaningful grounded food knowledge graph, not fake Graph RAG terminology or a duplicate TF-IDF ranker. Inspect twiggy_catalog/models.py, twiggy_search/api.py, twiggy_semantic/{api,rank,chat}.py, twiggy_recommend/, twiggy_genie/{agent,orchestrator}.py, twiggy_mcp/app.py and current UI/API contracts first. Check the actual source schema; the dataset may not contain a full ingredient list or verified nutritional data. Never infer allergens/ingredients from dish names as facts.

Suggested plan, subject to source inspection:
1. Create a deterministic typed graph using real restaurant and dish IDs, cuisine, diet and known catalogue allergen tags; optional curated food-concept edges with clear provenance and “inferred concept” label. Explicitly distinguish verified relations from curated relations. Keep user preferences/request constraints separate; don't store personal graph data.
2. Use bounded graph traversal / neighbor expansion (for example BFS of depth at most 2–3 with a fixed candidate cap) to retrieve related dish candidates and explain actual relation paths. Apply authenticated hard filters before final ranking and verify output IDs/attributes against the catalogue. No hallucinated data, no safety relaxation, no dietary medical claims. Don't add Neo4j/vector/LLM dependency just to use a buzzword. Actual graph retrieval may be local in-memory adjacency or indexed SQL with typed edges.
3. Integrate as an explicitly requested read-only discovery mode (and additive authenticated MCP tool only if warranted); keep existing semantic discovery and recommendation working. Use the same guarded selection/cart/quote flow, no direct writes from graph retrieval. If adding LLM grounding later, separate that from offline graph retrieval and require explicit provider opt-in. Label what was truly built (knowledge-graph retrieval versus full graph-augmented LLM generation).
4. Add focused tests: real ID/edge provenance and determinism, related concept hits, exact filters including exclusions/ETA/quantity, unknown/empty graph query, injection, cross-user isolation, bounded traversals, no write actions, stale selection/invariants. Add real MCP/HTTP check where applicable and integrate with check_all.py. Compare real examples to existing semantic search, report coverage/latency only from actual measurements.
5. Run new tests, full offline regression if possible, regenerate evidence and manifest, deliver cumulative ZIP (not requiring downloading older patches) and exact install/test commands with expected output. Include test failures/untested items. Do not launch browser or ask for Groq key during intermediate checks.

Later proposed roadmap (not implemented): Step 47 Pareto tradeoffs (cost/ETA/rating); Step 48 constraint-aware preference negotiation with explicit consent; Step 49 what-if planning with no mutation; Step 50 visual decision inspector; Step 51 opt-in feedback/read-only learning; Step 52 multimodal input if permitted. Sequence is a proposal, not a commitment. Prioritize fixes and competition rubric over adding features for their own sake.

## 10. Essential reference files

- README.md: feature examples and setup. Some early sections describe earlier tool counts or feature states; judge guide and current source supersede old counts.
- ARCHITECTURE.md and docs/SYSTEM_FLOW.md: architecture, component interactions and data model.
- EVALUATION.md, docs/verified_local.json, docs/benchmark_local.json: separate recorded sample and planner outcomes, explicit limitations.
- twiggy_benchmark/README.md and evals/MODEL_ROUTING.md: exact metric semantics, provider bounds.
- docs/JUDGE_GUIDE.md, docs/DEMO_SCRIPT.md, SUBMISSION_CHECKLIST.md: judging, walkthrough, final checks.
- docs/SECURITY_RELEASE.md and twiggy_deploy/README.md: release security, deployment and Windows fix.
- check_all.py: exact repository-wide offline regression commands. Each module has README/check/test files as applicable.
- data/ original archive: preserve its SHA and privacy; run importer to recreate db.

The entrant prefers English technical file content and easy Hinglish chat. Deliver practical ZIP updates and copy-paste PowerShell commands, with expected terminal markers. User asked to defer browser demos until final review. The entrant should honestly disclose AI assistance according to competition rules, understand the code and be able to explain it during review.
