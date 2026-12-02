# Phase 6 — Maintenance: interface gap closure and defect fixes

Phase 6 of the [waterfall plan](../../docs/plan/waterfall-plan.md) started from the released Phase 5 baseline 2946a49. The Phase 5 trace at that commit left three requirements without direct evidence: IR-1 file permissions, IR-5 connector-level framing and IR-11 idle timeout. The Java suite also had no TQ-1/TQ-2 unit tests. On 2 December 2026 the maintenance AI assistant drafted the checks and fixes at macwandarell's request. The local changes await team review, issues and PRs. This is a significant AI session under the course policy. Sources: [[http-outcomes]], [[verification-fixtures]], [[knowledge-provenance]].

## Baseline

On macOS 27.2 (Apple M3, 8 logical CPUs) with Homebrew OpenJDK 21.0.13.1 and Python 3.11.12, all nine documented checks passed on the unchanged 2946a49 tree. The NFR-1 benchmark gave p50 0.004 s, p95 0.049 s and p99 0.125 s, with 100 of 100 transfers under two seconds.

## What the new checks found

`tools/test_interface.py` sends raw socket requests to the packaged jar. Against the Phase 5 code it found four defects. The [defect log](../../docs/testing/test-plan.md#defect-log) records them as D6–D9.

| Defect | Observation before the fix | Fix | Evidence after the fix |
| --- | --- | --- | --- |
| D6 Connector errors were HTML | 9 of 21 framing cases returned Tomcat's `text/html` page: malformed or garbage request line, header name with a space, missing Host, conflicting or non-numeric Content-Length, oversized headers, unknown transfer coding (501), HTTP/3.0 (505) and an encoded slash | LedgerErrorValve replaces the host error valve | 24 cases return sanitized JSON with no-store and nosniff |
| D7 `Accept: text/html` gave HTML | An unknown route returned Spring's HTML Whitelabel page | Ignore Accept; disable ErrorMvcAutoConfiguration | Unknown route, unauthorized and bad request with an HTML Accept all return JSON |
| D8 Stalled body held 30 s | Headers plus a partial body, then silence: the connection closed after 30.09 s (read timeout, then a second wait to drain the body) | 408 `request_timeout` and no draining | 15.1–15.2 s |
| D9 Data directory world-readable | `--ledger.db-path` in a new directory gave the directory mode 0755 | Create it with 0700 on POSIX | Directory 0700; database, WAL and SHM 0600 under umask 022 |

Checks that passed without changes: missing, short and non-loopback startup settings exit nonzero without echoing the credential. A loose 0644 database is tightened to 0600 on restart. Chunked bodies get 411, and a declared body over 16 384 bytes gets 413. A truncated body leaves no record. Idle, stalled-header and kept-alive connections close at about 15 s. Neither credential appears in the service log.

The TQ-1/TQ-2 gap was closed with `LedgerCoreTest`: six JUnit tests on a fresh SQLite file covering byte-identical replay, changed-input conflict, retry scope, rollback with a reusable key, checked overflow (including the clearing account), immutable rows, once-only reversal and tamper detection.

## Final local evidence

macOS (same environment as the baseline): `mvnw clean verify` built with warnings as errors and passed 8 Java tests (previously 2). local-check passed all four steps. test_transfers, test_interface (4 PASS lines, 48 s), simulate_transfer with and without `--demo`, test_audit_recovery (100 of 100 concurrent transfers committed, 0 busy), test_reconciliation, 5 brain-ingest tests, vault validation (11 notes) and skill validation (5 skills) all passed. Benchmark: 100 of 100 within two seconds, p50 0.003 s, p95 0.047 s, p99 0.156 s, reconciled.

Linux (Ubuntu 22.04, aarch64, 4 CPUs, Temurin 21.0.9, Python 3.10.12), using the jar built on macOS: all Python suites passed. The IR-11 times were 15.1, 15.1, 15.1 and 16.0 s. Benchmark: p50 0.008 s, p95 0.136 s, p99 0.340 s, 100 of 100 within two seconds. Maven could not reach its repository from that sandbox, so the Java build and JUnit tests ran on macOS only. Windows was not run; CI covers Windows and Ubuntu once the changes are pushed.

The curl walkthrough in the demo guide was run against a temporary server: the retried transfer returned `Idempotent-Replayed: true` with the same transaction ID.

## Retrospective

**What worked.** Testing over raw sockets found defects that the `http.client` suites could not reach, because those suites always send well-formed requests. Running each new check against the build before its fix showed that the D6–D9 regression checks fail without the change. LedgerCoreTest covers behavior that already worked, so it guards against future regressions rather than demonstrating a defect.

**What did not.** The Phase 2 design already called for sanitized container errors and a timed idle check, but no exit gate required evidence for them, so the gap survived three phases.

**What to change.** Make each phase's exit gate require one executable check per IR row, not only per FR row.

## Visual second brain and demonstration script

On the same day, macwandarell asked for a more visual vault and a ready-to-present demo. `tools/brain_map.py` reads every vault page, ADR, skill and SRS requirement ID and writes two views. `second-brain.html` is a self-contained starfield graph for any browser. `second-brain.canvas` is the Obsidian canvas. CI fails if either is stale. The map holds 69 nodes and 162 links, and headless Chrome on macOS rendered it with no console errors. `tools/demo_ledger.py` plays 13 scenes on a disposable ledger. On macOS all 66 live checks passed in about 15 s with `--fast`.

During the demo, a storm of 120 simultaneous connections overflowed Tomcat's default accept queue of 100, and some connections were refused at the socket level. The script now sends 100 requests and resends any dropped connection with the same Idempotency-Key, which demonstrates FR-2 under load.
