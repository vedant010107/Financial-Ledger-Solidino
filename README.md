# Financial-Ledger-Solidino

For the live nine-route client walkthrough, see the [demonstration guide](docs/demo.md).

## Day 4 verification

After building the jar, run `python tools/simulate_transfer.py`, `python tools/test_day4.py` and `python tools/benchmark_day4.py`. Each command creates its own synthetic ledger and temporary credential. The benchmark seeds 10,000 balanced INR postings, verifies the starting snapshot, performs 20 warm-ups and times 100 transfers across ten clients.

## Day 3 wallets and transfers

Run `python tools/local_check.py` with JDK 21 selected, then `python tools/test_day3.py`. The second command starts the packaged service twice against a disposable SQLite file to test wallet creation, authorization, atomic postings, concurrency, rollback and restart replay.

For a persistent local instance, set LEDGER_ADMIN_TOKEN to a randomly generated secret of at least 16 characters. Launch the packaged jar with `java -jar target/financial-ledger-0.1.0-SNAPSHOT.jar`. It binds to 127.0.0.1:8000 and stores ledger.db in the working directory. Select another local file with `--ledger.db-path=<path>`. All nine operations in the OpenAPI contract are available. An administrator can reverse a posting once with a retry key and request a read-only reconciliation report.

## Stage 2 design and local verification

Read the [architecture decisions and diagrams](docs/design/design.md) and [nine-operation OpenAPI contract](docs/design/openapi.json). The Stage 2 executable exposes the public loopback health operation. With JAVA_HOME pointing to JDK 21, run `python tools/local_check.py` to package the jar, run tests, start it on an ephemeral loopback port and check its JSON response. The check generates its own temporary administrator credential and stops its service.

## Run the local scaffold checks

With a JDK 21 installation selected through JAVA_HOME and Python 3.12 available, run these commands from the repository root. On Windows use `.\mvnw.cmd -B clean verify` for the first command.

```sh
bash mvnw -B clean verify
python -m unittest discover -s tests -v
python tools/brain.py
python tools/check_skills.py
```

The Maven build starts a Spring application context against a disposable database and creates a runnable jar under target/. The GitHub workflow also scans history for secrets.

Open brain/ as an Obsidian vault. Begin with [the index](brain/index.md). See [the requirements PDFs](docs/requirements/), [the five-day plan](docs/superpowers/plans/2026-11-27-financial-ledger.md) and [the Stage 1 traceability table](docs/day-1/issue-drafts.md).
