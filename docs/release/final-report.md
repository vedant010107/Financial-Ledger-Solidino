# Final report — Financial Ledger 1.0.0 (Stage 4)

**Team:** Vedansh (1Vedansh, BT2024162), Vedant (vedant010107, BT2024191), Darell (macwandarell, IMT2024054)
**Repository:** https://github.com/vedant010107/Financial-Ledger-Solidino
**Baseline reviewed so far:** main at 2946a49 (Phases 1–5). Phase 6 changes are prepared for review.

## Summary

The team built a Java 21, Spring Boot 3.5 and SQLite REST API for a double-entry ledger and digital wallet. It meets FR-1 to FR-5 from the project brief and the acceptance criteria AC-1 to AC-5 of the reviewed SRS. Retried transfers never double-charge. Concurrent transfers cannot overdraw a wallet or lose an update. Committed entries cannot be changed; corrections are reversals. An administrator can reconcile balances, postings and a SHA-256 posting chain on one snapshot.

The work followed the [waterfall plan](../plan/waterfall-plan.md): requirements, design, implementation, verification, release and maintenance. Each phase has a record in the vault.

## Course deliverables (SDLC §7)

| Stage | Deliverable | Where | Status |
| --- | --- | --- | --- |
| 1 | SRS with FR, NFR, SK | [docs/requirements](../requirements/) | Done |
| 1 | PARA Obsidian vault with index and log | [brain/](../../brain/index.md) | Done |
| 1 | ≥10 research notes added with brain-ingest | brain/inbox (10) plus 1 distilled resource | Done |
| 1 | AGENTS.md, repository and CI skeleton | [AGENTS.md](../../AGENTS.md), [checks.yml](../../.github/workflows/checks.yml) | Done |
| 2 | Architecture, design and diagrams | [design.md](../design/design.md), [OpenAPI](../design/openapi.json), [schema](../design/schema.sql) | Done |
| 2 | ADRs in docs/adr citing brain notes | [docs/adr](../adr/) | Done (ADRs 1–3 split out of design.md in Phase 6; ADR 4 proposed) |
| 2 | brain-refine, brain-query, local-check | [.agents/skills](../../.agents/skills/) | Done |
| 3 | CI plan and results, continuous testing | [test plan](../testing/test-plan.md) | Done |
| 3 | simulate-transfer with test results | [phase-4-verification](../../brain/projects/phase-4-verification.md) | Done |
| 3 | Defect log with regression tests | [defect log](../testing/test-plan.md#defect-log) | Done |
| 3 | Review note for each stage | [brain/projects](../../brain/index.md#waterfall-phase-records) | Done |
| 4 | Live FR demonstration in a client | [presentation runbook](../demo.md#stage-4-presentation-runbook) | Rehearsed; live session pending |
| 4 | Run product skill, local-check and brain-query live | Same runbook, steps 1, 2 and 4 | Rehearsed; live session pending |
| 4 | Walk a requirement from note to ADR, code and test | [worked example](../traceability.md#worked-example-for-the-live-review) | Ready |
| 4 | Final release tag | See "Release procedure" below | Pending |

Cross-cutting requirements: the [traceability matrix](../traceability.md) (SE-5) has no pending rows after Phase 6. SE-6 is met by the LedgerDatabase interface. The OpenAPI document and [user guide](../demo.md) cover SE-7. ai_author.txt and the phase records disclose AI sessions.

## Contributions

The table records non-merge commits on the published main through 2946a49.

| Member | Commits | Phase work packages |
| --- | --- | --- |
| vedant010107 | 6 (including the initial commit and one revert) | 1 requirements and plan (#1), 2 API contract (#10), 3 wallets and HTTP (#16) |
| macwandarell | 5 | 1 vault and brain-ingest (#2), 2 architecture and schema (#11), 3 SQLite posting (#17), 4 reconciliation (#24), 5 trace and release (#28) |
| 1Vedansh | 5 | 1 scaffold and CI (#3), 2 skills and health (#12), 3 transfer acceptance (#18), 4 reversals and workloads (#23), 5 demo and user guide (#27) |

## Research note evidence

The team confirmed these checks on 28 November 2026. The drafting record is in [ai_author.txt](../../ai_author.txt).

| Research note | Research owner | Verified by |
| --- | --- | --- |
| [bearer-ownership](../../brain/inbox/bearer-ownership.md) | Vedant Savani | Darell Macwan |
| [digest-continuity](../../brain/inbox/digest-continuity.md) | Vedansh Patel | Darell Macwan |
| [hosted-evidence](../../brain/inbox/hosted-evidence.md) | Vedansh Patel | Darell Macwan |
| [http-outcomes](../../brain/inbox/http-outcomes.md) | Vedant Savani | Vedansh Patel |
| [integer-money](../../brain/inbox/integer-money.md) | Vedant Savani | Vedansh Patel |
| [posting-transaction](../../brain/inbox/posting-transaction.md) | Darell Macwan | Vedant Savani |
| [retry-identity](../../brain/inbox/retry-identity.md) | Vedant Savani | Darell Macwan |
| [snapshot-recovery](../../brain/inbox/snapshot-recovery.md) | Darell Macwan | Vedant Savani |
| [verification-fixtures](../../brain/inbox/verification-fixtures.md) | Vedansh Patel | Vedant Savani |
| [writer-contention](../../brain/inbox/writer-contention.md) | Darell Macwan | Vedansh Patel |
| [knowledge-provenance](../../brain/resources/knowledge-provenance.md) | Darell Macwan | Vedant Savani |

## Pull requests and reviews

Seventeen PRs (#4–#30) merged. Apart from the Phase 1 revert and re-merge (#7, #8), every PR either had a review requested from one of the two non-authors or was reviewed. GitHub records one approval, on #6. The team reports that the other review decisions are in its physical review book. Reviewers should check that the review book entries are available, or add a GitHub review to the Phase 6 PRs, because the course requires at least one review per PR.

## Continuous integration

The latest hosted run on main, [46579811822](https://github.com/vedant010107/Financial-Ledger-Solidino/actions/runs/46579811822), passed on Windows and Ubuntu, along with the gitleaks history scan. Local results for every phase, including the Phase 6 macOS and Linux runs, are in the [test plan](../testing/test-plan.md#results).

## Phase 6 changes awaiting review

Raw-socket interface tests found four defects (D6–D9) in the released build, and the Java suite lacked TQ-1/TQ-2 unit tests (D10). All five are fixed locally with regression checks; see [ADR 4](../adr/0004-container-errors-and-stalled-bodies.md) and [phase-6-maintenance](../../brain/projects/phase-6-maintenance.md). They need issues, reviewed PRs and a passing hosted run before the release tag.

## Release procedure

1. Open issues for D6–D10 and merge the Phase 6 PRs after review.
2. Confirm the hosted Stage checks pass on the merge commit.
3. Tag that exact commit and push the tag:

   ```sh
   git fetch origin && git checkout main && git pull --ff-only
   git tag -a v1.0.0 -m "Financial Ledger 1.0.0" <reviewed-merge-sha>
   git push origin v1.0.0
   gh release create v1.0.0 --title "Financial Ledger 1.0.0" --notes-file CHANGELOG.md
   ```

4. Record the tag, SHA, run link and the live demonstration date in [phase-5-release](../../brain/projects/phase-5-release.md).

## Known limits

The data is synthetic and the service binds to loopback only; no production readiness is claimed. The posting chain cannot detect removal of a valid suffix without an external trusted head. On Windows, file privacy relies on an ACL instead of POSIX modes.
