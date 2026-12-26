# Constrained alternative discovery

When a normal literal dish search yields zero results, the chat offers an explicit
`alternatives` action. No substitute search runs until the user requests it.

The authenticated MCP tool `suggest_alternatives` first retries the exact query.
If it remains empty, it broadens only the literal dish-name field (`q`) while
retaining cuisine, restaurant, profile city, restaurant availability, diet,
listed allergen exclusions, quantity, spice range, INR subtotal, coordinates
and ETA. The stricter saved budget and profile restrictions also apply.
If there are no eligible candidates, it returns an empty list.

Ranking uses name-token overlap, curated food families, catalogue rating,
subtotal, ETA and ID for deterministic ordering. Unrelated dishes are labeled
"different dish; no verified similarity." It does not claim neural similarity or
ingredient equivalence. Real-world allergies cannot be guaranteed by tags.

Results are read-only; the user must select, preview and confirm. A subsequent
filter refinement retries the original dish search. Alternate results cannot be
saved as literal search memory. A new search, another intervening turn, or cart
change invalidates the pending alternative offer.

```
python -m unittest twiggy_alternatives.test_rank -v
python -m twiggy_alternatives.check
python check_all.py
```

Explicitly asking for alternatives is a separate interaction, so the original
40 single-intent sample score is not inflated by counting a substitute as the
requested exact dish. The separate integration check demonstrates recovery.
