# Step 56 — session observability and sanitized traces

Step 55 Windows screenshot displayed STEP 55 ALL CHECKS COMPLETE. This
cumulative release extends the existing account Analytics tab; no new
ordering capability, retry permissions, ranking logic or model requests.

- MCP activity measures each authorized dispatch attempt, including failed
  read attempts and retries; tool-level errors count as failures.
- Session metrics expose read retries, recovery-pending turns, omitted
  tool-attempt count, actual provider request starts and reported token usage.
- Candidate slots, outcomes, HTTP status (when available), measured durations
  and token counts are recorded independently. A cooldown/configuration
  skip is not a started request. A missing usage total is null, not zero.
  A partial total is explicitly marked incomplete.
- Use Analytics > View sanitized trace JSON to view and copy the local
  session report. POST /account/trace requires the same-origin header,
  signed-in session and revalidated commerce token. No public endpoint,
  extra dependency, external observability service or persistent log.
- Rolling 100 turns, 64 retained dispatch attempts per turn, at most two
  routed model candidates. Sequence numbers are session-local. No prompts,
  raw model output, model IDs, credentials, cart contents, order IDs or
  account profile are in the exported trace. Keep timing metadata private.
- Durations are measured in process, not network-only timing. Logical
  outcomes are not an official accuracy score. Provider statistics cover
  configured routed model requests; no provider-provided usage is invented.
  Interrupted MCP attempts are marked failed, not necessarily rejected by
  the remote service. No billing estimates or live-model performance claim.

## Verification
Run `python -m unittest twiggy_analytics.test_trace -v`,
`python -m twiggy_analytics.check`, and `python check_all.py`.
The account check tests isolation, logout/revocation, no-store, same-origin
and trace consistency against the actual local MCP stack. Build workspace:
12 new focused tests, 142 total focused tests passed, JS voice/render checks
passed, agent trajectory 19/19 scenarios and 80/80 turns, local planner
benchmark 24/24. The authenticated runtime check and full Windows regression
remain pending (build environment lacks argon2/SQLAlchemy). No live API was
called. Original catalogue archive remains unchanged.
