# Step 61 — Usability and verifiable browser testing

## Confirmed baseline
Step 60 Windows screenshot showed FINAL_RELEASE_GATE_OK and
STEP 60 ALL CHECKS COMPLETE. The recorded 40-case local sample was 35
full passes (87.5%), 1 partial and 4 failures, with 17 simulated orders.
The audit classified four non-passes as no eligible source match and one
as saved-budget expectation conflict. No evaluation data were changed.

## Improvements
- A username format hint aligns the HTML with the backend schema.
- Client validation catches invalid usernames and password lengths before
  sending a credentials request. The server remains authoritative.
- An accessible password visibility toggle defaults to masked and resets
  before authenticated requests; login still clears the field.
- Account activity and errors are announced using live status/alert regions.
- The full release runner uses UTF-8 for redirected child output and
  emits CHECK_STEP progress instead of appearing frozen. Exit failures
  remain failures; no failed check is bypassed.
- Browser smoke checks invalid username and short password, keyboard
  login, theme, search, cart, cancel/review, simulated receipt, tabs,
  analytics, logout and 390/320px viewport overflow.

## Run on a local Windows machine
Install the normal requirements first. For optional browser tests:
```powershell
.\.venv\Scripts\python.exe -m pip install playwright
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\python.exe -m twiggy_submission.finalize --browser
```
Alternatively set TWIGGY_CHROMIUM to the absolute path of an existing
compatible Chrome/Chromium executable. The browser smoke launches an
isolated loopback server and random temporary demo account, using the
original verified catalogue and a new temporary user database. It does
not access the normal user's account, use an external provider or place
any actual order. The normal release gate is available without --browser.

When browser verification is requested, the release bundle is published
locally only if the complete regression and actual browser smoke pass.
The standard run reports the browser smoke as not run. Even a successful
headless browser smoke is not a real-device matrix or a live deployment.

## Build verification
209 focused Python tests passed, including the new progress/encoding
and accessibility tests; the expanded mocked UI and voice harnesses
passed, 19/19 scripted scenarios, 80/80 turns, 24/24 local planner cases
and 48/48 ranking jobs. The build machine lacks the SQLAlchemy and Argon2
dependencies and its Chromium wrapper has no browser binary, so full
Step 61 authenticated integration and real browser smoke remain pending.
No live provider, Docker, public HTTPS, Git upload, or official judge
score is claimed.
