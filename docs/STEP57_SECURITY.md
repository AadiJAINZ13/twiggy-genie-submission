# Step 57 — defensive boundary hardening

Cumulative release based on Step 56. The user's Windows screenshot displayed
FINAL_CHECKS_COMPLETE and STEP 56 ALL CHECKS COMPLETE.

## Changes
- Shared strict JSON reader rejects duplicate fields, malformed UTF-8,
  isolated Unicode surrogates, non-finite numbers, excessive nesting,
  overlong numbers and oversized JSON. Valid multilingual text is preserved.
- Unified HTTP launcher, local account web, commerce and MCP gateway apply
  the bounded request guard. Repeated singleton security/framing headers
  and conflicting framing are rejected before dispatch. Body intake is
  limited to 64 KiB and eight seconds. Nonempty bodies require JSON except
  the existing PNG OCR endpoint. Existing JSON schema validation still
  enforces semantic constraints, auth and explicit order consent.
- Model envelope and search-plan JSON are parsed strictly before typed
  Plan validation. Provider errors remain sanitized. The in-memory
  provider request/token telemetry remains intact for valid responses.
  Invalid planner results do not obtain tool authority.
- Added deterministic synthetic boundary tests. Extended authenticated
  analytics and deployment checks to verify rejected requests do not
  create chat turns or disclose another session's trace.
- No external target scanning, network load testing, new write capability,
  new dependency or real payment. All orders remain simulated.

## Evidence
18 new deterministic boundary tests pass. Build workspace: 160 focused
tests from the prior suites plus new boundary suite, and 9 existing
security/deployment tests, total 169. Scripted agent evaluation: 19/19
scenarios, 80/80 turns, zero unexpected mutation attempts; local planner
benchmark: 24/24. JS voice/render checks and Python compilation passed.
Full Windows and authenticated integration regression remain pending in
the build workspace (missing SQLAlchemy and argon2). Model responses are
synthetic; no live inference was used. These controls are not a penetration
test, formal proof, official competition score or production security
certification. The response JSON limit is a parsing limit, not a network
response streaming cap. Deployment proxy/TLS and real browser/device
compatibility require separate verification.

Run:
    python -m unittest twiggy_security.test_boundary -v
    python check_all.py

The existing repository audit can additionally be run with:
    python -m twiggy_security.check
On an actual Git repository, the optional --git mode checks its tracked
and reachable history separately. No real credentials belong in this ZIP.
