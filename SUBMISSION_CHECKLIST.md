# Submission readiness checklist

## Local reproducibility
- Run the exact dataset import and verification: `python -m twiggy_catalog`.
- Run `python check_all.py` in a clean environment. All tests use temporary
  accounts/databases. The audit produces `evals/accuracy_audit.json`.
- Preserve the original sample report and distinguish sample pass rate,
  unit-test pass count, and local query latency. Never call them a judge score.
- No hidden tests, real-browser device matrix, cloud provider or official
  acceptance testing are implied by these results.

## Optional real-provider test
- Run `python -m evals.live_run --allow-provider` only when ready to send public
  sample search texts to Groq and accept potential provider usage charges.
  Provide credentials through private environment or the hidden prompt.
- Inspect `evals/live_results.json`; keep it separate from local results.
  Provider availability, quotas and model inference can differ.

## Before publishing
- Check actual competition requirements and deadline. Ensure permitted access
  to dataset and source code; do not publish the official ZIP without permission.
- Keep keys, user databases, session data and private logs out of Git.
  Inspect staged and tracked paths before commit/push.
- Use one application process, private persistent writable user state and
  verified catalogue on the host; configure the exact HTTPS public origin.
- Test real public URL from another browser/device: account, chat, MCP auth,
  diet/allergen/budget restrictions, quote cancellation, confirmation and logout.
- Validate external provider and restart persistence. Docker and HTTPS hosting
  are not proven by local smoke tests.
- Prepare the walkthrough with one normal order, one refusal, one explicit
  alternative and one quote invalidation. Explain algorithm tradeoffs and
  limitations. All orders are simulated, and catalogue tags are not a guarantee
  of real-world allergy safety.

## Step 43 reviewer package
- Review docs/JUDGE_GUIDE.md, docs/SYSTEM_FLOW.md and docs/DEMO_SCRIPT.md.
- Verify source and catalogue: `python -m twiggy_submission.check`.
- Optional full rerun: `python -m twiggy_submission.check --full` (local only).
- Review docs/verified_local.json, do not present it as a score from the judges.
- Confirm exact official rubric, deadline, repository visibility, required video
  and hosted endpoint against organizer instructions before submitting.
- Generated evals/submission_evidence.json should be reviewed before commit;
  it contains only aggregate and per-case local test outcomes. Keep private logs
  and any provider diagnostic artifacts out of the repository.

## Step 44 release security gate
- Run `python -m twiggy_security.check --git` before committing and after staging.
- Review [security release instructions](docs/SECURITY_RELEASE.md) and any
  reported issues; do not push until resolved. The scan is read-only.
- Ensure no source dataset archive, account DB, raw provider output or API key
  is accidentally staged or retained in the history being shared.


## Step 60 final gate (current)
- [ ] Run `python -m twiggy_submission.finalize`; inspect FINAL_RELEASE_GATE_OK.
- [ ] Review the generated JSON/Markdown; confirm every reported limitation.
- [ ] Extract the source-only ZIP to a new folder and provide the authorized
  original dataset separately. Re-run the reviewer setup.
- [ ] Review your actual Git repository and reachable history with the
  release security gate before committing or pushing.
- [ ] Test a fresh account and the demo script in an actual browser.
- [ ] Verify the organizer's actual required artifacts and AI-use disclosure.
- [ ] Submit only the approved source/data artifacts and link(s); do not claim
  a verified public deployment or official score until independently proven.
