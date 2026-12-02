# Risks and Tradeoffs

Risks are scoped to one offering's enrollment, drop, and waitlist behavior. The
repository currently contains no application code or persistence configuration;
risks depending on those choices must be rechecked when implementation begins.

| Ref ID | Risk | Impact | Mitigation |
|---|---|---|---|
| R-1 | In-memory fallback loses all registrations and queue order on process restart. | Learners may lose enrollment/waitlist state; unsuitable as a durable production system of record. | Prefer existing durable starter persistence. If using the permitted fallback, state the limitation in run/design documentation and do not represent it as production durability. |
| R-2 | Process-local synchronization cannot coordinate multiple service processes. | Concurrent requests handled by separate processes could over-enroll or duplicate state if the fallback is scaled out. | Keep the fallback single-process. For an existing persistent store, use its transaction/locking and uniqueness capabilities; do not horizontally scale the fallback. |
| R-3 | Prerequisite source may be absent or stale. | Incorrect eligibility could deny enrollment or promote an ineligible learner. | Use the existing authoritative model where possible; otherwise make eligibility explicit at the boundary and test both outcomes. Re-evaluate at promotion. |
| R-4 | Retaining skipped ineligible entries can grow the queue and require repeated scans. | Promotion may take longer as stale entries accumulate, though eligible learners are not blocked. | Keep original order and skip consistently; for the bounded feature use straightforward ordered traversal. Revisit only if measured queue size violates latency targets; do not add expiry policy implicitly. |
| R-5 | Duplicate request behavior may differ from a future transport's status-code expectations. | A client could misinterpret an already-enrolled or already-waitlisted response. | Define transport-neutral domain outcomes and map them through the existing API contract; add contract tests if an API exists. |
| R-6 | Drop and promotion may be difficult to commit atomically in an existing persistence layer. | A failure between removal and promotion may leave a seat open despite an eligible queue entry or produce inconsistent results. | Inspect persistence before implementation. Use the existing transaction boundary or established atomic workflow and make partial-failure semantics explicit; do not silently return success. |
| R-7 | Local performance targets may not represent the deployment environment. | Passing a small local check may not predict production performance. | Record environment and measure only as required by the assignment. Avoid promising production SLOs without workload and deployment evidence. |
| R-8 | Identifier and authorization requirements are not defined by the service slice. | If exposed beyond a trusted application boundary, callers could act on another learner's registration. | Preserve existing authentication/authorization boundaries. Do not expose a standalone public endpoint without a separate security design. |
| R-9 | A FIFO order based on unstable timestamps may produce ties or ordering drift. | Promotion can become nondeterministic or change after persistence reload. | Prefer a stable enqueue sequence, or use timestamp plus a stable tie-breaker, within the authoritative store. |

## Accepted Limitations

- The scope is one offering only; no catalog, term, or cross-offering behavior is
  supported.
- The no-starter fallback is process-local, non-durable, and not safe for
  multi-process deployment.
- No new database, cache, external prerequisite service, authentication
  integration, frontend, notification, or background processing is introduced.
- An ineligible waitlisted learner remains queued and can be re-evaluated only
  when a later promotion attempt occurs; no proactive eligibility-change event
  processing is included.
- Performance targets are local verification targets, not a production
  availability or throughput commitment.
- Deployment, operational recovery, backup, monitoring-platform setup, and
  production certification remain responsibilities of the containing application
  and are outside this assignment.
