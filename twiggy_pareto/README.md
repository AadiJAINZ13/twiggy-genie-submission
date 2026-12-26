# Step 47 — Pareto multi-objective optimization

Explicit chat: `pareto | veg | under 300 | no peanut | within 30 minutes`.
REST: authenticated POST /me/pareto. MCP: authenticated pareto_search, the 23rd tool by source inventory. Use current profile and all requested hard filters before optimization. Supply both coordinates for simulated ETA. No external provider, no history, no new write operation. Selection, preview and confirmation are unchanged.

The exact Pareto frontier includes every eligible dish for which no other eligible dish is no worse on all three objectives and strictly better on at least one. Objectives: minimize quantity-adjusted total price, minimize simulated ETA, maximize catalogue rating. Equal objective vectors do not dominate each other. Multiple valid options can remain.

Compare distinct objective vectors exactly with an O(n²) worst-case bound; reject more than 1000 eligible rows. Results prioritize the balanced representative (minimize worst normalized regret relative to the frontier range), lowest-price, fastest and highest-rating representatives, then remaining frontier entries. Representatives may coincide; ties break deterministically. Balanced means minimax normalized regret, not an objectively universal best choice. Limit 1–20; report total frontier, eligible count, dominated count and truncation. Zero-range objectives contribute zero regret. No missing ETA substituted.

Allergen tags do not prove allergy safety, rating is catalogue metadata, ETA is simulated; only explicit user cart and quote actions can mutate state.
 
## Checks
- python -m unittest twiggy_pareto.test_pareto -v
- python -m twiggy_pareto.check (real local HTTP/MCP and independent source-data oracle)
- python check_all.py
See docs/step47_checks.json. Step 47 backend integration and full regression are not yet verified in the build workspace due to missing dependencies; execute on Windows before treating it as a verified checkpoint.
