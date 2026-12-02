# ADR 3 — Replay, integrity and recovery

- **Status:** Accepted
- **Phase:** 2 Design (Stage 2), issue #10–11
- **Requirements:** FR-2, FR-4, FR-5, NFR-4, NFR-7, BR-6
- **Distilled note:** [[knowledge-provenance]] ([brain/resources/knowledge-provenance.md](../../brain/resources/knowledge-provenance.md))

## Context

A client that loses a response must be able to retry without a second debit (FR-2, BR-6). Reconciliation must detect altered balances and entries (FR-5, NFR-7), and a restored backup must reconcile. Research: [retry-identity](../../brain/inbox/retry-identity.md), [digest-continuity](../../brain/inbox/digest-continuity.md) and [snapshot-recovery](../../brain/inbox/snapshot-recovery.md).

## Decision

Canonical retry input is UTF-8 compact JSON with fixed keys in lexical order, normalized lowercase UUID strings and base-ten integer amounts. Include the operation and every validated parameter (including reversal target). SHA-256 that byte sequence. Scope lookup by caller, operation and key. See [[knowledge-provenance]], retry-identity, digest-continuity and snapshot-recovery.

For the posting chain encode a JSON array in fixed order: version 1, previous lowercase hex digest, sequence, posting UUID, UTC timestamp formatted with exactly three fractional digits and Z, kind, currency, amount, original UUID or null, then debit and credit arrays each containing account UUID and amount. Use compact UTF-8 JSON, canonical UUIDs and exact decimal integers. First previous digest is 64 zeroes. Compare recomputed digests and sequence continuity during reconciliation. A separately trusted head would be required to detect valid suffix removal.

The sequence diagram and failure walkthrough are in the [design document](../design/design.md).

## Consequences

Replay is checked before eligibility inside the same write transaction, so a valid replay is never mistaken for a second reversal. The chain exposes an edited row or broken link; removal of a valid suffix needs an externally trusted head, which is outside the SRS trust boundary.
