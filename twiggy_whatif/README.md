# Step 49 — What-if planning engine

Chat: after a literal search with empty cart, type `what if budget 500 | eta 40 | quantity 3`.
Each case is independent relative to the baseline; never cumulative. Supported dimensions are explicit requested budget (INR), simulated ETA (minutes), quantity. Maximum three scenarios, one per field. Bounds match the existing filters. Unknown dimensions, duplicate fields, invalid types and out-of-range values are rejected.

Authenticated REST POST /me/what-if; MCP what_if_compare (25th tool by source inventory). The original request and each scenario independently apply existing profile and hard SQL filters. Return match count, cheapest subtotal, fastest simulated ETA and highest catalogue rating; extrema may describe different dishes. Effective requested value is shown, including the saved-profile budget clamp. No options, dish IDs or new selection tokens are issued. No provider call, history read, profile edit, cart edit or order. Chat comparison leaves search filters and prior selections unchanged; ordinary turn-level proposal expiry remains. During checkout refuse the scenario and invalidate the existing quote using the previous consent policy, requiring a new preview. No cart change. API is read-only even when called directly.

Architecture notes:
- Typed schema and server-side authorization are enforcement. MCP read-only tool annotation is a discoverability hint, not security.
- At most four catalogue queries (baseline + three scenarios), through existing read-only catalogue dependency. The source catalogue is local and static; no new cache or persistent state.
- Do not conflate hypothetical aggregate extrema with a single optimal dish, real tracking, or an allergy guarantee.
- Keep what-if separate from user-approved negotiation: no acceptance path or write action is authorized by what-if.

Research references:
- MCP public tool specification and user confirmation guidance: https://modelcontextprotocol.io/specification/2025-11-25/server/tools
- SQLite query-only pragma and its limitations: https://www.sqlite.org/pragma.html#pragma_query_only
- SQLite transaction semantics: https://www.sqlite.org/lang_transaction.html

Checks:
- python -m unittest twiggy_whatif.test_whatif -v
- python -m twiggy_whatif.check
- python check_all.py

Real HTTP/MCP and full Step 49 regression remain pending until Windows execution. See docs/step49_checks.json. Original dataset and earlier functionality retained.
