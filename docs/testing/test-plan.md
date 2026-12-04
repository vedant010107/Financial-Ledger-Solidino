# Test plan, CI results and defect log

This is the Phase 4 (Stage 3) test deliverable, updated in Phase 6. It covers TQ-1 to TQ-8 and TQ-S from the reviewed SRS and the course workflow. Every suite uses synthetic data, a fresh temporary SQLite file and a generated administrator credential, and cleans up after itself (TQ-5, NFR-11).

## Test levels and suites

| Level | Requirement | Suite | What it covers |
| --- | --- | --- | --- |
| Unit | TQ-1, TQ-6 | `LedgerCoreTest` (JUnit) | Retry fingerprint replay and conflict, retry scope, checked arithmetic and overflow, balanced postings |
| Database integration | TQ-2, NFR-4 | `LedgerCoreTest`, `ScaffoldTest` | Rollback of an injected failure, reusable key after failure, immutable-row triggers, Spring context on a fresh database |
| Unit | — | `HealthTest` | Health response headers and body |
| System (end to end) | TQ-3, FR-1–FR-3, AC-1–AC-3 | `tools/test_transfers.py` | Wallets, ownership, funding, transfers, replay after restart and lost response, races, held write lock (503), rollback at each of five posting steps |
| System | TQ-3, FR-4, FR-5, AC-4, AC-5, NFR-7, NFR-8 | `tools/test_audit_recovery.py`, `tools/test_reconciliation.py` | Reversals, concurrent reversals, corruption detection, backup restore, wide totals, 100 simultaneous shared-wallet transfers |
| Interface and security | IR-1–IR-3, IR-5–IR-7, IR-11, TQ-S, NFR-6 | `tools/test_interface.py` | Startup validation, file permissions, 24 raw framing and content-negotiation cases, idle timeout, credentials absent from log |
| Negative | TQ-4, TQ-S | All loopback suites | Zero, negative, fractional, string, boolean and 2^63 amounts; malformed IDs; unknown fields; duplicate keys; wrong roles and owners; conflicting retry payloads; insufficient funds |
| System (demonstration) | TQ-3, FR-1–FR-5 | `tools/demo_ledger.py --fast` | The live presentation script; 66 checks across all five FRs, validation, security, tamper detection and restart |
| Knowledge tooling | NFR-10, SB-1 | `tests/test_brain_map.py`, `tools/brain_map.py --check` | Visual brain covers every vault page, ADR and skill; canvas is valid JSON Canvas; generated files are current |
| Performance | NFR-1 | `tools/benchmark_transfers.py` | Reconciled 10,000-posting INR ledger, 20 warm-ups, 10 clients × 10 timed transfers |
| Skill evaluation | TQ-7, SK-1–SK-5 | `tests/test_brain.py`, `tools/brain.py`, `tools/check_skills.py`, `local_check.py`, `simulate_transfer.py` | brain-ingest success, duplicate and unsafe IDs; vault schema and links; skill metadata; local-check; simulate-transfer. brain-refine and brain-query are evaluated manually on a disposable vault copy (see the phase records) |
| Regression | TQ-8 | All of the above in CI | One regression check per significant defect (defect log below) |

## CI plan

[`.github/workflows/checks.yml`](../../.github/workflows/checks.yml) runs on every push and pull request. Its matrix is windows-latest and ubuntu-latest with Temurin 21 and Python 3.12. It runs local-check (build with warnings as errors and the Java tests), test_transfers, test_interface, simulate_transfer, test_audit_recovery, benchmark_transfers, test_reconciliation, the brain-ingest unit tests, vault validation and skill validation. A separate job scans all reachable Git history with gitleaks 8.24.2. A configured workflow is not reported as a hosted pass without a run record (NFR-11).

## Results

| Run | Environment | Result |
| --- | --- | --- |
| Hosted, Phase 4 merge | GitHub Actions, Windows and Ubuntu | [Run 46254420159](https://github.com/vedant010107/Financial-Ledger-Solidino/actions/runs/46254420159) passed |
| Hosted, Phase 5 merge 2946a49 | GitHub Actions, Windows and Ubuntu, plus secret scan | [Run 46579811822](https://github.com/vedant010107/Financial-Ledger-Solidino/actions/runs/46579811822) passed |
| Local, Phase 4 | Windows, Intel i7-8665U, JDK 21 | All suites passed; NFR-1 p50 0.201 s, p95 0.391 s, p99 0.463 s ([phase-4-verification](../../brain/projects/phase-4-verification.md)) |
| Local, Phase 6 baseline 2946a49 | macOS 27.2, Apple M3, OpenJDK 21.0.13.1, Python 3.11.12 | All 9 checks passed; NFR-1 p50 0.004 s, p95 0.049 s, p99 0.125 s |
| Local, Phase 6 changes | Same macOS machine | 12 of 12 steps passed; 8 Java tests; NFR-1 p50 0.003 s, p95 0.047 s, p99 0.156 s ([phase-6-maintenance](../../brain/projects/phase-6-maintenance.md)) |
| Local, Phase 6 changes | Ubuntu 22.04 aarch64, Temurin 21.0.9, Python 3.10.12, jar from macOS | All Python suites passed; NFR-1 p50 0.008 s, p95 0.136 s, p99 0.340 s |
| Hosted, Phase 6 changes | GitHub Actions | Pending: runs when the change PRs are opened |

## Defect log

| ID | Phase found | Defect | Fix | Regression check | Status |
| --- | --- | --- | --- | --- | --- |
| D1 | 1 Requirements | First scaffold build lacked the JUnit launcher in the offline Maven cache | Resolved and cached the test dependency | `mvnw clean verify` in CI | Closed |
| D2 | 3 Implementation | Spring could not proxy the final repository class, so the context failed to start | Allow Spring to proxy the repository | `ScaffoldTest` | Closed |
| D3 | 4 Verification | Simulation hit HTTP 404: reconciliation route missing | Added GET /admin/reconcile | `simulate_transfer.py`, `test_reconciliation.py` | Closed |
| D4 | 4 Verification | Method map lacked the two new routes, so the 405 Allow headers were wrong | Added the routes to LedgerHttpFilter | 405 Allow assertions in `test_audit_recovery.py` | Closed |
| D5 | 4 Verification | Found in the Stage 3 retrospective: unless replay is checked first, a valid reversal replay could look like a second reversal | Check replay before eligibility in the same write transaction | Concurrent same-key reversal replay in `test_audit_recovery.py` | Closed |
| D6 | 6 Maintenance | Connector-level rejections returned Tomcat's HTML page, violating IR-6/IR-7 | LedgerErrorValve ([ADR 4](../adr/0004-container-errors-and-stalled-bodies.md)) | `test_interface.py` framing cases | Fixed locally, review pending |
| D7 | 6 Maintenance | `Accept: text/html` produced Spring's HTML Whitelabel error page | Ignore Accept; disable ErrorMvcAutoConfiguration | `test_interface.py` HTML-Accept cases | Fixed locally, review pending |
| D8 | 6 Maintenance | A stalled request body held the connection for about 30 s, against the 15 s + 5 s limit (IR-11) | 408 request_timeout without draining | `test_interface.py` idle cases | Fixed locally, review pending |
| D9 | 6 Maintenance | A data directory the service created was world-readable (IR-1) | Create with 0700 on POSIX | `test_interface.py` permission case | Fixed locally, review pending |
| D10 | 6 Maintenance | No Java unit or integration tests for TQ-1/TQ-2 (test gap) | Added `LedgerCoreTest` | `mvnw clean verify` | Fixed locally, review pending |
| D11 | 6 Maintenance | `INSERT OR REPLACE` overwrote a committed posting: SQLite skips DELETE triggers on REPLACE unless recursive triggers are on (FR-4) | `PRAGMA recursive_triggers=ON` on every connection in SqliteLedgerDatabase | REPLACE cases in `LedgerCoreTest.committedRecordsAreImmutable` | Fixed locally, review pending |

Per the course workflow, D6–D10 each need a GitHub issue. Draft issue texts are prepared outside the repository for the team to open.

## Known limits

- Windows has no POSIX file modes. SqliteLedgerDatabase applies an owner-only ACL to the database file, but `test_interface.py` skips the mode assertions there.
- The integrity chain detects edited rows and broken links. Removal of a valid suffix needs an external trusted head, which is outside the SRS trust boundary.
- NFR-1 figures come from a synthetic reference workload. No production throughput is claimed.
