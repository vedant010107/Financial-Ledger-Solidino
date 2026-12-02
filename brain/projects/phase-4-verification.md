# Phase 4 — Verification: evidence, defects and Stage 3 retrospective

Phase 4 of the [waterfall plan](../../docs/plan/waterfall-plan.md) (course Stage 3 submission). Starting revision bf9c0d6 contains the integrated Phase 3 build. The team assigned Phase 4 only to [1Vedansh, reversals and workloads](https://github.com/vedant010107/Financial-Ledger-Solidino/issues/23) and [macwandarell, reconciliation and evidence](https://github.com/vedant010107/Financial-Ledger-Solidino/issues/24). 1Vedansh is the requested reviewer for macwandarell's reconciliation PR; vedant010107 is the requested reviewer for 1Vedansh's reversals and workloads PR. The team reports that review IDs for reviews performed to date are recorded in a physical book. Individual IDs were not supplied in this session. The team confirmed both owners personally checked their assigned work. The results below were measured locally.

| Requirement | Executable check | Local observation |
| --- | --- | --- |
| FR-1–3, AC-1–3, NFR-2–4 | python tools/test_transfers.py | Registration, funding, retry, competing spends, contention deadline, rollback and replay after restart passed. |
| FR-4, AC-4, NFR-5 | python tools/test_audit_recovery.py | Competing distinct keys produced one inverse; same-key replay returned the original result. Reversal of a reversal, an overdrawn recipient and unauthorized requests were rejected. |
| FR-5, AC-5, NFR-7 | python tools/test_audit_recovery.py | Administrative snapshot independently checked amounts and digests. Editing a cached balance identified its account; modifying an entry identified its posting. A second read left the corrupted snapshot unchanged. |
| NFR-3, recovery | python tools/test_audit_recovery.py | Overflow was rejected. Repeated maximum-size USD postings produced exact debit and credit totals of 27670116110564327421. A consistent SQLite backup reopened and reconciled to the original report. |
| NFR-8 | python tools/test_audit_recovery.py | 100 synchronized clients addressed one wallet pair. 100 postings committed, zero busy responses. IDs, balances, counts and the final snapshot agreed. |
| NFR-1 | python tools/benchmark_transfers.py | Fresh synthetic 10,000-posting INR dataset, 10,000 and zero starting wallet balances, successful initial reconciliation, 20 warm-ups, then ten clients with ten timed transfers each. First run: 100 successful, all within two seconds, p50 0.123 s, p95 0.318 s, p99 0.528 s. Final reconciliation passed. |
| SK-5 | python tools/simulate_transfer.py | Initial wallets 0/0, funded 10000/0, final 2000/8000 after a replay and two competing requests; three postings and six entries reconciled. |

Reference workstation: Windows AMD64, Intel Core i7-8665U, eight logical processors, approximately 15.8 GiB RAM and NVMe SSD. JDK 21 and the repository Maven wrapper packaged the Spring Boot service. The benchmark seeds its historical fixture directly in SQLite, using independent canonical hashes; warm-up and timed transactions run over HTTP. Latencies measure the full request/response. The concurrency test uses a separate disposable database.

## Defect and evaluation log

The first packaged simulation against the Phase 3 baseline stopped at HTTP 404 for reconciliation. The new read-only route and the simulation now cover this missing behavior. During integration the Phase 3 method map also needed the two new routes; regression assertions check the 405 Allow headers. Phase 3 fault-injection regressions remain in CI. The consolidated defect log is in docs/testing/test-plan.md. The suite uses isolated databases and the benchmark never contacts a payment provider.

## Retrospective

Replay must be checked before reversal eligibility within the same write transaction; otherwise a valid replay can appear to be a second reversal. Separate fixtures for corruption, recovery and latency allow a clean snapshot to be compared with the damaged one without contaminating the benchmark. See [[retry-identity]], [[digest-continuity]] and [[snapshot-recovery]].

The CI workflow is configured for Windows and Ubuntu, including build, health, acceptance, simulation, benchmark, vault and skill checks and secret scanning. Hosted Phase 4 results, PRs and physical review references can be attached after submission. These local results did not establish raw HTTP framing or idle-timeout coverage; [[phase-6-maintenance]] closes those gaps.

Final Windows rerun after the route-method change: build, two Java tests, live health, AC-4/AC-5, transfer simulation, 100 concurrent successes and Phase 3 regressions passed. Benchmark: 100/100 successful within two seconds, p50 0.201 s, p95 0.391 s, p99 0.463 s; reconciliation passed.
