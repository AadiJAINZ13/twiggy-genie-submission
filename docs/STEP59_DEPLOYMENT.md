# Step 59 — deployment readiness and offline state recovery

Cumulative release based on Step 58; Step 56 Windows checks were confirmed
by screenshot. Step 57/58 Windows results have not been supplied.

## Deployment changes
- Shared state-path guard prevents using the immutable catalogue as the
  writable state DB, including same-file aliases. Preflight verifies a
  writable directory via a disposable SQLite probe and checks existing
  state structure, integrity, foreign keys and writable-file access.
  A missing state DB is not created by the storage probe.
- /ready verifies all required state tables and columns and requires
  nonempty catalogue tables, without exposing private data.
- Host deployments bind loopback even when an HTTPS proxy origin is
  configured; only explicit container mode binds all container interfaces.
  Compose continues publishing the port to host localhost. No public
  deployment or provider request is performed by these changes.
- Both the standalone launcher and run.py use common preflight; one worker,
  access logs disabled, untrusted proxy headers disabled. Check-only mode
  validates storage/configuration and original catalogue without opening
  a listener. It may build a missing catalogue.
- Compose forwards optional configured model backups. No credentials included.

## Private backup and recovery
The optional SQLite snapshot command makes a consistent copy, validates the
known state schema and integrity, and publishes only to a NEW file. It never
overwrites or edits the source. Durable accounts, password hashes, profile,
cart, saved searches, feedback and simulated receipts are retained. Sessions,
pending quotes and approval challenges are logically removed from the COPY;
a restored service requires a fresh sign-in and review before checkout.
This is not anonymization, encryption or a forensic-erase guarantee. The
snapshot contains private durable data; keep it in a private directory,
outside Git and downloads shared with others. POSIX file permissions are
restrictive; Windows inherits destination directory access permissions.
No real account snapshot was created during development.

Optional private operator workflow (service stopped before restore/cutover):
    python -m twiggy_deploy.state_tools backup --source PATH_TO_EXISTING_STATE_DB --destination NEW_PRIVATE_BACKUP_PATH
    python -m twiggy_deploy.state_tools restore-new --source PATH_TO_PRIVATE_BACKUP --destination NEW_PRIVATE_STATE_PATH

Supply actual existing source and unused destination paths; destination parent
must already exist. Inspect the new copy before explicitly setting
TWIGGY_USER_DB to it. Do not replace or delete the original database.
Old simulated receipts remain historical; restoring an older snapshot
does not merge any orders or state changes made after that snapshot.

## Validation
16 new tests use temporary SQLite fixtures (including a committed WAL
snapshot), path separation, no overwrite, state schema, private recovery
and binding modes. 197 focused tests passed: 172 previous tests and 25
existing/new deployment/security checks. Scripted agent evaluation
19/19 scenarios, 80/80 turns, local planner 24/24. JS and compilation
passed. Full authenticated HTTP restart-and-recovery check is wired into
check_all.py, but not run in the build environment: SQLAlchemy/argon2 absent.
Actual Docker engine, public TLS and Windows regression not verified.
No live LLM, no external traffic, no official score claim.

Run:
    python -m unittest twiggy_deploy.test_state_tools -v
    python -m twiggy_deploy.launch --check-only
    python check_all.py

To start local demo after successful validation:
    python run.py --local --port 8010
Open http://127.0.0.1:8010/account; Ctrl+C stops the server.
