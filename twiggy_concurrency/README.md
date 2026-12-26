# Step 41: Single-worker concurrency and bounded admission

The web chat admits up to 8 active streams by default. Set
`TWIGGY_MAX_ACTIVE_CHATS` to an integer from 1 to 30 before startup to tune it.
This counts admitted web chat responses and does not silently queue excess
requests. A different request on an already-busy session returns HTTP 409;
a full global chat budget returns HTTP 429 with Retry-After: 3. Retry manually;
do not automatically resend confirmation. If a response was interrupted after
admission, check cart/order status before reattempting.

Admission and the session lock are held through turn cleanup. Disconnect before
or during stream delivery releases the reservation. Expired locked sessions are
not purged. The shared 30-session limit includes in-progress login/demo creation.

## Reproducible offline checks
- `python -m unittest twiggy_concurrency.test_limits -v`
- `python -m twiggy_concurrency.check`

The second command starts the real ASGI app on an ephemeral loopback port, with
a disposable user database and the local planner. Four separate accounts perform
parallel HTTP → MCP → simulated checkout flows; checks include a still-empty
fourth cart after the other three add, unique order IDs, private status, overlapping
same-session rejection, deliberate overload and recovery. The test uses a gate
to force overlap; no live provider calls. p50/p95 measure full HTTP chat response
latency for successful workflow turns; throughput includes all staged turns but
excludes account setup and the overload exercise. Report the actual run, not a
production capacity guarantee.

The limiter is single-process and applies to web chat, not direct commerce/MCP
clients or every endpoint. Continue to deploy with one worker; multiple replicas
need distributed session state and admission controls. This is a small local
load test, not a stress test or evidence of cloud scalability.
