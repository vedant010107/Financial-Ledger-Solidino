# Financial-Ledger-Solidino

A double-entry ledger and digital wallet REST API in Java 21, Spring Boot 3.5 and SQLite. It creates currency wallets, makes idempotent transfers that never double-charge on retry, and keeps balances exact under concurrent requests. Committed entries are immutable and corrected only by reversals. An administrator can reconcile the whole ledger against its balances and hash chain. All money is integer minor units (paise or cents) on synthetic data.

The project follows a [waterfall development plan](docs/plan/waterfall-plan.md) with six phases: requirements, design, implementation, verification, release and maintenance. Each phase has a gate and a record in the [knowledge vault](brain/index.md).

## Quick start

You need JDK 21 (selected through `JAVA_HOME`) and Python 3.11 or later. From the repository root:

```sh
bash mvnw -B clean verify            # Windows: .\mvnw.cmd -B clean verify
python tools/local_check.py          # build, tests, start, GET /health, stop
python tools/simulate_transfer.py --demo
python tools/demo_ledger.py            # full capability tour, 13 scenes, self-checking
```

For a persistent local instance, set `LEDGER_ADMIN_TOKEN` to a random secret of at least 16 characters and run `java -jar target/financial-ledger-1.0.0.jar`. It binds to 127.0.0.1:8000 and stores ledger.db in the working directory. Pick another file with `--ledger.db-path=<path>`; a data directory the service creates is private to the operator. The [demonstration guide](docs/demo.md) walks through all nine operations with a client.

## Documents by phase

| Phase | Documents |
| --- | --- |
| 1 Requirements | [Reviewed SRS and course briefs](docs/requirements/), [issue breakdown](docs/requirements/issue-breakdown.md), [AGENTS.md](AGENTS.md) |
| 2 Design | [Design and diagrams](docs/design/design.md), [ADRs](docs/adr/), [OpenAPI contract](docs/design/openapi.json), [SQLite schema](docs/design/schema.sql) |
| 3 Implementation | `src/main/java/org/solidino/ledger` and the [plan's work packages](docs/plan/waterfall-plan.md#phase-3--implementation-stage-3-build) |
| 4 Verification | [Test plan, CI results and defect log](docs/testing/test-plan.md) |
| 5 Release and review | [Demonstration and presentation guide](docs/demo.md), [requirement trace](docs/traceability.md), [final report](docs/release/final-report.md), [changelog](CHANGELOG.md) |
| 6 Maintenance | [ADR 4](docs/adr/0004-container-errors-and-stalled-bodies.md), [defect log](docs/testing/test-plan.md#defect-log) |

## Verification commands

Each Python check starts the packaged jar on an ephemeral loopback port with a temporary database and credential, then cleans up. Build the jar first (`local_check.py` does this).

| Command | What it verifies |
| --- | --- |
| `bash mvnw -B clean verify` | Compile with warnings as errors; Java unit and integration tests (TQ-1, TQ-2) |
| `python tools/local_check.py` | local-check skill: build, tests, start, read-only call, per-step result (SK-4) |
| `python tools/test_transfers.py` | FR-1–FR-3, AC-1–AC-3: wallets, retries, races, lock timeout, rollback, restart |
| `python tools/test_interface.py` | IR-1–IR-3, IR-5–IR-7, IR-11: startup checks, file permissions, raw HTTP framing, idle timeout |
| `python tools/simulate_transfer.py` | simulate-transfer skill (SK-5) |
| `python tools/test_audit_recovery.py` | FR-4, FR-5, AC-4, AC-5, NFR-3, NFR-8: reversals, corruption, backup, 100 concurrent clients |
| `python tools/test_reconciliation.py` | AC-5 reconciliation independently of reversals |
| `python tools/benchmark_transfers.py` | NFR-1 latency on a reconciled 10,000-posting ledger |
| `python tools/demo_ledger.py` | Presentation tour of every capability with 66 live checks (`--pause` waits for Enter between scenes, `--fast` for CI) |
| `python tools/brain_map.py` | Regenerates the visual second brain; `--check` fails if it is stale |
| `python -m unittest discover -s tests -v`, `python tools/brain.py`, `python tools/check_skills.py` | brain-ingest tests, vault schema and links, skill metadata (SK-1, NFR-10) |

CI runs all of these on Windows and Ubuntu for every push and PR and scans Git history for secrets ([workflow](.github/workflows/checks.yml)).

## Knowledge vault

Open brain/ as an Obsidian vault and start at [the index](brain/index.md). For the visual second brain, open [brain/second-brain.html](brain/second-brain.html) in any browser (a starfield galaxy of notes, ADRs, skills and requirements) or brain/second-brain.canvas in Obsidian. Research notes enter through the brain-ingest skill. Phase records live in brain/projects. Skills are in `.agents/skills`.
