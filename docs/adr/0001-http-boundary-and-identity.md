# ADR 1 — HTTP boundary and identity

- **Status:** Accepted (amended by [ADR 4](0004-container-errors-and-stalled-bodies.md))
- **Phase:** 2 Design (Stage 2), issue #10–11
- **Requirements:** IR-1–IR-11, NFR-5, NFR-6
- **Distilled note:** [[knowledge-provenance]] ([brain/resources/knowledge-provenance.md](../../brain/resources/knowledge-provenance.md))

## Context

The SRS requires a strict local HTTP contract (IR-1–IR-11) with bearer identity, owner and administrator roles and sanitized errors, and Spring Boot is mandatory. Validation has to happen at the right layer: Tomcat frames the request before Spring MVC sees it. Research: [bearer-ownership](../../brain/inbox/bearer-ownership.md) and [http-outcomes](../../brain/inbox/http-outcomes.md).

## Decision

Use Java 21 with Spring Boot 3.5.9. Its dependency management pins Spring MVC 6.2.15, Tomcat 10.1.50, Jackson 2.19.4 and Xerial SQLite JDBC 3.49.1.0. The adapter owns request validation, the posting service owns accounting rules, and a repository interface owns one connection per transaction. See [[knowledge-provenance]] and the bearer-ownership and http-outcomes notes.

IR-1–3: bind to loopback (default 127.0.0.1:8000). Read LEDGER_ADMIN_TOKEN at startup and reject a missing or short secret with a sanitized error. For the SQLite implementation, accept a local data path, initialize the schema and restrict the directory and database, WAL and SHM files to the operator.

IR-4–8: public registration returns a UUID and a once-visible user token derived from 32 secure random bytes. Store its digest. Authenticate the bearer before owner/admin decisions. Parse one UTF-8 JSON object, reject duplicate keys, unknown or missing fields, malformed UUIDs, query strings and GET bodies. Enforce the 16,384-byte limit while reading. Reject unsupported media types with 415, chunking with 411 and oversized bodies with 413. Tomcat enforces wire framing before MVC. Verify connector-level failures over real sockets and supply a sanitized container error handler where MVC is bypassed. Return JSON with no-store and nosniff. Use 400 for invalid input, 401 for invalid identity, 403 for wrong role/owner, 404 for unknown route/resource, 405 with Allow for wrong method, 409 for state conflicts, 500 for internal failure. Never log credentials.

IR-9–11: accept exactly one visible-ASCII retry key of 1–128 characters for money-changing calls. Return the original status/body plus a replay header. Budget five seconds cumulatively for write-lock waiting, then roll back and return 503 busy. Set idle/request-read timeout to 15 seconds and verify the SRS five-second tolerance independent of database duration.

## Consequences

The adapter, posting service and repository can be tested separately. Connector-level failures need their own JSON handling because they bypass MVC; ADR 4 records how that was done after the Phase 6 interface checks.
