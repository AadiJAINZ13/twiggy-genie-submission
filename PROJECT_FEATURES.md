# Twiggy Genie

A simulated food-ordering assistant using the official v1 catalogue, FastAPI commerce endpoints, a remote-capable Streamable HTTP MCP server, and a responsive web chat. Purchases are simulated. Menu tags cannot establish allergy safety.

## Start locally

Python 3.12 tested here. The earlier Windows project used Python 3.14. The final bundle includes the verified catalogue and original organizer ZIP for reproducibility in this private copy. Keep the organizer archive in `data/` to run the sample evaluations and rebuild the catalogue. Check organizer redistribution terms before publishing it.

From this directory in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m twiggy_catalog
.\.venv\Scripts\python.exe run.py --local
```

Open http://127.0.0.1:8010/account, create an account, and sign in. Register a username (3–32 ASCII letters/digits/underscores), password (at least 12 characters), city, diet, optional maximum budget and allergens. Account preferences and cart persist in the local user database. A new browser refresh requires sign-in again. Local rules do not call a provider.

For Groq mode, use `python run.py` and enter the API key at the hidden prompt. The launcher discovers available models and verifies a synthetic search before starting. It uses the same deterministic constraints as the real agent. Provider searches may incur costs and send your search text to the provider. Avoid sensitive information. Preserve keys privately. Alternatively set the four GENIE variables in a private .env (see .env.example).

The unified server exposes the web app at `/account`, Swagger at `/docs`, health at `/health`, and remote MCP at `/mcp`. Registration/login are available at `POST /auth/register`, `POST /auth/login`, with per-user bearer tokens. A real MCP SDK client can connect using that token in its Authorization header. OAuth discovery and integrations requiring OAuth are not implemented.

## Try the workflow

- Register a Bengaluru vegetarian profile excluding peanuts.
- Search "spicy veg under ₹300 within 30 minutes no peanuts".
- Refine with "sirf dosa dikhao". Add a match.
- Try "make it two". Budget is checked using quantity and the stored dish price.
- Review, cancel, attempt confirmation (must reject), review again, confirm, and track.
- Log in as a different user and verify their cart is separate.

A saved cart recovered after re-login must be cleared before using a new chat to order, so transient constraints from the previous chat cannot be silently forgotten.

## Group meal planner (Step 23)

Try `meal for 4 under 1500 veg no peanut` in the web chat. Optional suffix:
`within 30 minutes`. The exact bounded dynamic program returns up to three
single-restaurant plans (1–6 catalogue servings, budget up to ₹5,000). Saved
profile constraints are applied by the commerce API. Pick `add meal 1`, review
with `preview`, and explicitly `confirm` the simulated order. For a total above
₹2,000 a second confirmation is required. Group quantity edits require clearing
and planning again. The planner does not infer portion sizes or guarantee
allergy safety. The group command uses a strict English grammar, not the LLM.
Two optional additive MCP tools are `plan_meal` and `add_meal`; the original
ten tool names are unchanged. See twiggy_meals/README.md for algorithm and tests.

## Explicit saved search (Step 24)

For ordinary dish searches, combine up to five supported edits, e.g.
`sirf dosa dikhao, within 25 minutes aur no dairy`. All clauses must be
valid before applying them; additional allergen exclusions are additive.
Type `save search` (or click Save this search) to save one typed search to
the signed-in account. After signing in again, type `recall search`.
The current account profile is applied to a fresh catalogue search, rather
than reusing previous dishes or a previous quote. `forget search` deletes
the saved template without clearing the active profile or cart.
Memory is opt-in, one search per user, and not a raw conversation log.
Group-meal searches and order history are not saved by this feature.
See twiggy_memory/README.md for validation, persistence and tests.

## Hybrid concept discovery (Step 25)

Try `discover nashta | veg | under 300 | no peanut | within 30 minutes`.
Other concept examples include `breakfast`, `chaat`, `crispy snack`,
`meetha`, `rice` and `hakka noodles`. Availability depends on the
current city, profile and catalogue; inferred concepts are not verified
texture or nutrition claims. Explicit filters are separated by vertical bars;
unknown restriction clauses are rejected. Refine using existing typed edits
(e.g. `no dairy, within 25 minutes`). Use `new search` before switching
concepts. Semantic templates are not persisted by the ordinary saved-search
feature. Selection, cart review and confirmation remain explicit.

The optional new `semantic_search` MCP tool and `POST /me/discover` use
local sparse TF-IDF embeddings, cosine similarity, exact-name boost and
curated English/Hinglish concepts. There is no neural vector model, external
embedding API, menu-description indexing, extra dependency or made-up dish.
All profile, budget, exclusion, city, open-status and ETA filters execute
before ranking. See twiggy_semantic/README.md.

## Personalized recommendations (Step 26)

Use `recommend | veg | under 300` to explicitly request recommendations
using your own most recent simulated orders. Use `recommend rated | veg |
under 300` for rating-only recommendations; this mode does not read order
history. Both modes apply current profile and typed search restrictions
before ranking. Users with no order history receive a catalogue-rating
cold start. Explanations identify prior dish type, cuisine, similar unit
price and/or rating where applicable. No cross-user purchase behaviour,
neural model or external recommendation service is used. Recommendation
mode is not saved by the ordinary search-memory feature. See
twiggy_recommend/README.md.

## Tests and evidence

Run `python check_all.py` for the regression suite, real loopback MCP tests, combined-server integration, and 40 public sample intents. Node is optional for JS syntax and mocked DOM checks. `python -m evals.run` reproduces the public-sample local-rule result as `evals/results.json`. Optional `python -m evals.run --llm --output evals/llm-results.json` requires GENIE_CHAT_URL, GENIE_MODEL and GENIE_API_KEY in the process environment; this makes live model calls. The published JSON is local-rule evidence only, not a measured LLM or hidden-test score. Each eval account is isolated and temporary. See EVALUATION.md.

## Deployment preparation

A Dockerfile and .env.example are provided, but no hosting service or HTTPS endpoint was created or tested in this build. Docker is unavailable in the build environment. Retain a persistent writable volume at /state (owned by UID 10001); mount the user DB there. The seed archive must be available at image-build time. Do not publish secrets or user DBs. For public hosting set the exact HTTPS origin in TWIGGY_PUBLIC_ORIGIN, configure HTTPS termination and a host-preserving reverse proxy, and run a single worker. Allow streamed responses without buffering; expose /mcp on the same origin. Configure GENIE_USE_LLM=1 plus provider variables using host secrets. Check HTTPS account creation, login, streaming, raw MCP initialize/list/call, and link access in an incognito browser. Local development uses no TLS. Public deployment needs platform-specific health checks, capacity tests, abuse prevention and persistent storage. Setup requires a host and provider credentials; no live URL is claimed.

## Feature status

| Feature | Status |
| --- | --- |
| Catalogue/seed | Verified v1 IDs and values |
| Profile-scoped commerce, quotes, lifecycle | Tested |
| Streamable HTTP MCP and seventeen typed tools | Tested over loopback |
| Genie web chat, streaming tool events, cart | Tested integration and mocked DOM |
| External model | Prior Windows screenshot shows provider connected; final build uses mock/local tests here |
| Conversation refinement | Selected English/Hinglish edits; single dish searches plus explicit group meal planning |
| Evals | 40 public samples, reproducible script |
| Public deployment and external assistant OAuth | Deployment preparation only; OAuth absent |

## AI usage log

ChatGPT assisted in designing modules, code, tests, debugging, and documentation. The entrant must review and understand all submitted work and document their actual use and changes. This bundle is a candidate build. Keep the original competition repo and real commit history; do not fabricate dates. The full expanded official brief and exact endpoint/tool specifications were not supplied in this chat, so compare them before submission. The official dataset README and scoring screenshot were used. No claim of top-20 ranking or hidden-test success is made.

### Checkout guardrails
See [checkout guardrails](twiggy_guardrails/README.md). Requested limits are rechecked at preview and confirmation; high-value simulated orders use a server-issued, quote-bound second-confirmation challenge. Unsupported explicit exclusions are rejected. Catalogue tags are not an allergy guarantee.

### Constrained alternatives
After a literal dish search returns zero matches, explicitly request
`alternatives` (or click Find alternatives). Only the dish name is broadened;
all other limits remain. Different dishes are clearly labeled, and an empty
eligible pool remains empty. See [alternative discovery](twiggy_alternatives/README.md).

### Performance and readiness checks
Run `python -m twiggy_perf.bench` for measured before/after local catalogue
latencies and exact output parity, and `python -m twiggy_perf.smoke` to exercise
the real single-process app without opening the browser or contacting the LLM.
See [performance and public deployment readiness](twiggy_perf/README.md).

### Final accuracy audit
Run `python -m evals.run` followed by `python -m evals.audit`. The audit verifies
the source catalogue and diagnoses sample shortfalls without altering evaluation
criteria. See [submission checklist](SUBMISSION_CHECKLIST.md) and
[local evaluation](EVALUATION.md). Optional live provider evaluation requires
explicit authorization and may incur usage.

### Provider errors and recovery
A provider failure shows a bounded diagnostic without raw response text. Typing
`retry local` explicitly retries the pending search with local rules (review
all filters); no simulated order is placed automatically. Strict and hybrid
evaluation reports are separate: see [evaluation](EVALUATION.md).

Step 32: `python -m unittest evals.test_provider -v` tests strict provider request shape, genuine clarification, and startup mismatch reporting offline. `python -m evals.live_run --allow-provider` runs the separate live diagnostic evaluation (provider usage may cost money). Check `startup_probe` as well as the case scores; a failed probe is never reported as an application startup success.

Step 34 adds capability-scoped deterministic specialist agents and trace labels in MCP activity. Test offline with `python -m unittest evals.test_orchestrator -v` and `python -m evals.check_orchestrator`. No extra LLM requests are needed by the router. Existing search, consent and API reliability checks remain intact.

### Step 35 — Optional voice interface
The account UI offers Mic (English India or Hindi recognition), editable transcript, manual Send, and Read reply using a browser-reported local speech synthesis voice. Recognition is browser-dependent and may send audio to the browser vendor; Twiggy itself receives text only, after the user sends it. No additional provider API key is needed for this feature; the existing LLM mode still needs its own key. Use supported English food/constraint keywords in local mode; Hindi recognition is not a guarantee of Hindi intent parsing. No automatic submission or voice-derived checkout confirmation; confirm explicitly with the cart button. Listening stops on cancellation, timeout, account/profile transitions or page hiding. Availability, microphone permission and actual recognition quality must be checked on a supported browser (prefer localhost or HTTPS). If unavailable, type normally.

Offline test: `node step11/check_voice.cjs`, `node step12/check_ui.cjs`, and `python -m evals.combined`. Mock browser tests verify behavior, not actual audio recognition.

Step 36: smart cart comparison for a selected single catalogue dish. Use `optimize cart` or the cart comparison button to view same-name/variant, same-quantity alternatives with no increase in total or ETA, preserving session filters and the current profile. `switch 1` explicitly applies the latest offer atomically; a fresh checkout preview and confirmation are still required. Group meals and semantic/broadened alternatives are not supported by this comparison; dish names do not establish identical recipes or allergy safety. Ranking prioritizes savings, then time savings, then catalogue rating and ID. No model calls or real purchases. Offline tests: `python -m unittest twiggy_cartopt.test_rank -v` and `python -m twiggy_cartopt.check`.

Step 37 — [Explainable AI](twiggy_explain/README.md): effective filter evidence, actual scoring contributions, and expandable dish explanations in the account UI. No extra LLM calls.

Step 38 — [Bounded model routing](evals/MODEL_ROUTING.md): same-provider backup, safe failure classification and explicit offline recovery.

Step 39 — [Session analytics](twiggy_analytics/README.md): bounded private runtime latency, model outcomes, MCP performance and observed simulated receipts.

Step 40 — [Premium account UI](step12/PREMIUM_UI.md): responsive workspace, local theme, accessible tabs, improved dish cards and safer UI action lifecycle.

Step 41 — [Bounded concurrency](twiggy_concurrency/README.md): single-worker web chat admission, pending login limit, cancellation cleanup and real local parallel checkout checks.

Step 42 — [Deployment readiness](twiggy_deploy/README.md): source-verified startup, separate readiness/liveness, non-root container recipe, persistent storage, and real restart verification.

## Competition reviewer package (Step 43)

Start with [reviewer guide](docs/JUDGE_GUIDE.md),
[system diagrams](docs/SYSTEM_FLOW.md), [demo script](docs/DEMO_SCRIPT.md),
and [recorded local run](docs/verified_local.json).
The source-only upgrade ZIP intentionally excludes the original catalogue and
private account databases; retain the permitted original ZIP in data/.
Run `python -m twiggy_submission.check` to verify packaged source hashes and
catalogue integrity. Use `--full` to reproduce offline regression evidence.
The source manifest is a delivery-integrity check, not a security certification.

Step 44 — [Security release audit](docs/SECURITY_RELEASE.md): bounded unified
HTTP request bodies, generic commerce validation errors, baseline headers and
a read-only bounded Git index/history scan. Run `python -m twiggy_security.check`;
add `--git` in the actual project repository before any push.

Step 45 — [Planner reliability arena](twiggy_benchmark/README.md): independent exact-field and guardrail fixtures; offline baseline and opt-in model comparison with latency, errors and reported token usage. Run `python -m twiggy_benchmark` without a key.


## Step 46: Food knowledge graph

Use `graph nashta | veg | under 300 | no peanut | within 30 minutes` for explicit, read-only graph discovery. The new authenticated `graph_search` MCP tool (22 tools total by source inventory) returns typed provenance paths after profile and hard SQL constraints. Existing semantic search remains unchanged. See [graph documentation](twiggy_graph/README.md) and [Step 46 verification](docs/step46_checks.json).


## Step 47: Pareto multi-objective optimization

Use `pareto | veg | under 300 | no peanut | within 30 minutes`. The authenticated `pareto_search` tool returns exact non-dominated eligible catalogue trade-offs, using subtotal, simulated ETA and rating. See [Pareto documentation](twiggy_pareto/README.md).


## Step 48: Constraint-aware preference negotiation

After a literal search with no matches, type `negotiate` to review minimum feasible single budget or ETA changes, then accept the exact offered value. Original dietary constraints, saved profile and checkout consent remain intact. The authenticated `negotiation_options` tool is read-only. See [negotiation documentation](twiggy_negotiate/README.md).


## Step 49: What-if planning

After a literal search, try `what if budget 500 | eta 40 | quantity 3`. The new authenticated `what_if_compare` tool returns independent hypothetical summary metrics without applying any changes. See [what-if documentation](twiggy_whatif/README.md).


## Step 50: Visual Decision Inspector

The account page now has a fourth Decision tab for current-turn graph paths and provenance, Pareto trade-offs, negotiation proposals, what-if metrics and catalogue search evidence. Existing cart controls remain separate. See [inspector documentation](twiggy_explain/INSPECTOR.md).


## Step 51 — Feedback adaptation

Use `like 1` or `dislike 1` after a search, then `new search` and `recommend feedback | veg | under 300`. Delete via `forget feedback`. The feature stores bounded explicit feedback by authenticated owner; no implicit personalization or model training. See [feedback documentation](twiggy_feedback/README.md).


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


## Step 60: final local release
Run `python -m twiggy_submission.finalize` after catalogue import.
This regenerates offline verification evidence, checks matched evaluation
reports and produces a verified source-only archive plus Markdown and JSON
reports in a new `release/verified-*/` directory. No Git or network upload is
performed. Original catalogue data is excluded from the source archive; the
reviewer must supply the authorized exact dataset. See
[release instructions](docs/STEP60_RELEASE.md).


## Step 61: browser + account UX
Account usernames are 3–32 letters, digits or underscores, not email
addresses. Register a unique demo username and a private 12+ character
password. The browser smoke generates its own disposable account.

`python -m twiggy_submission.finalize --browser` requires the optional
Playwright/Chromium setup and exercises the local application, while the
normal finalizer works without browser dependencies. See
[browser verification](docs/STEP61_BROWSER.md).
