# Step 42 — deployment readiness

## Offline validation (no Docker, no API key, no browser)
Run from the project root:
```
python -m unittest twiggy_deploy.test_deploy -v
python -m twiggy_deploy.check
```
The integration check runs the actual launcher twice on an unused loopback port
and a temporary account database. It verifies ready/liveness, authenticated MCP
checkout, existing order and cart after restart, and rejection of the previous
browser session. It makes no external provider requests. The verified source
dataset ZIP must already be in data/ (or Downloads for the local launcher).
No existing account DB is modified.

## Optional Docker Compose deployment (requires working Docker)
Copy the original, unchanged competition dataset ZIP into data/; the Dockerfile
copies only the required source/input and rebuilds the catalogue. Source-only
upgrade ZIPs do not include the dataset. With Docker installed and running:
```
docker compose build
docker compose up -d
docker compose ps
docker compose logs --tail 50 genie
```
The account route is http://127.0.0.1:8010/account. Default mode is local rules,
unless private environment variables explicitly enable live inference. Stop with
`docker compose down`; do not use `down -v` unless you intentionally want to
delete all saved accounts/orders in the project's volume.

The recipe uses a non-root runtime, one worker, read-only filesystem, temporary
/tmp, drops Linux capabilities, and stores account data in a named volume. The
catalogue/build context and private account data are separate. Keep the original
dataset, user databases, credentials and private environment files out of Git.
The Compose host port is bound to localhost, not the public Internet. Docker
build, filesystem permissions inside the real container, and public reachability
must still be verified on a Docker host; the offline check isn't a container run.

## Optional HTTPS deployment
Use a reverse proxy with TLS terminating at the proxy; on the same host forward
to 127.0.0.1:8010, preserve Host and Origin, disable response buffering for chat.
Set TWIGGY_PUBLIC_ORIGIN to the exact actual HTTPS origin, without a path. Do not
open the service directly to untrusted Internet traffic. Confirm trusted-host,
origin and authentication behavior from the public origin before sharing.
The proxy must have its own request size/rate limits and access policy. This app
does not trust forwarded client headers; proxied authentication calls may share
the same local throttle, and the single-process per-user web state is not durable.
Use one worker and one instance until shared state and rate limiting are built.

For live mode provide GENIE_USE_LLM=1, GENIE_CHAT_URL (trusted HTTPS provider
endpoint), GENIE_MODEL and GENIE_API_KEY privately at runtime. Config checks do
not prove key validity, model availability, quota or latency. /ready checks local
databases only and never invokes the provider. /health is liveness. Neither
endpoint exposes usernames, orders, raw errors, keys or private filesystem paths.

Backup the state volume securely before migration. Container deployment, public
TLS and live provider runs are separate acceptance steps, not claimed successes.

### Windows regression fix
Test database connections are explicitly closed before temporary-directory
cleanup. Web chat releases admission and its session lock after turn cleanup
and before transmitting the terminal stream frame, with an idempotent fallback
for early disconnects. The concurrency check also waits a bounded five seconds
for complete cleanup and still rejects leaked reservations.

## Step 59: deployment and state recovery
The common startup validates separate state storage and the immutable
catalogue, checks readiness schema, and binds host deployments to loopback.
An optional private SQLite recovery tool creates only a new verified file;
old session and pending checkout approvals are not restored. See
docs/STEP59_DEPLOYMENT.md for testing and important limitations.
