# ADR 2 — SQLite and balanced postings

- **Status:** Accepted
- **Phase:** 2 Design (Stage 2), issue #10–11
- **Requirements:** FR-1, FR-3, FR-4, NFR-2, NFR-3, NFR-4, BR-1–BR-5
- **Distilled note:** [[knowledge-provenance]] ([brain/resources/knowledge-provenance.md](../../brain/resources/knowledge-provenance.md))

## Context

Balances must stay exact under concurrent requests and failures (FR-1, FR-3, NFR-2–NFR-4, BR-1–BR-3). SQLite is the recommended local store; it allows one writer at a time. Research: [posting-transaction](../../brain/inbox/posting-transaction.md), [writer-contention](../../brain/inbox/writer-contention.md) and [integer-money](../../brain/inbox/integer-money.md).

## Decision

Use WAL on a local disk, foreign_keys=ON on each connection, synchronous=FULL and BEGIN IMMEDIATE before the funds check. Compute each busy wait from the remaining monotonic five-second budget. Successful response publication follows commit. Owner-only reads use a committed snapshot. See [[knowledge-provenance]], posting-transaction and writer-contention.

| Relation | Keys, relationships and enforcement |
| --- | --- |
| users | UUID primary key, unique token digest, validated name |
| accounts | UUID primary key, nullable owner FK, currency, signed integer balance. Unique owner/currency for wallets, unique currency for ownerless clearing accounts. CHECK nonnegative user balance. |
| postings | UUID primary key, unique increasing sequence, currency, positive amount, UTC timestamp, kind, optional unique original-posting FK and digest. |
| entries | Posting FK, account FK, side, positive amount. Primary key (posting, side). Transaction boundary inserts exactly two entries and verifies equal amount, distinct accounts and matching currency before commit. Index account and posting for ordered history. |
| retries | Primary key (caller, operation, key), normalized fingerprint, posting FK, exact response bytes and HTTP status. Persist within posting transaction. |

Use strict integer storage and checked Java arithmetic, with BigInteger for wider reconciliation sums. Each posting debits and credits equal integer minor units in one currency. Funding debits that currency’s clearing account. Triggers reject updates/deletes to postings, entries and successful retries. A reversal appends an inverse pair; reject a spent recipient, second reversal and reversal of a reversal.

The class and ER diagrams are in the [design document](../design/design.md) and the DDL in [schema.sql](../design/schema.sql).

## Consequences

All writes serialize on one SQLite writer, which is enough for the NFR-1 reference workload (see [phase-4-verification](../../brain/projects/phase-4-verification.md)). Triggers make ordinary updates and deletes of committed rows fail, so corrections are reversals.
