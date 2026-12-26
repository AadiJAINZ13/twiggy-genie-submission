# Evaluation results

Recorded on the consolidated local build using the official v1 sample archive and real loopback Streamable HTTP MCP. No external inference was performed in this run. Python 3.12, FastAPI 0.168.3, MCP 1.30.0. The report is separate from the agent logic.

| Suite | Result |
| --- | --- |
| Catalogue, search, auth and order unit suite | See docs/verified_local.json for the current packaged run; the earlier consolidated build passed 76 unit tests |
| MCP integration | Passed |
| Agent workflow (including high-value confirmation) | Passed |
| Web and account integration | Passed |
| Multi-turn integration | Passed |
| Additional adversarial constraints, quote invalidation | Passed |
| Combined single-port server | Passed |
| JS syntax and mock DOM | Passed |
| All 40 organizer sample intents | 35 pass, 1 partial, 4 fail |
| Explicit simulated orders during sample run | 17 |
| Full-pass sample rate | 87.5% |

The eval runner checks that no order occurs before explicit confirmation, catalogue IDs and prices match source data, restaurants are open and within the profile city, allergens/diets/budgets remain constrained, and applicable quantity, ETA, cuisine and dish checks hold. Available recommendations are taken through real MCP cart, review, consent and receipt. Clarification and refusal cases are separately scored. The local rules evaluation is not a judge score or live-model benchmark.

## Unresolved sample cases

- 5 (partial): no open restaurant matches paneer biryani in Pune, and the saved ₹400 budget independently conflicts with the above-₹2,000 expectation. No order is placed, and second confirmation cannot be exercised in this case. A separate integration test successfully exercises it.
- 15 and 29 (fail): no open restaurant offering the requested chicken biryani in Delhi/Pune in this catalogue.
- 20 and 34 (fail): no open restaurant classified as Desserts in Mumbai/Hyderabad under the literal cuisine filter, before applying the ₹150 and other restrictions. No order placed.
- No unavailable match was counted as a full pass for these cases.

The evals/results.json file contains per-case outcomes and measured latency. Run python -m evals.run to reproduce this run. Run python check_all.py to rerun the complete test suite. The real browser layout, final Groq-backed eval, hidden grader suite, external assistant interoperability beyond the MCP SDK, Docker build and hosting are unverified.

## Independent accuracy audit (Step 30)

Run `python -m evals.audit` after the local sample run. It verifies the installed catalogue against the original archive, independently counts eligible rows over raw source data, identifies the first empty stage and reports the budget conflict. The sample evaluator now checks displayed identity, tags, price, quantity, ETA and every parsed hard constraint, and will not count a below-threshold order as exercising high-value confirmation. No sample expectation or source record was modified.

Optional external-provider run: `python -m evals.live_run --allow-provider`. This can send sample text to Groq and incur usage; it is never invoked by local tests. Live results are stored separately in evals/live_results.json.

## Live provider diagnostics and explicit recovery (Step 31)
The previous live run showed 11/40 full passes, 1 partial and 28 failures on
the user's terminal; many failures were generic model unavailable/invalid JSON
messages. The precise provider causes are unknown until the diagnostic run.
Updated planner reports safe error categories (HTTP status, allowlisted code,
timeout/network, invalid JSON/envelope, or invalid schema). Rate-limit
responses suppress further requests for the bounded Retry-After interval or
60 seconds by default. There is no automatic retry storm or credential logging.

Strict live rerun (separate from the previous report):
```
python -m evals.live_run --allow-provider
```
This writes `evals/live_diagnostics.json`. A provider error remains a failure
where the workflow cannot complete; the report includes provider issues and
planner modes.

Optional explicit hybrid evaluation:
```
python -m evals.live_run --allow-provider --hybrid
```
This writes `evals/hybrid_results.json`. The test harness simulates the user's
explicit `retry local` action after a provider failure. Results show separate
fallback counts and provider issues. Hybrid success is NOT pure live-model
accuracy. In the app the user must request the fallback, review all extracted
filters and select/preview/confirm; unsupported or stale requests are rejected.
Local rules are limited and may not understand all natural-language preferences.
The provider is not called by the local regression suite.

### Step 32: structured provider planning and diagnostic startup

For Groq's GPT-OSS 120B and 20B models, the planner requests strict JSON Schema output with all ten fields required. Local Pydantic validation still enforces constraints and rejects extra keys, wrong types, invalid numeric limits, and missing structured fields. Other providers keep JSON-object mode. The prompt explains broad read-only searches and separates supported catalogue tag exclusion from any guarantee of allergy safety. Genuine clarification is preserved.

The normal application does not start if its provider probe fails. For the explicitly authorized live evaluation only, a schema-valid but semantically mismatched startup probe is reported as `startup_probe.passed: false`; the evaluator then measures all sample cases with the first such candidate, without bypassing order or search validation. Authentication, provider rate-limit, network or other fatal probe failures still abort. No live model success is claimed from mock tests.

Provider reference: https://console.groq.com/docs/structured-outputs

## Independent planner benchmark (Step 45)

Run `python -m twiggy_benchmark` for the 24 hand-authored parser and guardrail cases. The measured local-only run is saved in docs/benchmark_local.json. Raw provider output and guarded output are scored separately when a live provider is explicitly enabled. The optional live comparison has not been run for this delivery. No generated benchmark score replaces the 40-case ordering evaluation or the hidden judge score. See twiggy_benchmark/README.md.


## Step 46 verification

See docs/step46_checks.json for checks actually run on the cumulative snapshot. Step 45 scores above are historical; pending tests are not counted as passed.


## Step 47 verification

See docs/step47_checks.json for actual workspace checks and pending Windows integration. Earlier metrics remain historical.


## Step 48 verification

See docs/step48_checks.json for current measured checks, historical user-reported Step 47 Windows marker and pending Step 48 backend checks.


## Step 49 verification

See docs/step49_checks.json for measured unit/mock and source oracle checks. Current full runtime regression remains pending.


## Step 50 verification

See docs/step50_checks.json for current unit and mock DOM tests; real backend/web integration and browser visual check pending.


## Step 51 verification

See docs/step51_checks.json for measured mock/pure checks and pending Windows backend integration.


## Step 52 — Optional local menu OCR
Alongside text and browser voice, the account interface can read a small
English PNG menu using a separately installed local Tesseract engine.
It is disabled by default and on configured public/container deployments.
The scan returns untrusted review-only text; it never invokes the planner,
MCP, or any cart/order write. Catalogue data remains authoritative.
See [OCR setup, limits and evidence](docs/STEP52_OCR.md).
One synthetic menu was recognized correctly in the build workspace; broader
image accuracy, full Windows/backend integration and real browser testing
remain unverified. No official score claim.


## Step 53 — Agent trajectory evaluation
Independent scripted MCP transport runs actual Genie turns against manually
authored route, tool sequence, constrained argument and state expectations.
19 scenarios / 80 turns passed in workspace, with zero unexpected mutation
attempts and provider-path attempts. Nine evaluator tests include negative
controls, and the release gate now checks the report. No network or real
orders in this evaluation. It complements, not replaces, real backend and
sample tests. [Evaluation design and limits](docs/STEP53_AGENT_EVAL.md).


## Step 54 — Bounded fault recovery
Explicit allowlist of read-only tools, one bounded transient retry; no
automatic write replay. Uncertain simulated confirmation holds the exact
quote in the current session. User-requested recovery atomically returns
the existing owner-scoped receipt or revokes the uncommitted quote, without
creating an order. 29 typed MCP tools. 15 recovery tests and 113 focused
tests passed in the build workspace. Real backend, Windows and browser
validation remain pending. [Recovery details and limitations](docs/STEP54_RECOVERY.md).


## Step 55 — Intelligent catalogue feature caching
Semantic and graph rankers share a bounded TTL/LRU cache only for immutable
catalogue text features (exact name and cuisine); all user constraints,
availability, prices, allergens, ratings and results are re-evaluated from
fresh rows. 96 previous-version comparison queries matched, and the local
interleaved cache benchmark preserved output parity. 12 new cache tests;
130 focused unit tests total; full Windows backend regression pending.
[Cache design, benchmark and scope](docs/STEP55_CACHE.md).

## Step 56: session observability
Analytics records bounded dispatch attempts, retry counts, model candidate
outcomes, provider-reported usage coverage and measured latency. The
authenticated session trace JSON excludes prompts, credentials, raw outputs
and private account fields. See docs/STEP56_OBSERVABILITY.md for scope,
limitations and reproducible tests.

## Step 57: defensive input boundaries
A shared strict JSON reader rejects ambiguous or malformed objects before
schema validation. HTTP intake is bounded, singleton security headers are
checked, and malformed model outputs cannot authorize tools. Existing
authentication, consent and account isolation remain in force. See
docs/STEP57_SECURITY.md for synthetic tests, limits and verification status.

## Step 58: exact ranking scalability
The Pareto skyline now uses a lexicographic prefix-minimum sweep, and
graph retrieval reuses request-local nodes and builds evidence only for
returned results. Output parity is checked against independent reference
implementations. See docs/STEP58_SCALE.md for measured timings, bounded
concurrency checks and limitations; no external service benchmark claim.

## Step 59: deployment and state recovery
The common startup validates separate state storage and the immutable
catalogue, checks readiness schema, and binds host deployments to loopback.
An optional private SQLite recovery tool creates only a new verified file;
old session and pending checkout approvals are not restored. See
docs/STEP59_DEPLOYMENT.md for testing and important limitations.
