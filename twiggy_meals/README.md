# Step 23 — Smart meal and budget optimizer

Additive feature, no change to the original ten MCP tool names. The group
planner is not an LLM and does not call external inference. It deliberately
accepts a bounded, explicit grammar instead of silently interpreting an
unknown restriction.

## Demo

From account chat or CLI with the updated server:
- `meal for 4 under 1500 veg no peanut`
- `add meal 1` (choose a returned result using its number)
- `preview`
- `confirm` (and `confirm again` only if asked)
- `status`

Variations: `meal for 3 up to 900 jain no dairy, peanut within 40 minutes`.
A plan is an advisory choice, not a cart change. "Under" is strict, "up to" is
inclusive. Unknown restrictions are rejected. For changes, clear and replan;
the existing saved user profile is never relaxed. Each person is allocated one
catalogue serving; portion sizes, nutritional suitability, cross-contact and
ingredient completeness cannot be guaranteed. All purchases are simulated.

## Design

For every eligible restaurant, process dishes in sorted ID order. State
`(count, subtotal)` holds the best plan for that many servings at exactly that
integer subtotal. For each dish, try zero to remaining guest count copies.
A transition adds the quantized rating (100 points per rating unit) per
serving and a 40-point once-per-distinct-dish variety bonus. Keep only the
best score, then lexicographic IDs for deterministic ties. At the required
count, pick the highest score, then lower spend, and stable IDs. Across
restaurants, return at most three plans (one per restaurant).

With N eligible dishes, P guests, B integer INR budget, the upper bound is
O(N × P² × B) DP transitions; retained state count is O(P × B) per restaurant
(each state carries up to P line entries). P≤6 and B≤5000 bound work.
This optimizes the specified heuristic, not a learned recommendation objective.

The planning endpoint is read-only. Selection accepts IDs, counts, original
constraints and expected total. The commerce transaction revalidates current
profile, open status, city, restaurant consistency, tags, requested diet,
ETA, exact total, and empty cart revision before saving the entire set. The
existing quote and consent workflow remains unchanged. The browser/CLI
requires explicit selection. A direct external MCP client remains responsible
for carrying its user's constraints and authenticating the user.

## Tests

`python -m unittest twiggy_meals.test_meals -v` (80 seeded brute-force comparisons
plus determinism, grouping, variety, exact parsing and rejection).

`python -m twiggy_meals.check` (real loopback MCP using official data, temporary
accounts, stale revision, wrong price, over-budget, ETA, allergen metadata,
mixed restaurant rejection, atomic failure, session isolation, cancel,
re-preview, explicit placement). `python check_all.py` includes these tests and
earlier regression/evaluation suites.

The full expanded official brief and bonus list have not been provided.
This feature is a candidate enhancement, not a guaranteed bonus score.
