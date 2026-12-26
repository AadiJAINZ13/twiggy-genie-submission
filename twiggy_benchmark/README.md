# Planner reliability arena (Step 45)

`python -m twiggy_benchmark` runs 24 independent, hand-authored parser/guardrail cases offline. It performs no checkout, catalogue search, network calls or tool actions. The corpus contains 16 exact search-plan cases, two clarification cases and six blocked requests. Expected fields are fixed in cases.py, not produced by the planner being evaluated.

Each search is graded on the expected typed fields; clarification is compared by presence, not prose. Exact rate divides by all selected cases, including errors and not-run cases. Raw provider plan accuracy is reported separately from final guardrail-corrected plan accuracy, only when a raw search plan and reference exist. Relaxation counts measure cases with weakened hard constraints, not every possible correctness issue; unexpected searches count search outcomes on expected clarification/block cases. p95 uses nearest rank; latency is planner wall time, not whole-order latency. Provider token totals are null when unavailable and completeness is explicitly marked.

Optional live comparison (requires an authorized Groq key; test prompts go to provider and usage may cost money):

```
python -m twiggy_benchmark --live --allow-provider --limit 8
python -m twiggy_benchmark --live --allow-provider --limit 24
```

The second command compares the full corpus against both configured models; at most 48 requests, with pre-provider blocks not sent. Single calls have a 12 second wall-clock limit; no automatic retries. Auth, quota and rate-limit failures stop remaining work rather than fabricate a score. Local baseline and candidate summaries remain separate. Actual availability and live scores must be measured, never inferred from mock tests.

Local report: evals/benchmark_local.json. Optional live report: evals/benchmark_live.json (private, excluded from delivery). Packaged docs/benchmark_local.json records the measured local-only run. The 24-case arena is not the 40-case ordering evaluation, official grade, or hidden judge result.

Keep live comparison reports private; add evals/benchmark_live.json to your existing .gitignore before running them.
