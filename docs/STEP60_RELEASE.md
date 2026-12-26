# Step 60 — Final reproducible release

## Purpose

Step 60 adds a release gate, not a change to the assistant's ordering logic.
The original catalogue, evaluation samples and scoring criteria are not
modified. It is deliberately not an automatic publication script.

The user's Step 59 Windows terminal displayed FINAL_CHECKS_COMPLETE and
STEP 59 ALL CHECKS COMPLETE on 26 December 2026. The new Step 60 Windows
run must be verified separately.

## Reviewer flow

- From a clean extracted copy, install requirements and run
  `python -m twiggy_catalog`. The original source digest is pinned.
- Run `python -m twiggy_submission.finalize`. The script checks source hashes,
  scans known credential patterns and verifies the original catalogue.
  It executes the existing check_all.py regression once in local mode,
  verifies the sample audit, scripted agent report, local parser results
  and ranking parity. Non-passing sample outcomes remain in the report.
- On success the command prints FINAL_RELEASE_GATE_OK and produces a new
  release/verified-<UTC timestamp>/ directory containing:
  - final_submission_report.md — human-readable results and limitations.
  - final_submission_report.json — aggregate and per-case status, test counts,
    source/catalogue/archive hashes, timing ratios and the verification scope.
  - Twiggy-Genie-Source-Only.zip — verified manifest allowlist and manifest.
- The release folder and generated evaluation JSON files are ignored by Git.
  Review evidence before sharing it. The source archive omits the dataset ZIP,
  runtime databases, credentials, logs, virtual environments and Git history.
- Optional `python -m twiggy_submission.finalize --source-only` makes a
  verified source archive but does not run the runtime tests or claim fresh
  test evidence. Source-only users must separately obtain the authorized
  v1 dataset, place it in data/, then build it using twiggy_catalog.

## Architecture and evidence map

| Layer | Role | Evidence |
|---|---|---|
| Web / voice / optional OCR | Reviewable inputs, explicit user actions | UI and voice mock checks |
| Genie planner and agent router | Structured validated plans, constrained tool routing | Local parser and trajectory suites |
| Typed MCP | Authentication, typed calls, bounded retries | Authenticated integration checks |
| Discovery and ranking | Graph evidence, exact Pareto, negotiation and feedback | Reference parity and feature tests |
| Commerce / SQLite | Owner-scoped quote and simulated order state | Isolation, consent, stale quote and recovery tests |
| Deployment / release | State checks, catalogue verification, source packaging | Local preflight and release report |

See SYSTEM_FLOW.md for diagrams, ARCHITECTURE.md for implementation,
and DEMO_SCRIPT.md for the reviewer walkthrough.

## Release boundaries

The gate tests local simulated behavior, not actual restaurants, purchases,
payment or real allergy safety. The earlier recorded sample result was
35/40 full passes, not 100%; new results are calculated rather than assumed.
The ranking benchmark is local in-process performance, not network load.
The known-pattern source scan is not a security certification and cannot
replace review of the actual repository and its history.

The source archive is not a Git commit: no source or data is pushed.
Confirm dataset redistribution rights, actual organizer rubric, deadline,
required links and AI assistance disclosure. Verify real browser behavior,
public HTTPS and Docker separately if required. Live provider calls are not
part of this gate.
