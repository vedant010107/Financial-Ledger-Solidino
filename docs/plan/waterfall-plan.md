# Financial Ledger development plan — waterfall model

The team builds the reviewed Financial Ledger REST API with Java 21, Spring Boot and SQLite. The course SDLC workflow defines four stage submissions. The project brief defines FR-1 through FR-5, and the reviewed SRS in docs/requirements defines the detailed contract and acceptance criteria.

The work follows a waterfall life cycle. Each phase starts only when the previous phase has passed its exit gate, and each phase hands a reviewed baseline to the next. A problem found later that requires an earlier artifact to change is handled as a formal change: a GitHub issue, a fix on its own branch, a regression test and a reviewed PR. Phase 6 records the changes made after release.

```mermaid
flowchart LR
    R[1 Requirements] --> D[2 Design] --> I[3 Implementation] --> V[4 Verification] --> L[5 Release and review] --> M[6 Maintenance]
    M -. change request .-> R
```

| Phase | Course stage | Dates (2026) | Issues | Merged PRs | Phase record | Status |
| --- | --- | --- | --- | --- | --- | --- |
| 1 Requirements | Stage 1 | 27–28 Nov | #1–3 | #4–9 | [phase-1-requirements](../../brain/projects/phase-1-requirements.md) | Complete |
| 2 Design | Stage 2 | 28 Nov | #10–12 | #13–15 | [phase-2-design](../../brain/projects/phase-2-design.md) | Complete |
| 3 Implementation | Stage 3 (build) | 29 Nov | #16–18 | #19–22 | [phase-3-implementation](../../brain/projects/phase-3-implementation.md) | Complete |
| 4 Verification | Stage 3 (submission) | 29 Nov | #23–24 | #25–26 | [phase-4-verification](../../brain/projects/phase-4-verification.md) | Complete |
| 5 Release and review | Stage 4 | 1 Dec | #27–28 | #29–30 | [phase-5-release](../../brain/projects/phase-5-release.md) | Rehearsed; live review and tag pending |
| 6 Maintenance | Post-release | 2 Dec | to be opened | to be opened | [phase-6-maintenance](../../brain/projects/phase-6-maintenance.md) | Changes prepared locally, awaiting review |

The phase records live in brain/projects. Team members: vedant010107 (Vedant), macwandarell (Darell) and 1Vedansh (Vedansh).

## Rules that apply to every phase

**Phase gate.** Track all work in GitHub Issues. Give each work package one contributing author per feature branch and PR, so that exactly two teammates are eligible to review. Commit meaningful increments and push using each contributor's own authorized session. For every PR, draw one of the two eligible reviewers at random, request their review and wait for their decision. Resolve comments, rerun affected checks and obtain approval before merging. A phase is closed when its deliverables pass, every assigned contribution is committed and pushed, its PRs have cleared review and CI, and its retrospective is recorded.

**Phase report.** For each person, record the work contributed, the branch, commit SHAs and push result. For each PR, record the linked issue, reviewer, decision and merge status. List the commands, environment, results, hosted run links, failures, fixes and pending items. Record significant AI sessions in the vault. Each member authors their own notes and can explain their changes.

**Change control.** Changes to a closed phase's baseline need an issue that names the affected requirement IDs, a regression test and an update to the [requirement trace](../traceability.md).

## Phase 1 — Requirements (Stage 1)

**Entry.** The team's start instruction. Before the first commit, obtain each person's GitHub username, commit email and explicit authorization, and verify their own GitHub sign-in and push access.

| Owner | Work package |
| --- | --- |
| vedant010107 (#1) | Preserve the reviewed SRS, map its identifiers and acceptance criteria to issues, write the development plan and author four sourced notes on API behavior, authentication, exact money and retry semantics. |
| macwandarell (#2) | Create the PARA Obsidian vault in brain/ with index and operation log. Author brain-ingest and three sourced notes on SQLite, concurrency and recovery. Ingestion validates IDs, rejects duplicate and unsafe IDs and creates linked notes. |
| 1Vedansh (#3) | Set up the Java 21 Maven wrapper, Spring Boot skeleton, README, AGENTS.md, changelog and CI on every push and PR. Author three sourced notes on verification, audit integrity and CI. Add skill metadata, note schema and wikilink checks alongside build, lint, tests and secret scanning. |

**Deliverables.** SRS (FR, NFR, SK), [issue breakdown](../requirements/issue-breakdown.md), vault with at least ten sourced notes, brain-ingest, AGENTS.md, repository and CI skeleton.

**Exit gate.** At least ten distinct sourced notes with IDs, titles, summaries, authors, requirement links and wikilinks. The ingest log and commit authorship have been inspected. Ingestion passes the success, duplicate-ID and confined-path cases on temporary data. The local and hosted scaffold checks pass. The Stage 1 skill evaluation and retrospective are recorded.

## Phase 2 — Design (Stage 2)

**Entry.** The reviewed Phase 1 baseline, a validated vault and a working build. The service and repository interfaces are agreed before the work is split.

| Owner | Work package |
| --- | --- |
| vedant010107 (#10) | Nine-operation OpenAPI contract, role matrix, strict JSON and HTTP rules, status and error examples, transfer and reversal sequences. How Spring MVC, Jackson and Tomcat enforce framing, byte limits, headers and timeouts. |
| macwandarell (#11) | Architecture, UML and ER diagrams, physical SQLite schema, constraints and the [ADRs](../adr/) for the JDBC boundary, WAL, bounded write-lock waiting, atomic replay records, immutable rows, recovery and the SHA-256 chain. Pin dependency versions. |
| 1Vedansh (#12) | brain-refine, brain-query and local-check skills, evaluation fixtures and a runnable loopback health slice that is checked on Windows and Linux. |

**Deliverables.** [Design](../design/design.md), [OpenAPI](../design/openapi.json), [schema](../design/schema.sql), [ADRs](../adr/), three skills and the health endpoint.

**Exit gate.** OpenAPI compared with IR-1–IR-11 and the SRS route table. A successful transfer, a duplicate key, a concurrent spend and a rollback walked through the diagrams and schema. Every ADR and skill cites a distilled note. Refine, query and local-check evaluated on success and failure cases. Stage 2 retrospective recorded.

## Phase 3 — Implementation (Stage 3, build)

**Entry.** Approved API, transaction and persistence contracts. The schema and posting interface come first so HTTP and integration work proceed against one contract. For each behavior: write the failing test, observe the failure, implement, rerun.

| Owner | Work package |
| --- | --- |
| vedant010107 (#16) | Registration, token handling, wallet creation, owner reads, ordered history, strict HTTP contract, loopback binding and startup validation. Wallet, authentication and validation tests. |
| macwandarell (#17) | SQLite migrations, clearing accounts and the transaction boundary for funding and transfers. Balanced entries, cached balances, audit digest and retry response in one commit. Positive integer minor units, checked arithmetic, immutable records and normalized fingerprints. |
| 1Vedansh (#18) | Funding and transfer endpoints integrated with the posting service. Loopback tests for replay, changed payload, shared-key races, conflicting spends, lock exhaustion, injected failures, restart and lost responses. |

**Exit gate.** AC-1–AC-3 pass on fresh databases (`tools/test_transfers.py`). Fund 10,000 paise, transfer 3,000 and replay after restart with the original status and body. Race two 5,000 transfers from 7,000: exactly one commits, leaving 2,000 and 5,000. Five-second lock-wait bound, rollback at each posting step and no partial rows.

## Phase 4 — Verification and testing (Stage 3, submission)

**Entry.** The integrated Phase 3 build with durable sequencing, digests, retry storage and concurrent posting.

| Owner | Work package |
| --- | --- |
| 1Vedansh (#23) | Reversals, authorization and replay, the simulate-transfer skill, shared-wallet concurrency and the latency benchmark. Reviewer: vedant010107. |
| macwandarell (#24) | Reconciliation, digest and reference checks, wide totals, corruption and backup/restore fixtures, CI coverage, defect records and Stage 3 evidence. Reviewer: 1Vedansh. |

**Deliverables.** [Test plan, CI results and defect log](../testing/test-plan.md), simulate-transfer with results, regression tests, Stage 3 retrospective.

**Exit gate.** AC-4 and AC-5 pass, and every FR, IR, NFR and TQ row in the trace has executable evidence. A corrupted fixture returns HTTP 200 with ok=false and names the record. At least 100 simultaneous shared-wallet attempts are fully accounted for. NFR-1: reconciled 10,000-transaction INR dataset, 20 warm-ups, 10 clients × 10 timed transfers, at least 95 of 100 within two seconds, reconciliation passes.

## Phase 5 — Release and review (Stage 4)

**Entry.** Approved Phase 4 build with passing acceptance tests, hosted CI evidence and a reproducible synthetic demo.

| Owner | Work package |
| --- | --- |
| 1Vedansh (#27) | Live client demonstration, transfer simulation and the [user and API guide](../demo.md). Reviewer: vedant010107. |
| macwandarell (#28) | Clean-checkout verification, requirement trace, local-check and brain-query evidence, retrospective, changelog and release coordination. Reviewer: 1Vedansh. |

**Deliverables.** Live demonstration of all five FRs in a client, simulate-transfer, local-check and brain-query run live, one requirement walked from brain note to ADR, code and test, the [final report](../release/final-report.md) and the release tag.

**Exit gate.** Each member explains their contribution. The Stage 4 retrospective and final skill evaluations are recorded. The exact reviewed commit is tagged and pushed after its hosted checks pass. The tag, SHA, PRs, CI runs and demo evidence are in the final report.

## Phase 6 — Maintenance (post-release)

**Entry.** A released or release-candidate baseline and a reported defect or verification gap.

Work: close the verification gaps the Phase 5 trace left open (IR-1 file permissions, IR-5 connector-level framing, IR-11 idle timeout), add the missing TQ-1/TQ-2 Java unit tests, and fix the defects those checks found. Each fix has a regression test in `tools/test_interface.py` or `LedgerCoreTest`. Owners are to be agreed by the team before the change PRs are opened.

**Exit gate.** Every defect in the [defect log](../testing/test-plan.md#defect-log) is closed with a regression test, the full suite passes on Windows and Ubuntu CI, the trace has no pending rows, and the release tag is moved forward only through a new reviewed tag.
