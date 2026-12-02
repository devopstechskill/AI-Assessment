# Operational Lifecycle

## Runtime model

The application is a synchronous, single-process CLI backed by in-memory state.
It has no HTTP server, database, cache, asynchronous queue, or external runtime
dependency. Phase 8 controls that require those components are therefore
explicitly not applicable; this document does not imply production health
monitoring or dependency resilience.

| Phase 8 concern | Applicability and behavior |
|---|---|
| Liveness/readiness probes | No HTTP endpoints are exposed. Process startup constructs the in-memory repository; there is no database or cache dependency to probe. |
| Prometheus/Micrometer metrics | No HTTP request latency, cache operations, retries, or rate-limit rejections exist. No metrics endpoint or exporter is added. |
| Correlation headers/MDC | There is no request-header boundary or asynchronous thread propagation. `X-Correlation-Id` and MDC are not applicable. |
| Dependency outage testing | There is no independently failing database or cache. An outage integration test would misrepresent this architecture; transaction rollback and concurrency behavior are tested instead. |
| Graceful shutdown | The CLI has no server or worker queue to drain. `quit`/EOF exits with status 0; Ctrl-C exits with status 130. In-flight repository transactions roll back on interruption. |

## Structured error logs

Unexpected exceptions produce a JSON log message with only an event name and
exception type, for example:

```json
{"event":"unhandled_error","exception_type":"RuntimeError"}
```

Exception messages, learner identifiers, tracebacks, and credentials are
excluded. Expected domain errors are returned through the existing sanitized
CLI error response and are not logged as unhandled failures.

## Verification

The structured-log redaction and Ctrl-C exit behavior are covered by
`tests/unit/test_errors.py` and `tests/integration/test_cli.py`. Run the unit and
integration commands listed in [CONTRIBUTING.md](../CONTRIBUTING.md).
