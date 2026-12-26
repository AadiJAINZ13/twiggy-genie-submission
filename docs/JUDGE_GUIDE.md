# Twiggy Genie | Reviewer guide

**A constraint-aware conversational food ordering assistant with authenticated
MCP and simulated checkout.** The project demonstrates a complete local
search-to-order workflow without connecting to actual restaurants or payments.

## What makes it different

A language model may propose structured search filters, but it cannot directly
choose tools, alter the cart, or confirm a purchase. Typed deterministic agents
route tools by capability. The commerce layer checks saved profile, menu data,
budget, ETA, quote revision and explicit approval independently.

| Area | Implementation | Reproducible check |
|---|---|---|
| Catalogue | SHA-256 verified original ZIP; 120 restaurants, 3,000 dishes, 40 sample intents | `python -m twiggy_catalog` |
| MCP | 21 authenticated typed tools, separate commerce and agent layers | `python -m twiggy_mcp.check` |
| Multi-turn | Constraint retention, stale option and quote invalidation | `python -m step10.check` |
| AI resilience | Validated provider plans, bounded backup and explicit local fallback | `python -m evals.check_model_router` |
| Discovery | Sparse TF-IDF cosine ranking after hard filters | `python -m twiggy_semantic.check` |
| Personalization | Opt-in single-account history and explainable ranking | `python -m twiggy_recommend.check` |
| Group planning | Bounded dynamic programming, atomic cart selection | `python -m twiggy_meals.check` |
| Consent | Quote-bound consent, high-value challenge, idempotency | `python -m twiggy_guardrails.check` |
| Cart comparison | Same name/variant/quantity and no price or ETA increase | `python -m twiggy_cartopt.check` |
| Load | Four simultaneous local accounts, overload and duplicate rejection | `python -m twiggy_concurrency.check` |
| Deployment | Verified preflight, readiness, persistence across restart | `python -m twiggy_deploy.check` |

## Quick reviewer setup (offline)
Python 3.12 was tested in the build environment. Retain the permitted original catalogue ZIP in data/.
```
python -m pip install -r requirements.txt
python -m twiggy_catalog
python -m twiggy_submission.check
python run.py --local
```
Open http://127.0.0.1:8010/account. Create a new temporary demo account.
Use the [demo script](DEMO_SCRIPT.md) and [architecture diagrams](SYSTEM_FLOW.md).
For fresh evidence run `python -m twiggy_submission.check --full`;
it reruns the local test suite and creates evals/submission_evidence.json.

## Evidence and limitations
See [recorded local run](verified_local.json) for the exact observed sample
outcomes and unit test count. 35/40 full local sample passes is 87.5%, not a
competition mark. 1 partial and 4 failures are retained, with no data or
scoring changes. Existing catalogue gaps and a conflicting saved budget are
explained in EVALUATION.md.

No hidden test, official score, public HTTPS endpoint, actual Docker image run,
real-browser speech recognition matrix, or final live-provider accuracy is
claimed. No real orders or transactions occur. Menu tags cannot prove allergy
safety and ETA is simulated. See the root submission checklist before sharing.

## Attribution
ChatGPT assisted in design, implementation, tests, debugging and documentation.
The entrant should disclose actual AI usage per organizer instructions, verify
the code, document personal contributions truthfully, and confirm dataset
redistribution and competition rules. No official affiliation is claimed.

### Optional planner reliability demo
Run `python -m twiggy_benchmark` locally (no key, no orders). Show docs/benchmark_local.json and distinguish parser reliability from the checkout evaluation; do not represent the local score as a live LLM result.


## Step 46 graph demo

Try `graph nashta | veg | under 300 | no peanut | within 30 minutes` in local chat. Inspect paths and distinguish curated relationships from catalogue facts. The tool inventory has 22 entries after adding graph_search; full Step 46 Windows integration is pending.


## Step 47 trade-off demo

Use `pareto | veg | under 300 | no peanut | within 30 minutes`. The source inventory now defines 23 MCP tools. Explain exact dominance versus a weighted score; results are constrained and simulated. Step 47 full runtime proof requires the pending Windows checks.


## Step 48 negotiation demo

Run no-match search followed by `negotiate`, inspect exact proposed cap, accept the displayed value, then review new search. The source tool inventory is now 24; real Step 48 integration requires pending Windows checks.


## Step 49 what-if demo

Run literal search and `what if budget 500 | eta 40 | quantity 3`. Note independent scenarios, profile cap, no implicit changes and separately defined extrema. Source MCP inventory is now 25 tools; Windows backend verification pending.


## Step 50 inspector demo (after runtime verification)

Open the Decision tab after graph, Pareto or what-if mode. Explain relation provenance, feasible trade-offs, independent count comparisons and constraints. Cart remains separate; no hidden model reasoning is displayed. 25 MCP tools remain in source.


## Step 51 feedback demo

Like a displayed dish, then new search and recommend feedback. Explain direct vote and inferred dish-name family ranking. Delete with forget feedback. Source inventory is 28 MCP tools, runtime verification pending.


## Step 52 — Optional local menu OCR
Alongside text and browser voice, the account interface can read a small
English PNG menu using a separately installed local Tesseract engine.
It is disabled by default and on configured public/container deployments.
The scan returns untrusted review-only text; it never invokes the planner,
MCP, or any cart/order write. Catalogue data remains authoritative.
See [OCR setup, limits and evidence](STEP52_OCR.md).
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
sample tests. [Evaluation design and limits](STEP53_AGENT_EVAL.md).


## Step 54 — Bounded fault recovery
Explicit allowlist of read-only tools, one bounded transient retry; no
automatic write replay. Uncertain simulated confirmation holds the exact
quote in the current session. User-requested recovery atomically returns
the existing owner-scoped receipt or revokes the uncommitted quote, without
creating an order. 29 typed MCP tools. 15 recovery tests and 113 focused
tests passed in the build workspace. Real backend, Windows and browser
validation remain pending. [Recovery details and limitations](STEP54_RECOVERY.md).


## Step 55 — Intelligent catalogue feature caching
Semantic and graph rankers share a bounded TTL/LRU cache only for immutable
catalogue text features (exact name and cuisine); all user constraints,
availability, prices, allergens, ratings and results are re-evaluated from
fresh rows. 96 previous-version comparison queries matched, and the local
interleaved cache benchmark preserved output parity. 12 new cache tests;
130 focused unit tests total; full Windows backend regression pending.
[Cache design, benchmark and scope](STEP55_CACHE.md).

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


## Step 60: release evidence
Step 59 full Windows regression completion was observed in the user's
screenshot. Earlier checkpoint descriptions above are historical.
For the current release run `python -m twiggy_submission.finalize`.
The generated evidence records the current counts instead of copying
historical metrics. See [final release procedure](STEP60_RELEASE.md).


## Step 61 browser verification
The user's Step 60 Windows release gate confirmed local regression.
For current verification use the Step 61 standard finalizer or add
--browser after installing optional Playwright/Chromium. Read the
generated evidence and [browser scope](STEP61_BROWSER.md).
