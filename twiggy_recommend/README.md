# Step 26 — Personalized content-based recommendation engine

## Try it

- `recommend | veg | under 300`: explicitly request recommendations using
  your own recent simulated orders.
- `recommend rated | veg | under 300`: rank by catalogue rating without
  accessing history.
- Refine with e.g. `within 30 minutes, no dairy`. Use `new search` before
  switching modes.
- Select a real resulting dish using `add 1`, `preview`, and explicit
  `confirm`. Recommendations do not create carts or orders.
- A new account has no order history, so personalized mode falls back to
  catalogue ratings. A recallable search template remains a separate feature;
  recommendation mode is not persisted by that template.

## Design

Inputs are the existing authenticated profile and typed filters, applied
first by the commerce catalogue filter through existing profile policy.
For personal mode only, read the most recent 20 committed simulated order
snapshots of the current owner. Map their dish IDs to current catalogue
names and cuisines, not menu descriptions. Normalize known size/variant
suffixes (Regular/Large/Special/Combo). A recent order contributes
recency mass 0.85^index, shared among its valid line items regardless of
quantity. Normalize the dish-type and cuisine affinity maps by total mass.
Use the median historical per-serving price (unweighted) for price affinity.

Personal score = 0.50 × normalized catalogue rating
+ 0.30 × dish-type affinity
+ 0.15 × cuisine affinity
+ 0.05 × price affinity.

Price affinity = 1 - abs(new price - median unit price) /
max(new price, median unit price, 1).

No-history mode uses normalized catalogue rating only. Ties break by
rating, subtotal, ETA if known, and stable dish ID. Candidates returned
are real catalogue dishes, with concise explanations. No neural model,
collaborative filtering across accounts, training pipeline, external
provider or additional persistent user data is introduced. Ranking is
a deterministic content-based heuristic; rating is not popularity.
The profile policy never relaxes constraints to increase a score.

The request flag `use_history` defaults to false. The agent uses true
only for the explicit recommendation command. No prior raw order
snapshots, tokens, quotes, IDs or other-user records are returned.
Existing simulated orders remain in the private account DB independently
of recommendation mode. Users can avoid accessing this history by using
rating-only mode; this does not delete transactional order records.

## API and tests

Authenticated optional `POST /me/recommendations` and additive
`recommend_dishes` MCP tool. The original tool names remain unchanged.
No order placement or database mutation occurs during recommendation.

`python -m unittest twiggy_recommend.test_recommend -v`: 6 unit tests
cover cold start, variants, recency, quantity independence, history bound,
determinism and invalid explicit filters.

`python -m twiggy_recommend.check`: real loopback MCP, cold start, rating-only
no-history access, two separate accounts, actual simulated checkout history,
personalized rank, stricter updated profile against original catalogue data,
invalid requests, stale options and explicit consent.
`python check_all.py` includes all prior and new regression suites.

This is not an official hidden-test or live-hosted result. The full expanded
challenge brief and bonus list remain unverified.
