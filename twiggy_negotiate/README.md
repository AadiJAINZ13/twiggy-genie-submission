# Step 48 — Constraint-aware preference negotiation

Example in local chat: search `veg under 2 no peanut` (intentionally tiny test budget), then `negotiate`. The reply shows minimum feasible single changes and exact commands such as `accept budget <amount>` or `accept eta <minutes>`. Values are measured against the current catalogue, not invented.

The authenticated `negotiation_options` MCP tool and POST /me/negotiation use existing hard filters. First check the original request. Only when it has no matches, independently re-run the filters with its explicit budget cap removed (saved profile budget still applies) or explicit ETA cap removed (budget still applies). Determine the minimum matching value and count. No combination of changes, no diet, allergen, quantity, city, open status, name, cuisine, spice, or saved profile relaxation. If no single feasible change, return no offer. No account, cart, memory or order writes.

Chat mode currently supports literal searches with an empty cart and no matching results. An offer is one-turn, bound to the active typed filters, and consumed by acceptance. Exact field/value must match a presented offer and a fresh authenticated counterfactual. If any other command occurs, the offer expires. Acceptance re-runs normal eligible search with only that explicit field changed; it never adds a dish or confirms an order. Independent checkout validation remains in place. External MCP consumers receive read-only proposals, not permission to mutate user state.

ETA is simulated. Catalogue allergen tags are not a real-world safety guarantee.

## Verify
- python -m unittest twiggy_negotiate.test_negotiate -v
- python -m twiggy_negotiate.check
- python check_all.py

Tests include minimum thresholds, immutable profile cap, no combined relaxation, exact consent and stale offers. Step 48 real MCP and full backend regression are pending on Windows. See docs/step48_checks.json.
