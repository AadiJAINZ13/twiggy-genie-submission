# Step 54 — Bounded fault recovery and exact-quote reconciliation

## Runtime changes
- The agent retries only explicitly allowlisted read-only tool calls, at most
  once, with identical arguments, a 150ms delay, and an 8-second timeout per
  attempt. Recognized transient transport exceptions and structured 500, 502,
  503, 504 responses qualify. No automatic retry on 401, 403, 409, 422, 429 or
  unclassified protocol exceptions. Writes have a 12-second timeout and no
  automatic replay. Existing web turn timeout remains 45 seconds.
- A failed or cancelled confirmation, ambiguous cancellation, or malformed
  confirmation response revokes local consent and holds the exact quote in
  the current Genie session. Repeated confirm, new search, cart writes and
  profile edits are blocked until recovery. Cart inspection remains available.
  No quote ID or challenge is included in the recovery UI.
- Explicit `recover checkout` calls a new typed MCP tool, `recover_checkout`,
  routed only to the Safety specialist. The authenticated server serializes
  recovery against confirmation using SQLite BEGIN IMMEDIATE. The database
  either returns the existing owner-scoped simulated receipt or deletes that
  owner's exact uncommitted quote/challenge. Late confirmation of a revoked
  quote is rejected. Recovery cannot place an order or change cart quantities.
  Repeating recovery is safe, but the client never automatically replays it.
- A failed cart mutation drops stale local selection and filters so a new
  explicit action and fresh cart review are required. Read failures don't
  automatically change the user's constraints or retry the LLM provider.
- Browser hides checkout controls when recovery hold is shown, offers a
  recovery button and shows per-turn read retry count. On transport failure
  the cart displays explicit check/recovery actions rather than old confirm.

## Usage
In the signed-in chat, if a checkout outcome is uncertain, press
**Recover checkout**, or type `recover checkout`. This may cancel the
uncommitted preview; it never places a new order. If the receipt already
exists, the recovered order ID can be tracked using `status`. If no order
was committed, review the cart and clear it before a new search/preview.

Recovery hold is per in-memory conversation. Do not sign out, reload or
restart during uncertain checkout; automatic cross-session receipt discovery
is not implemented. A successful read retry uses the existing MCP connection;
a broken connection may still require a new user turn. The application is a
simulated commerce demo, not production financial transaction infrastructure.
No claim of exactly-once external delivery or availability SLA.

## Verification
```powershell
.\.venv\Scripts\python.exe -m unittest twiggy_recovery.test_recovery -v
.\.venv\Scripts\python.exe -m twiggy_agent_eval
.\.venv\Scripts\python.exe check_all.py
```
15 recovery unit tests cover retries, ceilings, cancellation, unknown writes,
invalid replies, exact quote recovery, SQLite owner isolation and late-confirm
revocation. The SQLite unit tests use independent fixtures, not the full
service. Three real-service tests added to twiggy_orders.test_orders and
authenticated MCP checks extended to cover receipt recovery and revocation.
Full backend/Windows and actual browser/Docker checks are pending due to
missing build-workspace backend dependencies. Existing 19 scenarios / 80
scripted agent turns still pass. Total focused unit tests: 113.
