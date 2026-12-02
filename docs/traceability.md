# Requirement trace

The reviewed SRS in docs/requirements supplies the identifiers. The table follows SE-5: requirement → issue → PR → test → skill → brain note. PR links are on [GitHub](https://github.com/vedant010107/Financial-Ledger-Solidino/pulls?q=is%3Apr). The [merged Phase 5 CI run 46579811822](https://github.com/vedant010107/Financial-Ledger-Solidino/actions/runs/46579811822) is the latest hosted baseline on Windows and Ubuntu. The Phase 6 rows were verified locally and run in CI once their PRs are opened (see the [test plan](testing/test-plan.md)).

| Requirements | Issue → PR | Design → code | Tests | Skill | Brain note | Status |
| --- | --- | --- | --- | --- | --- | --- |
| FR-1, AC-1, BR-1–4 | #16 → #20; #17 → #19 | ADRs 1–2; WalletController, WalletLedger.create/post | test_transfers (ownership, duplicates, clearing debit, history); LedgerCoreTest | simulate-transfer | bearer-ownership, integer-money | Verified |
| FR-2, AC-2, BR-6 | #17 → #19; #18 → #21–22 | ADR 3; WalletLedger.replay | test_transfers (bytes after restart and disconnect); LedgerCoreTest.retryReplays… | simulate-transfer | retry-identity | Verified |
| FR-3, AC-3, NFR-2, NFR-4, NFR-8 | #17–18 → #19, #21; #23 → #26 | ADR 2; SqliteLedgerDatabase, WalletLedger.append | test_transfers (shared keys, races, held lock, injected faults); test_audit_recovery (100 clients); LedgerCoreTest.failedRequestRollsBack… | simulate-transfer | posting-transaction, writer-contention | Verified |
| FR-4, AC-4, BR-5 | #23 → #26 | ADRs 2–3; schema triggers, WalletLedger.reverse | test_audit_recovery (once-only inverse, spent recipient, concurrent reversals); LedgerCoreTest.committedRecordsAreImmutable, reversal… | simulate-transfer --demo | digest-continuity | Verified |
| FR-5, AC-5, NFR-7 | #24 → #25 | ADR 3; LedgerAudit | test_reconciliation; test_audit_recovery (corruption, backup restore); LedgerCoreTest.tamperedBalanceIsReported | simulate-transfer | digest-continuity, snapshot-recovery | Verified |
| IR-1–IR-3 | #10, #16 → #13, #20; Phase 6 change | ADRs 1, 4; LocalServerConfiguration, SqliteLedgerDatabase | test_interface (missing/short credential, non-loopback bind, directory 0700, database/WAL/SHM 0600, loose file tightened) | local-check | bearer-ownership, verification-fixtures | Verified in Phase 6 (POSIX; Windows uses an owner-only ACL) |
| IR-4 | #10 → #13 | OpenAPI contract, nine routes | test_transfers, test_audit_recovery, simulate-transfer --demo | simulate-transfer | http-outcomes | Verified |
| IR-5–IR-8, NFR-5–NFR-6, TQ-S | #10, #16, #23 → #13, #20, #26; Phase 6 change | ADRs 1, 4; LedgerHttpFilter, WalletController, LedgerErrors, LedgerErrorValve | test_transfers and test_audit_recovery (JSON, media type, size, roles, methods); test_interface (24+ raw framing cases, HTML Accept, credentials absent from log) | — | http-outcomes | Verified in Phase 6 |
| IR-9–IR-10 | #16–18 → #19–22 | ADRs 2–3 | test_transfers (key validation, replay header, 503 busy under held lock) | — | retry-identity, writer-contention | Verified |
| IR-11 | Phase 6 change | ADR 4; application.properties, LedgerErrorValve | test_interface (idle, stalled headers, stalled body, kept-alive: about 15 s each) | — | verification-fixtures | Verified in Phase 6 |
| NFR-1 | #23 → #26 | ADR 2 | benchmark_transfers | — | hosted-evidence | Verified (Windows and macOS figures in the test plan) |
| NFR-3, TQ-6 | #17 → #19 | integer-money; Math.addExact/subtractExact, BigInteger totals | test_transfers (fractions, strings, 2^63); test_audit_recovery (wide totals); LedgerCoreTest.checkedArithmetic… | — | integer-money | Verified |
| TQ-1–TQ-5, TQ-8 | #18, #23–24 → #21, #25–26; Phase 6 change | — | LedgerCoreTest (unit, integration), loopback suites (system, negative), fresh temporary databases in CI | local-check | verification-fixtures | Verified; Java unit tests added in Phase 6 |
| NFR-9–NFR-11, SK-1–SK-5, TQ-7 | #2–3, #12, #23 → #5–6, #15, #26 | Java 21 build with warnings as errors, LedgerDatabase interface | tests/test_brain.py, tools/brain.py, tools/check_skills.py, CI on Windows and Ubuntu | all five | knowledge-provenance, hosted-evidence | Verified |
| SE-1–SE-7, SB-1–SB-6 | #1–3, #10–12, #27–28 → #4–9, #13–15, #29–30 | SRS, design, ADRs, waterfall plan, user/API guide, PARA vault | brain.py link and schema validation | brain-ingest, brain-refine, brain-query | knowledge-provenance | Verified; ai_author.txt records drafting and personal checks |

## Worked example for the live review

1. Open the [retry-identity research note](../brain/inbox/retry-identity.md). Its sources include RFC 9110 §9.2.2 and the reviewed SRS FR-2.
2. Read [ADR 3](adr/0003-replay-integrity-recovery.md). Retry lookup happens before a second debit and uses caller, operation and key; a stored fingerprint detects changed input.
3. Follow [issue #17](https://github.com/vedant010107/Financial-Ledger-Solidino/issues/17) to [PR #19](https://github.com/vedant010107/Financial-Ledger-Solidino/pull/19) and the replay method in [WalletLedger.java](../src/main/java/org/solidino/ledger/WalletLedger.java).
4. The restart and dropped-response cases in [test_transfers.py](../tools/test_transfers.py) compare the replay with the original saved response. `LedgerCoreTest.retryReplaysExactBytesAndRejectsChangedInput` checks the same rule at unit level. The live simulation checks the header and confirms the balances.
