# Phase 3 — Implementation: wallets and transfers

Phase 3 of the [waterfall plan](../../docs/plan/waterfall-plan.md) (course Stage 3, build). Baseline e0545bd, the closed Phase 2 design. The team requested local implementation with commits deferred. The work draws on [[posting-transaction]], [[retry-identity]] and [[writer-contention]].

| Work item | Requirement | Executable evidence |
| --- | --- | --- |
| [Wallets and HTTP](https://github.com/vedant010107/Financial-Ledger-Solidino/issues/16) | FR-1, AC-1 | tools/test_transfers.py (formerly test_day3.py) registers two users, checks zero opening balance, duplicate rejection, ownership, balanced funding and ordered history. |
| [Atomic SQLite posting](https://github.com/vedant010107/Financial-Ledger-Solidino/issues/17) | FR-2, FR-3, NFR-2–4 | The fixture compares the exact saved response after restart and checks ledger and retry tables after forced failures and lock exhaustion. |
| [Loopback acceptance](https://github.com/vedant010107/Financial-Ledger-Solidino/issues/18) | AC-2 and AC-3 | The fixture races a shared key and two distinct keys on independent HTTP requests, and retries after dropping a client connection. |

## Windows evaluation

The initial test against the Phase 2 jar returned 404 on registration. After implementation, the Spring context check exposed a proxy-generation failure on the final repository class. Allowing Spring to proxy the repository fixed startup. Maven verified the Java 21 build. The loopback suite then observed byte-identical replay, one committed debit per shared key, a single winner in the 7,000-paise race (balances 2,000 and 5,000), a persisted replay after a lost response, 503 busy under a held write lock and rollback under five injected failure cases. Tests use synthetic data in a temporary directory.

The working tree contains the evaluation and implementation. Human PR review, hosted CI and Linux execution are pending.
