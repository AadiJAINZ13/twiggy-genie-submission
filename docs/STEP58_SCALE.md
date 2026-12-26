# Step 58 — exact ranking scalability and local performance evidence

Cumulative release based on Step 57. Step 56 Windows result was confirmed
by screenshot; Step 57 Windows result has not yet been supplied.

## Implementation
- Pareto frontier: replace quadratic pairwise comparisons with lexicographic
  sweep, compressed ETA coordinates and a prefix-minimum Fenwick tree.
  Exact O(n log n) time and O(n) auxiliary space for the frontier; all
  ties, ranking labels, ordering, regret scores and output bounds preserved.
- Graph: request-local node interning and deduplication of identical
  name/cuisine-derived links; render provenance only for the returned
  rows. All eligible candidates still participate, and graph counts,
  traversal, full path provenance and stable ordering remain identical.
  The node lookup adds request-local bookkeeping, not a shared cache.
- No changes to catalogue source, eligibility filters, profile constraints,
  write capabilities, confirmation, network or model invocation.
- Independent reference implementations retain quadratic frontier and
  original graph logic. 12 new tests include all 256 subsets of a small
  grid, 100 seeded frontier cases, 48 catalogue graph comparisons,
  1,000-row fixtures, complete response parity, concurrent independent
  ranking and no mutation of input.
- Bounded 4-thread, 48-job mixed local workload. Existing real local
  concurrency integration check adds 16 read-only turns across four
  disposable sessions; it must verify exact private receipts and zero
  leaked reservations on Windows.

## Measured five-round interleaved benchmark (build machine)
| Workload | Reference median | Optimized median | Ratio |
| --- | ---: | ---: | ---: |
| 100 all-nondominated synthetic vectors | 0.856 ms | 0.115 ms | 7.46x |
| 500 all-nondominated synthetic vectors | 26.630 ms | 0.843 ms | 31.60x |
| 1000 all-nondominated synthetic vectors | 104.696 ms | 2.552 ms | 41.02x |
| 1000 catalogue vectors, synthetic 10-minute travel | 3.146 ms | 0.732 ms | 4.30x |
| 18 original-catalogue graph queries | 281.006 ms | 138.170 ms | 2.03x |

Mixed in-process workload: 48/48 parity, four threads, 0.774 seconds wall
time, 62.01 jobs/second, per-job median 83.794 ms, p95 104.262 ms.
Reference is an independent straightforward quadratic comparator; graph
reference freezes Step 57 construction and eager rendering. Timings are
descriptive and machine-specific, not HTTP latency, production throughput,
external stress test, or official judge score. No external traffic or live
model request. Catalogue ETA component in this microbenchmark is synthetic.

## Verification
Build workspace: 181 focused tests passed (172 previous-and-new suites
plus 9 existing security/deployment tests). 19/19 scripted agent scenarios,
80/80 turns, zero unexpected mutation attempts, local parser 24/24 cases.
JS voice/render, Python compilation, source manifest and original dataset
checksum passed. Full Windows/backend regression and actual local HTTP
soak are pending: SQLAlchemy and argon2 unavailable in build environment.

Run:
    python -m unittest twiggy_perf.test_rank_scale -v
    python -m twiggy_perf.rank_bench --rounds 5
    python check_all.py

Benchmark report generated locally at evals/rank_benchmark_local.json.
