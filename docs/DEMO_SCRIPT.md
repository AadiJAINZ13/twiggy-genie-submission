# Suggested 4-minute demo

Use a fresh Bengaluru vegetarian demo account, no peanut tag, budget INR 299.
Run the local application before recording. Keep all user/secret fields and
actual credentials out of the recording. Speak in your own words. No actual
food or payment transactions occur.

| Time | Action | Expected behavior |
|---|---|---|
| 0:00–0:30 | Explain the architecture diagram and show the account screen | Local rules badge or actual tested live mode |
| 0:30–1:20 | Enter `spicy veg under 300 within 30 minutes no peanuts` | Four validated catalogue options on the supplied data/profile; inspect explanations |
| 1:20–2:05 | `add 1`, `preview`, `cancel`, `confirm` | Cancelled quote cannot be confirmed |
| 2:05–2:35 | `preview`, `confirm`, `status` | New explicitly approved simulated receipt and status |
| 2:35–3:05 | `recommend rated \| veg \| under 300` | Eligible rating-ranked options; explanations; no history use |
| 3:05–3:30 | Show MCP activity, specialist trace and private runtime analytics | Actual tool events; no secret key or fabricated accuracy metric |
| 3:30–4:00 | Show the recorded evidence and pending public/live tests | 35/40 full local sample passes, not a judge score |

Optional bonus demo: set a new compatible profile/budget, use
`meal for 4 under 1500 veg no peanut` and inspect an eligible meal
if available. Use fresh search context for each scenario. Never change
preferences silently to force a match.

## Interview preparation: questions to answer honestly
- Why not let the LLM directly place an order? Explain capability boundaries.
- Why normalized SQL tables? Explain filtering, indexing and data integrity.
- Why dynamic programming? Discuss the bounded servings and budget state.
- Why sparse TF-IDF instead of neural embeddings? Small catalogue, offline
  reproducibility and limited semantic coverage.
- What happens under concurrent confirmation? Explain cart revision,
  transaction serialization, quote authority and idempotent receipt.
- Why only one worker? Explain in-memory conversation state, admission
  counters and throttling; describe a future shared database/session store.
- What failed in evaluation? Explain unavailable catalogue matches and
  saved budget conflict. Never claim the official grader passed.
- What did you personally implement/review? Describe your actual work and
  AI assistance, not a fabricated contribution.


## Final release demonstration (Step 60)
Use the freshly generated final_submission_report.md rather than treating
historical results as current. In the discussion, distinguish scripted agent
trajectory tests, local parser accuracy, and the separate 40-case sample.
Show one no-match or rejected stale approval, not solely a success case.
Use a synthetic demo account, and never show credentials or personal data.
