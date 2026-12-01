# Demonstrating the Financial Ledger

Use synthetic data. From the repository root with Python 3.12 and JAVA_HOME set to JDK 21, run these commands in order. The local check builds the jar and runs its Java tests. Both commands launch their own loopback service on an available port, create disposable credentials and clean up after execution.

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

Invoke brain-query with “What happens if the transfer commits but the client loses the response?” Follow the retry-identity note into ADR 3, the replay implementation and the restart test. The [retry-identity note](../brain/inbox/retry-identity.md) records the source and requirement. Then ask for measured production throughput: the vault contains a synthetic reference benchmark only. For an integrity question, explain that deleting a valid suffix requires an externally trusted chain head to detect. Show the Day 4 backup/restore and corruption results. [Day 4 verification](../brain/projects/day-4-verification.md)
