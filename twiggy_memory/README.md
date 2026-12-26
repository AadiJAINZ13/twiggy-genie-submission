# Step 24 — Opt-in conversational search memory

The assistant supports compound deterministic edits for ordinary dish
searches and one explicitly saved search per authenticated account.

## Example

1. Search `spicy veg under 300 within 30 minutes no peanuts`.
2. Refine `sirf dosa dikhao, within 25 minutes aur no dairy`.
3. `save search` saves the typed parameters, replacing the previous saved
   search if present.
4. Sign out and in again. `recall search` reruns the saved search against
   the current catalogue and profile. No automatic recall occurs.
5. `forget search` deletes the saved template. The active profile and cart
   remain unchanged; pending agent consent is invalidated.

Before recall, explicitly clear an active cart or reset an active search.
Save supports ordinary dish searches only, not group meals. You may also
type `search yaad rakho`, `saved search dikhao` or
`saved search bhool jao`. Compound edits accept comma, English "and" and
Hinglish "aur" between independently valid clauses (max five); vague or
unsupported clauses fail without changing any previous search filters.
Two edits of the same scalar field require clarification; exclusions may
accumulate. Old displayed options are invalidated on a failed refinement.

## Design and privacy

- `PUT/GET/DELETE /me/search-memory` share existing bearer authentication.
- `saved_searches` has a unique primary key owner, associated with an account.
  SQL uses parameters and SQLite enforces isolation through owner predicates.
- Stores bounded, typed query/cuisine/restaurant substrings, diet, budget,
  quantity, ETA, spice and exclusions, plus update timestamp.
- Does not store the raw chat transcript, provider credentials, session tokens,
  coordinates, order history, selections or quote/consent state.
- Database is local/private and should be on a restricted hosting volume.
  Deletion removes the logical database row (not a forensic-erasure guarantee).
- The three new MCP tool names are `save_search_memory`, `get_search_memory`,
  `delete_search_memory`. Existing tool names are unchanged.
- Recall re-queries `search_dishes` using the current authenticated profile;
  there is no automatic order action or external model call on recall.
- A changed profile can reduce results or reject an incompatible saved search.
  The memory template cannot override the profile.

## Checks

`python -m unittest twiggy_memory.test_memory -v`: four unit tests including
multiple subsets of invalid schema/edit cases.

`python -m twiggy_memory.check`: real MCP over loopback, isolated accounts,
logout/login persistence, changed saved budget, authenticated no-store HTTP
response, invalid owner and quote fields, explicit delete, consent invalidation.

`python check_all.py`: includes previous suites plus memory suite.
No public hosting, live LLM external inference benchmark or official hidden
grader is asserted. Exact expanded contest brief and bonus list remain unknown.
