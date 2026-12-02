# Stage 4 requirement trace

The reviewed SRS in docs/requirements supplies the identifiers. The table connects the requirements to implementation and available evidence. The [merged Day 4 CI run](https://github.com/vedant010107/Financial-Ledger-Solidino/actions/runs/46254420159) is the clean hosted baseline on Windows and Ubuntu.

| Requirements | Decision and implementation | Work and verification |
| --- | --- | --- |
| FR-1, AC-1, BR-1–4 | ADRs 1–2, WalletController and WalletLedger; one zero-opening wallet per owner/currency and balanced clearing funding | #16, PR #20; test_day3 checks ownership, duplicates, clearing debit and entry history |
| FR-2, AC-2, BR-6 | ADR 3 and WalletLedger.replay; compare a normalized fingerprint, return the saved response | #17, PR #19; test_day3 compares response bytes after restart and disconnect |
| FR-3, AC-3, NFR-2, NFR-4, NFR-8 | ADR 2, SqliteLedgerDatabase and WalletLedger.append; acquire the write reservation before the funds check | #17–18, PRs #19–21; shared keys, competing spends, held lock, injected failures, restart and the Day 4 100-client fixture |
| FR-4, AC-4, BR-5 | ADRs 2–3, immutable-row triggers, WalletLedger.reverse and replay | #23, PR #26; test_day4 checks once-only inverse, spent recipient, rejected mutations and concurrent reversals |
| FR-5, AC-5, NFR-7 | ADR 3 and LedgerAudit; independent read snapshot with wide totals and per-posting digest verification | #24, PR #25; test_reconciliation identifies a damaged wallet/entry and verifies the restored snapshot |
| IR-1–4 | LocalServerConfiguration, SqliteLedgerDatabase and the nine-operation OpenAPI contract | #10–12, #16–17; local_check starts the jar on loopback. The demo exercises all nine routes. Exhaustive OS file-permission evidence is pending |
| IR-5–8, NFR-5–6, TQ-S | Strict request handling, authentication, role and owner checks, safe error mapping | #10, #16, #23; test_day3 and test_day4 include malformed JSON, media type, payload size, roles and wrong methods. Exhaustive connector-level framing and confidentiality evidence is pending |
| IR-9–11 | Durable retry identity, bounded write wait and configured idle timeout | #16–18; replay and held-lock behavior tested. A timed network-idle measurement remains unverified |
| NFR-1, NFR-3, TQ-1–6 | Reference workload, integer amounts, overflow rejection, unit/integration/HTTP checks on synthetic data | #18, #23–24; benchmark_day4, test_day3 and test_day4. Both hosted platforms passed; the Day 4 record gives measured latencies |
| NFR-9–11, SK-1–5 | Java 21 build, replaceable database interface, portable checks, note validation and reproducible skill evaluations | #2–3, #12, #23; see the Day 1, 2 and 4 vault records, local_check, simulate_transfer and hosted workflow |
| SE-1–7, SB-1–6, TQ-7–8 | SRS, architecture and diagrams, ADRs, plan, user/API guide, PARA vault, skill results and regression records | #1–3, #10–12, #16–18, #23–24, #27–28. ai_author.txt records drafting and personal checks; verification credit does not establish individual authorship of the original research notes. Physical review IDs are held by the team |

## Worked example for the live review

1. Open the [retry-identity research note](../brain/inbox/retry-identity.md). Its sources include RFC 9110 §9.2.2 and the reviewed SRS FR-2.
2. Read [ADR 3](design/design.md). Retry lookup happens before a second debit and uses caller, operation and key; a stored fingerprint detects changed input.
3. Follow [issue #17](https://github.com/vedant010107/Financial-Ledger-Solidino/issues/17) to [PR #19](https://github.com/vedant010107/Financial-Ledger-Solidino/pull/19) and the replay method in WalletLedger.java.
4. The restart and dropped-response cases in [test_day3.py](../tools/test_day3.py) compare the replay with the original saved response. The live simulation checks the header and confirms the balances. The linked hosted baseline ran the regression suite on both platforms.
