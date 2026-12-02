# Design (Phase 2, Stage 2)

The [OpenAPI contract](openapi.json) specifies the nine routes, request shapes, success bodies and roles. The physical SQLite schema is in [schema.sql](schema.sql). Architecture decisions are recorded as separate ADRs:

| ADR | Decision |
| --- | --- |
| [ADR 1](../adr/0001-http-boundary-and-identity.md) | Java 21, Spring Boot 3.5.9, loopback-only HTTP adapter, bearer identity and strict request handling |
| [ADR 2](../adr/0002-sqlite-balanced-postings.md) | SQLite in WAL mode, BEGIN IMMEDIATE, five-second lock budget, balanced two-entry postings and immutable rows |
| [ADR 3](../adr/0003-replay-integrity-recovery.md) | Canonical retry fingerprints, SHA-256 posting chain, reconciliation and backup recovery |
| [ADR 4](../adr/0004-container-errors-and-stalled-bodies.md) | Sanitized JSON for connector-level errors and closing stalled request bodies (Phase 6) |

## Components and data model

The HTTP adapter (WalletController, LedgerHttpFilter, LedgerErrors and LedgerErrorValve) validates requests. The posting service (WalletLedger) and audit (LedgerAudit) own ledger rules. The repository interface (LedgerDatabase, implemented by SqliteLedgerDatabase) owns SQL and transaction scope (SE-6).

```mermaid
classDiagram
    HttpAdapter --> PostingService
    PostingService --> LedgerRepository
    SqliteRepository ..|> LedgerRepository
    SqliteRepository --> SQLite
```

```mermaid
erDiagram
    USER o|--o{ ACCOUNT : owns
    POSTING ||--|{ ENTRY : contains
    ACCOUNT ||--o{ ENTRY : receives
    POSTING ||--|| RETRY : records
    POSTING o|--o| POSTING : reverses
```

## Transfer and reversal sequence

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Posting service
    participant D as SQLite
    C->>S: Authenticated transfer or reversal with key
    S->>D: BEGIN IMMEDIATE and look up scoped key
    alt Existing success
        D-->>S: Stored fingerprint and response
        S-->>C: Replay or 409 for changed input
    else New request
        S->>D: Validate funds and reversal eligibility
        S->>D: Write posting, entries, balances, digest and response
        alt All writes succeed
            S->>D: COMMIT
            S-->>C: 201
        else Failure before commit
            S->>D: ROLLBACK
            S-->>C: Error with key reusable
        end
    end
```

Walkthrough: fund A with 10,000 paise and transfer 3,000 to B. An identical retry returns the saved body and leaves A at 7,000. Two later requests for 5,000 serialize: the first commits, the second observes 2,000 and fails for insufficient funds. A failure after the debit rolls the entire posting back; losing the HTTP response after commit instead permits replay. Reconcile all accounts including clearing on one read snapshot, verify references, reversal links, per-currency totals and chain independently of cached balances. Report discrepancies with HTTP 200 and ok=false. Restore a consistent SQLite backup into an isolated directory, reconcile, then replay a saved success to test both balances and retry persistence.
