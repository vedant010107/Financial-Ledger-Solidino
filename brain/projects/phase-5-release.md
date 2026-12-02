# Phase 5 — Release and review: rehearsal

Phase 5 of the [waterfall plan](../../docs/plan/waterfall-plan.md) (course Stage 4). On 1 December 2026 the Windows rehearsal used a fresh checkout of the closed Phase 4 baseline at f69c090 and Temurin 21. The local check and original transfer simulation ran against that baseline. The extended demo ran after copying the Phase 5 simulation script into the checkout.

The original simulation reconciled three postings and six entries. Reversing the 5,000-unit transfer restored the wallets to 7,000 and 3,000 minor units. Both histories contained the original and inverse entries. Four postings and eight entries reconciled after replay.

The vault query for a lost transfer response led to [[retry-identity]] and the SRS. A query for measured production throughput exposed an evidence gap. The refine rehearsal used a temporary vault copy. See the [demo guide](../../docs/demo.md) and [requirement trace](../../docs/traceability.md).

The team confirmed that all three teammates personally verified the Phase 5 work. The [demo PR](https://github.com/vedant010107/Financial-Ledger-Solidino/pull/29) merged with passing Windows, Ubuntu and secret-scanning checks. The live presentation and release tag are pending. The [final report](../../docs/release/final-report.md) and presentation runbook in the [demo guide](../../docs/demo.md) prepare both. Post-release verification gaps moved to [[phase-6-maintenance]].
