# Step 44 | Security and release verification

## Run from the existing project folder
```
python -m twiggy_security.check
python -m twiggy_security.check --git
```
The first verifies package hashes, scans packaged source for known secret
patterns, runs security unit tests and adversarial MCP checks. The second
also inspects the actual local Git worktree (tracked and non-ignored files),
staged/index blobs, and blobs and suspicious paths in reachable local history.
It reports categories/counts, never raw secret values. It makes no network
requests and does not commit, push, rewrite history or remove files.

The repository scan is bounded (4 MiB per object, 64 MiB total, 5,000 objects).
Private paths, matching credential patterns, unavailable objects, oversize
files and submodules require review. A clean scan is not proof of absence of
secrets: encoded values, unfamiliar providers, commit messages, reflogs,
remote-only history and ignored untracked files are outside the pattern scan's
coverage. Do not share ignored private files separately. Use an approved
dedicated secret scanner and review repository access before public release.

## Application hardening
- The unified main app buffers at most 64 KiB of incoming body bytes and rejects
  oversized requests with 413 before dispatch, including chunked input.
  Invalid framing returns 400, compressed request bodies return 415.
- Baseline response headers: nosniff, frame denial, no-referrer, no-store when
  not already set by the app. Existing web CSP and origin protection remain.
- Commerce validation errors no longer reflect arbitrary field names or
  validator messages. Passwords and tokens are not reflected.
- Existing Argon2 password hashing, opaque bearer token digests, account
  isolation, strict MCP input, revision-aware cart, quote consent and
  rate/admission limits remain. Adversarial tests exercise actual MCP and
  require refusal of injection and invalidated quote confirmation.

This is not a formal penetration test, dependency vulnerability scan or
security certification. The request limit applies to the unified entrypoint,
not every standalone development endpoint. Reverse proxy ingress still needs
TLS, timeout, rate/connection controls and request-size policy. The single-worker
architecture and simulated commerce scope remain unchanged.

## GitHub release workflow (manual)
1. Verify organizer redistribution terms, repository visibility, deadline and
   required artifacts. Keep the original source dataset private unless allowed.
2. Check local Git status and `python -m twiggy_security.check --git`. If any
   issue appears, do NOT push. Review paths and use a dedicated secret scanner
   locally. Revoke/rotate any exposed credential before sharing; deleting a file
   does not remove it from Git history. Seek help for history remediation.
3. Review the code and stage only intended source/docs/config files. Do not stage
   databases, data archives, .env, provider diagnostic artifacts, or logs.
   Re-run `python -m twiggy_security.check --git` after staging.
4. Inspect staged changes (`git diff --cached --stat` and the actual diff).
   Commit with an accurate description, preserve existing original history.
5. Verify the configured origin and visibility. Only then push the approved
   branch. This package does not perform a commit or push automatically.

The recorded local evaluation in docs/verified_local.json is not an official
score. Public HTTPS, real Docker build, actual browser/device testing and
current live-provider accuracy are separate pending checks.

## Step 57: defensive input boundaries
A shared strict JSON reader rejects ambiguous or malformed objects before
schema validation. HTTP intake is bounded, singleton security headers are
checked, and malformed model outputs cannot authorize tools. Existing
authentication, consent and account isolation remain in force. See
docs/STEP57_SECURITY.md for synthetic tests, limits and verification status.
