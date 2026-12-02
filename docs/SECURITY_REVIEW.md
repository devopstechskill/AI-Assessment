# Security Review

**Review date:** 2026-12-02

## Scope amendment: production extension

The original review below applies only to the CLI/in-memory assessment path. On
2026-12-02 the user approved a separate FastAPI/PostgreSQL production-service
extension. The new API and persistence code has focused automated tests and
preliminary controls documented in
[PRODUCTION_ARCHITECTURE.md](./PRODUCTION_ARCHITECTURE.md), but **has not
received a complete independent security review and is not approved for real
learner traffic**.

Outstanding security gates for the extension:

- Configure and verify the actual OIDC issuer, audience, JWKS endpoint, and
  administrative scope mapping. Only mocked identity tests have run; no real
  issuer integration has been verified.
- Install and review the trusted prerequisite-provider adapter. The provider
  executes inside the serialized enrollment/drop transaction and must have
  bounded latency and safe data handling.
- Enforce TLS, ingress rate limits, request-size limits, network-restricted
  `/metrics`, secrets management, database access controls, backups, and
  monitoring in the selected hosting environment.
- Run PostgreSQL concurrency integration tests in CI. They were skipped locally
  because this environment has no PostgreSQL service or Docker.
- Build and inspect the container image; Docker is unavailable locally.
- Re-run CI Gitleaks after the full-history checkout fix. The reported log was a
  partial scan that failed to resolve the base commit; it is not a successful
  secret scan. The workflow fix was pushed in commit `b582be4`, but the remote
  workflow has not been re-run here.

Do not treat the control table below as a security review of the production
extension.

**Original review scope:** Python single-offering CLI, in-memory repository,
validation, and error handling. It followed the original
[requirements.md](../requirements.md) and the pre-extension decisions.

## Executive summary

The application is a local, process-scoped CLI. It accepts learner identifiers,
eligibility values, capacity, and a small set of commands. It does not accept
URLs or hostnames, make outbound network requests, expose HTTP/gRPC, persist to a
database, or use Redis. Accordingly, SSRF filtering, HTTP body/header bounds,
Redis rate limiting, and cache degradation controls have no applicable runtime
surface and are not implemented.

The service validates inputs, serializes state-changing operations, enforces
capacity and queue invariants, and returns sanitized machine-readable errors.
Authentication and authorization are not present because identity is explicitly
out of scope. The CLI must not be exposed as a network service or shared with
untrusted callers without a separate security design.

## Control review

| Area | Evidence and assessment | Status |
|---|---|---|
| Authentication | No accounts, sessions, tokens, or remote caller identity are used. The CLI is operated locally. | Out of scope; do not expose to remote callers. |
| Authorization | No user-to-learner ownership model exists. A local operator can issue commands for any learner identifier. | Accepted limitation for the local prototype; requires a separate identity/authorization design before network exposure. |
| Input validation | Learner IDs are restricted to 1-64 ASCII letters, digits, `.`, `_`, `:`, or `-`; eligibility is a boolean; capacity is a positive integer; repository pagination is bounded to 100 records; CLI command lines are capped at 1,024 characters. | Implemented and covered by tests. |
| Command parsing | CLI input is tokenized with `shlex`; it is dispatched only to fixed commands and is never passed to a shell or evaluated as code. | Implemented. |
| SSRF / URL validation | No URL/hostname field is accepted and there is no HTTP client, URL fetch, webhook, or metadata lookup. Learner IDs are treated only as identifiers. | Not applicable; no SSRF sink exists in this scope. |
| HTTP request limits | The application has no HTTP listener or request headers/body. The CLI command-length and learner-ID bounds cover its input surface. | Not applicable; no HTTP layer is present. |
| Rate limiting | The application is a single-process local CLI with no remote client identity or network endpoint. There are no rate-limit keys to hash. `RATE_LIMITED` is a reserved error code, not an active limiter. | Not implemented by design; Redis and distributed infrastructure are out of scope. |
| State consistency | Enrollment and drop/promotion execute within a process-local repository transaction protected by a reentrant lock. Failed transitions roll back in-memory state. | Implemented and covered by concurrency and rollback tests; not cross-process safe. |
| Error handling | Caller-facing errors use fixed code-specific messages. Unexpected errors return `INTERNAL_ERROR`; application logs record only the exception type, not exception messages or tracebacks. | Implemented and covered by redaction tests. |
| Sensitive data | The feature stores learner identifiers only in in-memory registration state and does not log them. There are no IP addresses, credentials, or external identity attributes. | No unnecessary data collection; identifiers remain caller-provided data. |
| Persistence | State is process-local and disappears when the CLI exits. There is no database, migration, cache, or backup. | Accepted limitation; unsuitable for durable production registration. |
| Dependencies | Runtime dependencies are empty. Bandit and `pip-audit` are development checks. | Bandit reported no findings; `pip-audit --skip-editable` reported no known vulnerabilities in audited dependencies. |
| Secret scanning | Gitleaks is configured in the CI workflow. It was not available for a local scan during this review. | CI evidence pending; do not claim a local secret scan passed. |

## Security test and scan commands

Run from the repository root with the development environment installed:

```sh
python -m unittest discover -s tests/unit -t .
python -m unittest discover -s tests/integration -t .
bandit -c pyproject.toml -r course_registration
pip-audit --skip-editable
```

The test suite includes invalid input, oversized CLI command, safe error output,
concurrent capacity changes, rollback behavior, prerequisite failure, and
waitlist promotion cases. Secret scanning runs in CI through Gitleaks; its
workflow result must be checked for the target branch/PR.

## Findings and accepted risks

1. **No authentication or authorization:** acceptable only for a local CLI
   prototype. Any network exposure requires an explicit identity and
   authorization design first.
2. **No durability or multi-process coordination:** process restart loses state;
   multiple instances cannot share capacity or queue state.
3. **No rate limiter:** acceptable for this non-networked CLI; reconsider only
   if an authenticated network transport is approved.
4. **No URL/SSRF controls:** no URL input or outbound network path exists. Add
   destination allowlisting and private/link-local/metadata range blocks only if
   a future approved feature introduces outbound fetches.
5. **Secret scan not run locally:** Gitleaks is configured in CI; review that
   check's result before merge.

## G-7 Integration and Runtime Verification

Local evidence includes the complete CLI enroll/read/drop/promotion journey,
unit and integration tests, Python compilation, formatting/lint/type checks, and
the security scans recorded above. The in-memory implementation is tested only
within one process and is not production-durable.

**Gate status: Pending human sign-off.** Per [AGENTS.md](../AGENTS.md), automated
evidence does not replace the human-owned G-7 review or authorize a merge. The
human reviewer should confirm the target CI results, including Gitleaks, and
accept the documented no-authentication and in-memory limitations.
