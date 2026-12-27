# Twiggy Genie

**An AI-assisted, constraint-aware food discovery and simulated ordering system.**

Twiggy Genie converts conversational requests into validated search plans, discovers
eligible dishes, explains trade-offs and supports a consent-driven checkout.
It combines a responsive interface with authenticated Model Context Protocol
(MCP) tools and deterministic commerce services. No actual orders or payments
are processed.


## Application showcase

### Desktop assistant
![Desktop assistant](docs/screenshots/desktop.png)

### Simulated checkout and session analytics
![Session analytics](docs/screenshots/analytics.png)

### Mobile dark mode
<img src="docs/screenshots/mobile.png" width="320" alt="Mobile interface">


## What makes it different

| Capability | Engineering approach |
| --- | --- |
| Conversational search | Typed plans, retained constraints, optional validated model fallback |
| Graph discovery | Bounded relationship traversal with source provenance |
| Trade-offs | Exact Pareto frontier across price, readiness estimate and rating |
| Negotiation | Compare independent changes; require explicit approval |
| Recommendations | Sparse TF-IDF and explicit opt-in feedback or history |
| Commerce authority | Authenticated MCP, owner-scoped quotes, explicit approval, idempotency |
| Fault recovery | Read-only bounded retries; no automatic replay of uncertain writes |
| Reproducibility | Verified catalogue, focused tests, scripted trajectories and release manifest |

## System architecture

```mermaid
flowchart LR
    U["Browser UI"] --> W["Authenticated web adapter"]
    W --> G["Genie orchestrator"]
    G <-->|"Search plan only"| L["Local rules or optional LLM"]
    G --> A["Capability-scoped agents"]
    A --> M["Typed MCP tools"]
    M --> C["Deterministic commerce API"]
    W --> C
    C --> D[("Verified catalogue")]
    C --> S[("Private account state")]
```

The model can propose search fields, but it does not own prices, authorize
cart mutations or approve checkout. The commerce layer independently
revalidates the current catalogue, profile, quote and consent.

See [architecture details](ARCHITECTURE.md) and [system flows](docs/SYSTEM_FLOW.md).

## Quick start — local, no API key required

This repository contains source only. Obtain the authorized original v1
catalogue ZIP separately, keep it unchanged and place it inside `data/`.
The import verifies its pinned digest. Do not publish the organizer dataset
without permission.

Python 3.12 was used in the build workspace; Windows Python 3.14 has been used
for local regression. From the repository root in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m twiggy_catalog
.\.venv\Scripts\python.exe run.py --local --port 8010
```

Open `http://127.0.0.1:8010/account`. Create a unique username (3–32 letters,
digits or underscores, not an email address) and a private password with at
least 12 characters. Use a temporary demo account.

| Local endpoint | Purpose |
| --- | --- |
| `/account` | Account and assistant UI |
| `/docs` | API documentation |
| `/health` | Liveness |
| `/ready` | Readiness |
| `/mcp` | Authenticated Streamable HTTP MCP |

### Suggested demonstration

1. Search for meals within a budget and a delivery estimate.
2. Inspect a recommendation or exact trade-off in the Decision panel.
3. Add an available dish and review the simulated cart.
4. Cancel the quote and show that stale confirmation is rejected.
5. Request a fresh quote and explicitly confirm the simulated order.
6. Inspect the tool activity and local analytics.

See the [reviewer guide](docs/JUDGE_GUIDE.md) and [demo script](docs/DEMO_SCRIPT.md).

## Evaluation evidence

Recorded checkpoints are historical, not claims about an official competition
or newly generated reports. The Step 60 Windows full regression completed.

| Metric | Observed result | Scope |
| --- | ---: | --- |
| Focused Python tests | 209 passed | Step 61 build workspace subset |
| Scripted agent scenarios | 19/19 | Hand-authored tool trajectories |
| Scripted conversational turns | 80/80 | Scripted MCP transport |
| Local planner exact matches | 24/24 | Separate parser benchmark |
| Local sample full passes | 35/40 (87.5%) | 1 partial, 4 failures; Step 60 Windows |
| Simulated receipts | 17 | Same local sample run |
| Mixed ranking jobs | 48/48 parity | Local algorithm output equivalence |

The sample audit attributed four non-passes to no eligible source match
and one to a saved-budget expectation conflict. Results and constraints are
not changed to inflate a score.

Recreate fresh evidence from this exact source revision:

```powershell
.\.venv\Scripts\python.exe -m twiggy_submission.finalize
```

For the optional actual Chromium smoke, install Playwright and its Chromium
browser, then run the finalizer with `--browser`. See
[Step 61 browser verification](docs/STEP61_BROWSER.md).

The source-only archive and fresh evidence are generated under `release/`.
Historical report hashes belong to their earlier source revision; rerun after
documentation or code changes if an exact current manifest attestation is
required.

## Project layout

| Location | Responsibility |
| --- | --- |
| `twiggy_genie/` | Orchestration, plan validation and specialist routing |
| `twiggy_mcp/` | Authenticated typed MCP transport |
| `twiggy_catalog/`, `twiggy_search/` | Original catalogue verification and constrained search |
| `twiggy_auth/`, `twiggy_orders/` | Account isolation and simulated order lifecycle |
| `twiggy_graph/`, `twiggy_pareto/`, `twiggy_negotiate/` | Discovery and decision algorithms |
| `step11/`, `step12/` | Account UI and browser/mocked tests |
| `twiggy_submission/`, `evals/` | Verification and evaluation |
| `twiggy_deploy/`, `twiggy_security/` | Startup checks and input boundaries |

## Scope and limitations

- All ordering, prices/availability data and delivery estimates are catalogue
  simulation, not live restaurant or payment integration.
- Catalogue tags do not guarantee real-world allergy safety.
- Local test counts do not establish official judge results, production
  security certification, live-provider accuracy or API throughput.
- Actual Docker execution, public HTTPS deployment and a full browser/device
  matrix are not claimed here.
- AI assistance was used during implementation, tests and documentation;
  disclose the actual extent according to the organizer's rules.

For full historical feature explanations and usage examples, see
[extended project documentation](PROJECT_FEATURES.md).

## Organizer MCP contract

POST /api/eval/token with JSON {"city":"Bengaluru","diet":"veg","allergens":["peanut"],"budget":500} returns a fresh isolated bearer token. Tokens expire in one hour. The endpoint is rate limited.

Connect an authenticated Streamable HTTP MCP client to /mcp.

Required tools: search_restaurants, get_menu, add_to_cart, view_cart, preview_order, place_order, track_order, cancel_order.

Fetch cart revision before mutation. Preview returns confirmation_id, identical to quote_id. Explicit confirmation and high-value second approval remain mandatory. Cancellation is owner-scoped and unavailable after dispatch. All orders are simulated.
