# System diagrams

## Architecture: separation of planning and authority

```mermaid
flowchart LR
    U["User / browser"] --> W["Web adapter: auth, session, NDJSON"]
    W --> G["Genie: turn context and deterministic routes"]
    G <-->|"Search plan only"| L["Local rules / optional Groq"]
    G --> S["Capability-scoped specialists"]
    S --> M["Authenticated Streamable HTTP MCP"]
    E["External MCP SDK client"] --> M
    M --> C["FastAPI commerce: hard validation"]
    W --> C
    C --> R[("Verified read-only catalogue")]
    C --> P[("Private account / cart / order SQLite")]
    C --> M
```

The optional model can extract search fields, not issue commerce actions.
Every write routes through an authorized typed tool; the backend owns pricing,
catalogue IDs, quote validation and persisted simulated receipts.

## Checkout state machine

```mermaid
stateDiagram-v2
    [*] --> EmptyCart
    EmptyCart --> Cart: Explicit selection
    Cart --> Preview: Validate current cart and quote
    Preview --> Cart: Cancel / edit / expire
    Preview --> ReviewAgain: Confirm total above INR 2000
    ReviewAgain --> Cart: Cancel / expire / change
    ReviewAgain --> Placed: Second explicit confirmation
    Preview --> Placed: Explicit confirmation up to INR 2000
    Placed --> Placed: Retry same committed quote
    Placed --> EmptyCart: Cart cleared after order
```

Backend verifies active ownership, revision/snapshot, profile and constraints
during confirmation. A high-value challenge is account- and quote-bound.
Status is simulated. The user must review and approve; no genuine purchase.

## Decision path for a search

```mermaid
flowchart TD
    A["User search or follow-up"] --> B["Parse / validate typed intent"]
    B --> C{"Supported and unambiguous?"}
    C -->|No| D["Clarify or refuse without ordering"]
    C -->|Yes| E["Apply saved profile and requested constraints"]
    E --> F["Filter catalogue by city, open, diet, tags, budget, ETA"]
    F --> H{"Eligible items?"}
    H -->|No| I["Show no matches; offer explicit alternatives if applicable"]
    H -->|Yes| J["Rank eligible items and explain evidence"]
    J --> K["Wait for explicit selection"]
```

Alternatives may broaden the dish name only after opting in; never silently
drop other restrictions. Saved search recall creates a fresh query rather
than restoring consent, selection or an expired quote.
