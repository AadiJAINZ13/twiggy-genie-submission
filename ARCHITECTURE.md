# Architecture

```mermaid
flowchart TD
    Browser[Genie browser] --> Web[Web adapter]
    External[External MCP client] --> MCP[Streamable HTTP MCP]
    Web --> Agent[Genie planner and state]
    Agent --> MCP
    MCP --> Commerce[FastAPI commerce]
    Commerce --> Catalog[(Read-only catalog SQLite)]
    Commerce --> Users[(User and order SQLite)]
    Web --> Commerce
```

## Key modules

| Component | Module | Responsibility |
| --- | --- | --- |
| Unified entry point | main.py | Route web, MCP and REST on one port |
| Seed | twiggy_catalog | Verify original ZIP, build and compare SQLite rows |
| Search | twiggy_search | Bound inputs, indexed catalogue queries, dietary and ETA filters |
| Identity | twiggy_auth | Argon2 password hashes, opaque hashed bearer tokens, profile scoping |
| Commerce | twiggy_orders | Revision-aware cart, quote and receipt transaction |
| MCP | twiggy_mcp | Strictly typed JSON input, bearer authentication and REST bridge |
| Agent | twiggy_genie, step10 | Search-only LLM plan, deterministic constraints, follow-up edits, explicit consent |
| Web | twiggy_web, step11 | Per-conversation in-memory session, NDJSON events, authenticated account UI |
| UI tests | step12 | Mock DOM checks, static assets |
| Evaluation | evals | Isolated public sample eval, adversarial and unified-server checks |

## Content-based recommendation mode

The additive `recommend_dishes` MCP tool and `POST /me/recommendations`
support opt-in history-based or rating-only ranking (default). The former
reads at most 20 simulated receipts belonging to the authenticated account,
aggregates recent dish types, cuisines and historical unit prices, then
scores only catalogue candidates already validated against all current
constraints. The latter never reads history. No new database tables, model
calls, other-user data, or order mutations are needed for recommendation.
Explanations accompany real catalogue IDs. Existing confirmation rules apply.

## Hybrid food discovery

An optional read-only `semantic_search` MCP tool calls authenticated
`POST /me/discover`. The existing catalogue filtering and saved-profile policy
produce the eligible set first. A sparse TF-IDF representation of safe dish
names, cuisine and curated food concepts is constructed over eligible rows.
Cosine similarity and an exact-name boost rank only rows covering all meaningful
query terms. Return real IDs and explanation terms; omit menu descriptions.
No external model or vector database is needed for the small catalogue.
The chat exposes an explicit discovery command with typed constraints, and
all existing cart/quote/consent checks remain unchanged.

## Opt-in saved search memory

Three additional authenticated MCP tools save, retrieve, and delete a single
typed ordinary search template. Owner information comes only from the
validated bearer session. Recall sends the typed search through the existing
personalized catalogue endpoint under the current profile, budget and
coordinates. It never resumes a previous selection, cart or confirmation.
Compound follow-up edits use an all-or-nothing deterministic parser; ambiguous
or repeated scalar changes require clarification. The memory is not fed into
a model or interpreted as instructions. The SQLite schema is additive and
uses the existing private persistent user database.

## Group planner

The additive `plan_meal` MCP tool delegates to an authenticated, read-only
commerce endpoint. It applies saved profile and explicit constraints to all
eligible open restaurants, then uses a bounded dynamic program over servings
and integer INR subtotal. The selection tool accepts IDs and quantities, not
client prices; within one transaction it checks empty-cart revision, current
profile and catalogue data, expected subtotal, total budget and ETA, and
writes the whole cart or nothing. Existing preview and confirmation remain
the only route to a simulated order. No new persistent table is required.

## Data model

- restaurants(id PK, city, cuisine, coordinates, open status); descriptions are stored but excluded from default reads.
- dishes(id PK, restaurant_id FK, price, preparation minutes, diet, jain flag, spice).
- dish_allergens(dish_id, allergen composite PK).
- users(id PK, username unique, password_hash, profile JSON).
- sessions(digest PK, user_id FK, expires).
- carts(owner PK/FK, revision, quantities JSON).
- checkout_quotes(owner PK/FK, quote_id unique, expires, snapshot JSON, profile JSON).
- orders(id PK, owner FK, quote_id unique, created, snapshot JSON).
- saved_searches(owner PK/FK, filters JSON, updated_at): one explicitly saved typed ordinary search per account.

## Order sequence

Search returns real catalogue IDs. The cart mutation uses the current revision. Preview checks prices, open restaurant, profile restrictions and requested ETA/budget. A preview expires after five minutes and is invalidated by cart/profile edits. The web agent requires an explicit confirmation command (two for totals above ₹2,000). The backend accepts explicit boolean consent and the owner's current quote. One transaction checks the snapshot and creates an order, and retry of a committed quote returns the same receipt. Time-based receipt status is simulated.

## Choices and trade-offs

SQLite is sufficient for the small supplied catalogue and makes local setup easy. BEGIN IMMEDIATE protects writes at the cost of concurrency. For production use a network database, persistent chat sessions, standard OAuth or scoped credentials, durable consent records, rate limiting by user and network, and audited sensitive event logging. The supplied metadata does not establish cross-contact safety; exclude known tags and never guarantee allergen-free food. Simulated city centers and 20 km/h straight-line travel are explicit approximations. Only one restaurant per backend cart. Ordinary Genie searches select one dish type; the explicit group planner can atomically select multiple dish types. The LLM proposes structured search parameters only and has no purchase authority. Direct MCP callers must carry the user's requested constraints into calls and explicitly attest consent; the backend cannot infer a human's intent from a bearer token.

The final source consolidates prior steps. Old numbered packages are retained only for backwards-compatible modules/checks, and no numbered installer needs to run.

### Checkout enforcement
The agent passes requested diet, allergy tags, spice and budget/ETA limits to typed MCP preview. Commerce persists them in the immutable quote snapshot and revalidates against catalogue and profile in the confirmation transaction. A separate account/quote-bound challenge is required for simulated totals above INR 2000. Explicit user approval remains a client responsibility; direct API calls cannot prove human consent.

### Constrained alternatives
The typed MCP `suggest_alternatives` tool checks the original query again and
then removes only `q` if there are no exact results. The same authenticated
catalogue matching function applies all other requested and profile restrictions.
A deterministic local ranker scores name overlap and curated food families,
with rating, cost, ETA and ID tie-breaks. It performs no writes, external
inference or silent safety relaxation.

### Catalogue query optimization
Search applies equivalent integer subtotal bounds and SQL allergen anti-joins,
then selects scalar columns. Delivery travel is memoized only within one search
by restaurant ID. Complete tags for eligible dish IDs are read in bounded
batches; an exclusion recheck is performed before response. No shared cross-user
caching, checkout authority changes or schema migration.

## Step 34 — Capability-scoped specialist orchestration

A per-conversation deterministic orchestrator selects one route at the existing command handler. Nine specialist workers own disjoint MCP tool capabilities (Search, Discovery, Recommendation, Meal planner, Memory, Cart, Checkout, Safety, Order status). A route permits only the tools needed by that command. Tool dispatch checks both route and worker ownership; unauthorized calls fail before transport. The provider still produces only a typed search plan and cannot choose a route or write tool. Only explicit confirmation routes permit `place_order`; existing quote, identity, revision and high-value consent remain required by commerce and MCP. Internal quote cancellation is allowed during turns; outside turns only cart/status reads are allowed. Each conversation has independent bounded-by-turn activity metadata (route, role, tool, result state, no arguments or secrets); the existing UI shows the specialist name beside each tool. This is deterministic multi-specialist orchestration, not nine autonomous LLMs or separate process/security boundaries.

Step 35: the optional browser speech adapter is a text-only draft producer. It has no MCP capability and never issues API requests. Final recognized text is displayed for review; the user submits manually. A voice-derived confirm command is rejected in the composer; the existing explicit cart confirmation button and backend quote/consent checks remain the source of ordering authorization. Browser recognition may use a vendor service; no raw audio is sent to or stored by Twiggy. Reply playback uses only voices marked localService by the browser.

Step 36 adds a tenth specialist, Cart optimization, with two typed MCP capabilities: compare_cart and swap_cart (21 tools total). The comparison uses the authenticated user's current cart revision and current saved profile, exact catalogue dish name, identical quantity, current prices/ETA, and all supplied session filters. It only proposes options that improve cost or time without worsening the other; it never mutates the cart. Offer digests bind account, profile, revision, filters, current and proposed attributes. The swap recomputes the offer under a single cart transaction; stale, foreign or altered offers fail, and the old quote is invalidated on success. An explicit switch changes the cart only. Chat stores only the last offer, clears it on unrelated turns, and uses the existing checkout confirmation flow. The comparison is a deterministic ranking algorithm, not a learned AI model.

Step 37 — [Explainable AI](twiggy_explain/README.md): effective filter evidence, actual scoring contributions, and expandable dish explanations in the account UI. No extra LLM calls.

Step 38 — [Bounded model routing](evals/MODEL_ROUTING.md): same-provider backup, safe failure classification and explicit offline recovery.

Step 39 — [Session analytics](twiggy_analytics/README.md): bounded private runtime latency, model outcomes, MCP performance and observed simulated receipts.

Step 40 — [Premium account UI](step12/PREMIUM_UI.md): responsive workspace, local theme, accessible tabs, improved dish cards and safer UI action lifecycle.

### Concurrent request admission
The account web adapter shares one process-local chat budget (default 8), per-session async locks, and a session budget (30, including pending logins). Overload returns 429 without queuing or invoking the planner; same-session overlap returns 409. Stream cleanup releases the chat reservation. This does not limit direct MCP/commerce requests or support multi-worker horizontal scaling.

### Deployment readiness
The deployment launcher verifies the original catalogue and configuration before startup. /health is liveness; /ready checks read-only catalogue and account-state tables and returns 503 when unavailable. The optional Compose container uses a single worker, non-root user, loopback host binding, separate persistent state volume and read-only root filesystem. Ready does not mean the external provider is reachable.

### Unified ingress and release scanning
The main ASGI entrypoint applies a 64 KiB request-body cap to HTTP requests,
including streamed/chunked input, before routing. Response security headers
and redacted validation errors reduce accidental reflection and caching.
The separate offline release audit validates manifest hashes and scans the
local Git index and reachable blob history for known credential patterns and
private paths. This is bounded, heuristic checking, not proof of security.


## Step 46 graph retrieval

Authenticated graph search applies existing SQL eligibility, builds request-scoped typed nodes/edges, then traverses via bounded directed BFS. It ranks by path length, curated edge count and catalogue metadata; no user graph, provider or new write route. Provenance paths supplement existing recommendation evidence. The graph command uses the existing conversation/selection/checkout pipeline.


## Step 47 Pareto retrieval

Authenticated hard SQL eligibility precedes exact Pareto dominance checks over bounded catalogue candidates. The API returns deterministic representatives and evidence; explicit chat mode shares existing selection and checkout paths without adding write privileges.


## Step 48 negotiation

Run original authenticated hard-filter search, then at most two independent counterfactual queries releasing only one explicit request cap, always reapplying saved profile. Offer is bound to current search, expires on intervening turns and is revalidated before explicit acceptance triggers normal search. No new commerce write authority.


## Step 49 what-if planning

Read-only authenticated baseline and up to three isolated hypothetical scenarios pass through the existing hard-filter pipeline. Each changes one request field, reports effective profile-clamped values and aggregate metrics. Chat retains original filters and selections; active quote blocks comparison and is invalidated by the existing consent rule.


## Step 50 inspector

Genie computes a bounded allowlisted decision projection from actual tool results. The authenticated web streaming adapter passes the current-turn report and existing choices to the account UI; UI renders text safely and resets across turns/accounts. No new MCP or write authority.


## Step 51 feedback

Additive private SQLite table stores bounded unique owner/dish votes. Typed explicit feedback commands are dedicated capabilities separate from commerce. Opt-in feedback ranking only after SQL eligibility; deterministic rating and explicit/inferred family preference signal; normal recommendation unchanged.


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
