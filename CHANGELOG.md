# Changelog

## 1.0.0 — release candidate

Tag `v1.0.0` on the reviewed merge commit once hosted CI passes (see docs/release/final-report.md).

### Fixed (Phase 6 maintenance)

- Requests rejected by Tomcat before Spring MVC (malformed request line, missing Host, conflicting Content-Length, oversized headers, unknown transfer coding, unsupported HTTP version, encoded slash) now return sanitized JSON errors with no-store and nosniff instead of Tomcat's HTML page.
- An `Accept: text/html` header no longer produces Spring's HTML error page; every response is JSON.
- A request whose body stalls now gets 408 `request_timeout` and closes after the 15-second idle limit instead of about 30 seconds.
- A data directory created for `--ledger.db-path` is now private to the operator (0700 on POSIX).
- `INSERT OR REPLACE` can no longer overwrite a committed posting, entry or retry record: every connection enables `recursive_triggers`, so the immutability triggers also fire on the delete that REPLACE performs (FR-4).

### Added

- `tools/test_interface.py`: raw-socket checks for IR-1–IR-3, IR-5–IR-7 and IR-11, run in CI.
- `LedgerCoreTest`: Java unit and database-integration tests for retries, rollback, overflow, immutability, reversal and reconciliation (TQ-1, TQ-2).
- `tools/demo_ledger.py`: a 13-scene, self-checking capability tour for live demonstrations (66 checks).
- Visual second brain: `tools/brain_map.py` generates `brain/second-brain.html`, a starfield map that works offline in a browser, and `brain/second-brain.canvas` for Obsidian. The vault ships a space CSS snippet and graph colours.
- ADRs as separate files in docs/adr, a test plan with defect log, a final report and a Stage 4 presentation runbook.

### Changed

- The project documentation follows a six-phase waterfall plan instead of a day-by-day plan. Phase records, the plan and the day-named test tools were renamed (see ai_author.txt).
- Version 1.0.0 (was 0.1.0-SNAPSHOT); the jar is target/financial-ledger-1.0.0.jar.

## 0.1.0 — Phases 1–5 (merged through 2946a49)

- The Java 21 Spring Boot API provides registration, currency wallets, owner-only history, balanced synthetic funding, idempotent transfers, once-only reversals and administrative reconciliation.
- SQLite transactions commit balances, audit entries and retry responses together. The Windows and Ubuntu acceptance suites exercise contention, restart, rollback, digest integrity and backup restoration.
- The Obsidian vault and five course skills support sourced research, local verification and a disposable live transfer demonstration.
- The Stage 4 demo exercises all nine routes, displays the reversal's original and inverse transaction IDs and reconciles the final balances.
