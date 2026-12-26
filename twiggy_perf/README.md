# Catalogue performance and deployment smoke testing

The optimized search keeps the same filters and response schema. It replaces
price multiplication with equivalent integer floor division (positive quantity),
pushes excluded allergen tags into SQL via NOT EXISTS, projects only required
columns (no ORM object graph), computes simulated travel once per restaurant per
request, and retrieves complete allergen tags in batches of at most 400.
It defensively rechecks excluded tags. There is no shared result cache; profiles,
cart state and checkout are not cached or changed.

## Reproduce
```
python -m unittest twiggy_perf.test_perf -v
python -m twiggy_perf.bench --rounds 10
python -m twiggy_perf.smoke
python check_all.py
```

The benchmark compares against the Step 28 search function using identical
input/output including order, prices, tags, ETA and result counts. It uses fresh
SQLAlchemy sessions, warm-up calls and interleaved timing order across twelve
scenarios. Timing is local catalogue-query time, not API/network/LLM latency.
Median and nearest-rank p95 are descriptive measurements, not speed guarantees.
The separate parity tests cover 36 seeded randomized queries and a temporary
catalogue copy to verify price/quantity boundaries and absence of stale tags.

The smoke test starts the real `main:app` on a temporary loopback port, with a
temporary user database, local rules, no API key and no external calls. It
exercises health, account UI serving, origin protection, login, chat over MCP,
cart, review, simulated checkout and logout. It does not open a browser.

## Before public deployment
- Rebuild/verify the official catalogue using `python -m twiggy_catalog`.
  The original approved dataset ZIP is required; it is deliberately excluded
  from source-only upgrade ZIPs and Git commits.
- Choose a public HTTPS origin and reverse proxy; set TWIGGY_PUBLIC_ORIGIN to the
  exact origin, PORT to the bound internal port, and TWIGGY_USER_DB to a
  persistent private writable storage location. Keep the database and API key
  out of Git and web-accessible paths.
- One application process only: browser conversation state and auth rate
  limits are process-local. Multiple workers need shared session/state design.
- Use private environment variables for the provider credentials and model.
  Verify the actual live model separately. Local smoke tests do not prove
  external provider availability, HTTPS, container build or public reachability.
- Check public account login, MCP authentication, restrictive profile behavior,
  safe simulated checkout, and persistent data after restart before submitting.
  Do not claim real order/payment capability.


## Step 58: exact ranking scalability
The Pareto skyline now uses a lexicographic prefix-minimum sweep, and
graph retrieval reuses request-local nodes and builds evidence only for
returned results. Output parity is checked against independent reference
implementations. See docs/STEP58_SCALE.md for measured timings, bounded
concurrency checks and limitations; no external service benchmark claim.
