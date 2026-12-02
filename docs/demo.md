# Demonstrating the Financial Ledger

## One-command capability tour

`python tools/demo_ledger.py` starts its own disposable ledger, builds the jar if needed, and plays 13 scenes. They cover users and wallets, ownership, double-entry funding, idempotent retries, a validation wall, racing transfers and a 100-request storm, immutable history and reversals, reconciliation, tamper detection on the hash chain, restart durability and protocol hardening. Each step is checked live, and the run ends with a per-requirement scoreboard (66 checks). Add `--pause` to advance scene by scene while you narrate. The script exits nonzero if any check fails, and CI runs it with `--fast`.

This is the user guide and the Phase 5 (Stage 4) presentation guide. Use synthetic data. From the repository root, with Python 3.11 or later and JAVA_HOME set to JDK 21, run these commands in order. The local check builds the jar and runs its Java tests. Both commands launch their own loopback service on an available port, create disposable credentials and clean up after execution.

```sh
python tools/local_check.py
python tools/simulate_transfer.py --demo
```

| What the presenter shows | Observable result |
| --- | --- |
| Health, register Asha and Ben, open INR wallets | HTTP 200 from health and two zero balances |
| Administrator funds Asha with 10,000 paise | Asha has 10,000, Ben has zero |
| Asha sends Ben 3,000 and repeats the same key | One posting. First response has Idempotent-Replayed false; replay has true and the same body |
| Two simultaneous 5,000-paise requests spend from Asha | One succeeds, the other reports insufficient funds. Asha has 2,000, Ben 8,000. The clearing account offsets 10,000 |
| Administrator reconciles, then reverses the successful 5,000 transfer | Repeating the reversal replays the result. Owner history shows the original and inverse entries. Asha has 7,000, Ben 3,000. Reconciliation reports four postings and eight entries |

## Using a client interactively

For a persistent demo, start the packaged jar using the instructions in the root README. Import [the OpenAPI contract](design/openapi.json) into your client and use the loopback server. Register separate users through POST /users and keep their once-returned tokens in private client variables. To open an INR wallet send `{"currency":"INR"}` to POST /wallets with the corresponding bearer token. Save both wallet IDs. Amounts on the wire are integer minor units.

Fund the source through POST /admin/fund with the administrator bearer, a fresh Idempotency-Key and a JSON object containing wallet_id and amount_minor. For POST /transfers use the source owner's bearer, a new key, both wallet IDs (from_wallet_id, to_wallet_id) and amount_minor. On an uncertain outcome retry the original key and parameters. A changed amount with that key returns HTTP 409. Read wallets and entries with their owner's bearer. Reverse a committed transfer by posting an empty object to /transfers/{transaction_id}/reversal with the admin bearer and a fresh key. GET /admin/reconcile uses the admin bearer; inspect the report's ok and issues fields even when HTTP status is 200.

## Knowledge and audit walkthrough

Invoke brain-query with “What happens if the transfer commits but the client loses the response?” Follow the retry-identity note into [ADR 3](adr/0003-replay-integrity-recovery.md), the replay implementation and the restart test. The [retry-identity note](../brain/inbox/retry-identity.md) records the source and requirement. Then ask for measured production throughput: the vault contains a synthetic reference benchmark only. For an integrity question, explain that deleting a valid suffix requires an externally trusted chain head to detect. Show the Phase 4 backup/restore and corruption results in [phase-4-verification](../brain/projects/phase-4-verification.md).

## Error responses

Every error, including those Tomcat rejects before the application sees the request, is JSON: `{"error":{"code":"...","message":"..."}}` with `Cache-Control: no-store` and `X-Content-Type-Options: nosniff`. The main codes are listed in [the OpenAPI contract](design/openapi.json). Connector-level codes are `bad_request`, `length_required` (chunked body), `body_too_large`, `headers_too_large`, `request_timeout` (body stalled for 15 s), `not_implemented` and `http_version_not_supported`. An idle or stalled connection closes after 15 seconds.

## Stage 4 presentation runbook

The course's Stage 4 review requires six things. Plan about 15 minutes. Run steps 1–3 before the audience arrives if the network or laptop is slow, and keep their output on screen.

| # | Stage 4 requirement | Presenter | What to run and show |
| --- | --- | --- | --- |
| 1 | Run local-check live | macwandarell | `python tools/local_check.py`. Point to the four lines `PASS build`, `PASS tests`, `PASS startup` and `PASS GET /health`. |
| 2 | Run the product skill end to end | 1Vedansh | `python tools/simulate_transfer.py --demo`. Narrate the table above in rupees (10000 paise = ₹100). End on 7000/3000 and four postings with eight entries. Then run `python tools/demo_ledger.py --pause` for the full tour. |
| 3 | Live demonstration of the FRs in a client | 1Vedansh | Start the persistent jar (README), import `docs/design/openapi.json` into Postman, Bruno or use curl. Show FR-1 register and wallet, FR-2 the same transfer twice (`Idempotent-Replayed: true`), FR-3 two parallel requests, FR-4 a reversal and the entry history, FR-5 `GET /admin/reconcile`. |
| 4 | Run brain-query live | vedant010107 | Open `brain/second-brain.html` to show the knowledge galaxy, then ask "What happens if the transfer commits but the client loses the response?" and follow the answer to [retry-identity](../brain/inbox/retry-identity.md). Then ask for production throughput to show how the skill reports a gap. |
| 5 | Walk one requirement from note to ADR, code and test | vedant010107 | Use the worked example at the end of the [requirement trace](traceability.md): retry-identity → ADR 3 → `WalletLedger.replay` → restart case in `tools/test_transfers.py` and `LedgerCoreTest`. |
| 6 | Final release tag | macwandarell | Show the tag on GitHub after the reviewed release commit passes CI (see the [final report](release/final-report.md)). |

Each member then explains their own contribution using the phase table in the [plan](plan/waterfall-plan.md).

### curl version of step 3

On macOS or Linux, with the jar running in another terminal:

```sh
export BASE=http://127.0.0.1:8000 ADMIN="$LEDGER_ADMIN_TOKEN"
ASHA=$(curl -s -X POST $BASE/users -H 'Content-Type: application/json' -d '{"name":"Asha"}' | python3 -c 'import json,sys;print(json.load(sys.stdin)["token"])')
BEN=$(curl -s -X POST $BASE/users -H 'Content-Type: application/json' -d '{"name":"Ben"}' | python3 -c 'import json,sys;print(json.load(sys.stdin)["token"])')
WA=$(curl -s -X POST $BASE/wallets -H "Authorization: Bearer $ASHA" -H 'Content-Type: application/json' -d '{"currency":"INR"}' | python3 -c 'import json,sys;print(json.load(sys.stdin)["wallet_id"])')
WB=$(curl -s -X POST $BASE/wallets -H "Authorization: Bearer $BEN" -H 'Content-Type: application/json' -d '{"currency":"INR"}' | python3 -c 'import json,sys;print(json.load(sys.stdin)["wallet_id"])')
curl -s -X POST $BASE/admin/fund -H "Authorization: Bearer $ADMIN" -H 'Idempotency-Key: fund-1' -H 'Content-Type: application/json' -d "{\"wallet_id\":\"$WA\",\"amount_minor\":10000}"; echo
for i in 1 2; do curl -si -X POST $BASE/transfers -H "Authorization: Bearer $ASHA" -H 'Idempotency-Key: t-1' -H 'Content-Type: application/json' -d "{\"from_wallet_id\":\"$WA\",\"to_wallet_id\":\"$WB\",\"amount_minor\":3000}" | grep -E 'HTTP/|Idempotent|transaction'; done
curl -s $BASE/wallets/$WA/entries -H "Authorization: Bearer $ASHA"; echo
curl -s $BASE/admin/reconcile -H "Authorization: Bearer $ADMIN"; echo
```

The second transfer prints `Idempotent-Replayed: true` and the same transaction ID, and Asha's balance stays 7000. Tokens are shown once at registration, so keep them in shell variables rather than on screen.
