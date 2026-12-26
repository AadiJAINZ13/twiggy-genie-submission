# Step 55 — Intelligent catalogue feature cache

## Design
A bounded in-process TTL/LRU cache memoizes deterministic lexical features
of exact public catalogue dish names and cuisines. Semantic and graph
retrieval share the same immutable feature object. The key is a fixed
schema label plus exact name and cuisine; no user prompt, user ID, profile,
coordinate, price, cart, order, token or provider response is included.
There is no query-response cache. Both APIs still authenticate, apply saved
profile and explicit filters to fresh catalogue rows, then recompute TF-IDF
statistics, graph topology, ranking, score explanations and all price,
rating, ETA and tag projections on each call.

The cache is 1,024 entries, TTL 300 seconds (not extended by reads), LRU
eviction, lock-protected single fill for bounded pure computation and
immutable values. Keys over 160 characters per string bypass the cache.
The curated alias/stop/concept tables are read-only for the process;
label changes create a new key immediately, and restart clears the cache.
No external Redis dependency, disk storage, provider cache or account
personalization cache. The normal checkout checks are unchanged.
Set `TWIGGY_DISABLE_FEATURE_CACHE=1` in the server environment to disable
new cache accesses; restarting clears retained process memory. No public
cache stats API or account-keyed cache is exposed. Counters are available
to the local benchmarking command.

## Checks
```powershell
.\.venv\Scripts\python.exe -m unittest twiggy_cache.test_cache -v
.\.venv\Scripts\python.exe -m twiggy_cache.bench --rounds 3
```
Cache unit suite: key bounds, expiry, LRU, error handling, thread safety,
single fill, immutable labels, reference feature weights, stale name changes,
fresh prices/allergens/eligibility, disabled mode and enabled/disabled
ranking parity. Benchmark generates `evals/cache_benchmark_local.json`;
report is deliberately not included in the source manifest. The full
regression includes cache tests, benchmark, and real authenticated semantic
and graph checks for warm results vs disabled results.

## Evidence and limitations
A build-workspace comparison against Step 54's exact previous rankers
matched all 96 queries (6 cities x 8 phrases x 2 rankers). The independent
benchmark uses the original archive's 2,775 open dish rows and 230 distinct
label pairs. It interleaves disabled and warm-cache ranking with equality
checks, 36 rank queries per round over 3 rounds, no database/auth/LLM.
The latest observed median per full rank batch: 827.518 ms disabled,
333.311 ms warm (2.48x). Public-label feature construction alone:
93.363 ms disabled, 5.058 ms warm (18.46x). Repeated fixture workload
is not production traffic; timings vary per machine. No claim of search
API end-to-end latency improvement or official competition score.

130 focused unit tests passed including 12 new cache tests, 19/19 scripted
agent scenarios and 80/80 turns, 24/24 local planner benchmark, JS mock
checks and Python compile. Step 54 Windows all-check marker provided
after fixing explicit SQLite connection closure; preserved in this release.
Step 55 full authenticated/backend Windows, Docker and real browser testing
remain pending.
