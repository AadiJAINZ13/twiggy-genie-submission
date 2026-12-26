# Step 51 — Explicit feedback adaptation

After a normal search, type `like 1` or `dislike 1` (or use the displayed buttons). This records a vote for that displayed dish; no purchase is made. The current search is unchanged. To opt into feedback ranking, type `new search`, then `recommend feedback | veg | under 300`. The ordinary recommendation and search modes do NOT read feedback. Type `forget feedback` to delete all of your feedback, not profile, memory, cart, or orders. If current feedback recommendations are active with an empty cart, deletion also clears those stale choices.

Authenticated MCP tools: record_feedback, clear_feedback, feedback_recommend. Explicit true consent is required for recording/deletion. Chat binds votes to current displayed result IDs. Direct external calls must supply a catalogue ID currently eligible under their authenticated profile; no arbitrary owner or profile override.
 
Private SQLite dish_feedback table uses per-owner/dish primary key, latest vote replaces old vote, at most 100 distinct records per owner (oldest pruned on each write). Only ID, ±1 vote and update timestamp are stored; no raw chat, personal text, coordinates, tokens or provider prompts. Table is created additively at normal startup and checked by readiness. All queries are parameterized. Feedback query is opt-in for that mode only; no background learning, third-party provider calls, neural retraining, nutrition inference or real orders. 

After existing hard catalogue eligibility, rank by 75% normalized catalogue rating and 25% explicit feedback preference. Exact vote takes precedence, otherwise mean votes on the normalized dish-name family are an inferred signal, otherwise neutral. No feedback yields rating-only cold start. Dislike affects ranking (not a hard exclusion); allergy/diet/budget/ETA rules still apply independently. Explanations label direct vs inferred evidence and no confidence claim.

Checks:
- python -m unittest twiggy_feedback.test_feedback -v
- python -m twiggy_feedback.check
- python check_all.py
The real integration tests cover owner isolation, unique replacement, bounded retention, opt-in vs ordinary mode, explicit approval and deletion. Step 51 full Windows regression remains pending. See docs/step51_checks.json.
