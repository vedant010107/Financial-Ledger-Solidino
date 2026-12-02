# ADR 4 — Container errors and stalled request bodies

- **Status:** Proposed (Phase 6 change request, awaiting team review)
- **Phase:** 6 Maintenance (post-release)
- **Requirements:** IR-1, IR-5, IR-6, IR-7, IR-11, NFR-6
- **Distilled note:** [[knowledge-provenance]] ([brain/resources/knowledge-provenance.md](../../brain/resources/knowledge-provenance.md))
- **Amends:** [ADR 1](0001-http-boundary-and-identity.md)

## Context

ADR 1 said connector-level failures should be checked over real sockets and given a sanitized container error handler where MVC is bypassed. The Phase 5 trace still listed that check, file-permission evidence and a timed idle measurement as pending. Raw-socket tests in `tools/test_interface.py` then found these defects in the released build:

1. Requests that Tomcat rejects before MVC returned Tomcat's HTML error page. Examples: a malformed request line, a missing Host, conflicting Content-Length, oversized headers, an unknown transfer coding, HTTP/3.0, and an encoded slash in the path. That breaks IR-6 (JSON, no-store, nosniff) and IR-7 (structured error).
2. With `Accept: text/html`, error responses fell through to Spring Boot's HTML "Whitelabel" error page.
3. A request that stopped sending its declared body held the connection for about 30 s: one 15 s read timeout, then a second 15 s while Tomcat drained the unread body. IR-11 allows 15 s plus 5 s tolerance.
4. A data directory created by the service was left world-readable (0755), although ADR 1 restricts it to the operator (IR-1).

Research: [http-outcomes](../../brain/inbox/http-outcomes.md) and [verification-fixtures](../../brain/inbox/verification-fixtures.md).

## Decision

- Replace the host's ErrorReportValve with `LedgerErrorValve`. It renders every container-level error as `{"error":{"code","message"}}` with `application/json`, `Cache-Control: no-store` and `X-Content-Type-Options: nosniff`. It reveals no server name, version or stack trace.
- Disable Spring Boot's `ErrorMvcAutoConfiguration`, so any remaining `sendError` path reaches the same valve. Ignore the Accept header and always negotiate `application/json`.
- When reading a request body fails because the client stalled, return 408 `request_timeout` and tell Tomcat not to drain the remaining input. The connection then closes once the 15 s idle limit expires.
- Create a missing data directory with mode 0700 on POSIX systems. An existing directory such as the working directory is left unchanged. The database file stays 0600, and SQLite gives the WAL and SHM files the database file's mode.

## Consequences

Every response the service produces is JSON with the IR-6 headers, whether it comes from MVC or the container. Connector-level codes are `bad_request`, `length_required`, `body_too_large`, `headers_too_large`, `not_implemented`, `http_version_not_supported` and `request_timeout`. `tools/test_interface.py` runs on every CI push as the regression suite. Its POSIX permission check is skipped on Windows, where the existing owner-only ACL applies.
