---
name: simulate-transfer
description: Demonstrate and verify the synthetic wallet journey including replay, concurrent spending and administrative reconciliation.
---

Implements SK-5 and AC-1 through AC-3. Build the current Git revision with the Maven wrapper and JDK 21, then run `python tools/simulate_transfer.py` from the repository root with JAVA_HOME set. The script starts the packaged jar on an ephemeral loopback port, creates two INR wallets on a fresh temporary database, funds one, submits and retries a transfer, races two spending requests and reconciles. It stops its own service and removes its synthetic data. Inspect the exit status and capture the actual output with the revision and platform. See [[knowledge-provenance]] and the retry-identity and writer-contention notes.
