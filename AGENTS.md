# Engineering Operating Protocol

This repository contains a bounded single-offering course registration design.
Follow [requirements.md](./requirements.md), [architecture.md](./architecture.md),
and the records in [docs/](./docs) as the working contract. If a runnable starter
is introduced, inspect and preserve its established conventions before changing
implementation details.

## Human engineering ownership

- **Architecture:** A human engineer owns architecture approval and any material
  change to service boundaries, persistence, transaction semantics, or scope.
  AI-generated proposals are inputs for review, not authority.
- **Security:** A human engineer owns the security review, including validation,
  authorization boundaries, data exposure, and handling of unexpected failures.
  Never add credentials or unnecessary personal data.
- **Merges:** Only a human reviewer may approve and merge changes. AI assistants
  must not claim approval, merge on a human's behalf, or bypass required review.
- **Quality gates:** A human engineer owns sign-off at G-1 through G-9 in
  [architecture.md](./architecture.md). Automated checks provide evidence; they
  do not replace review or authorize a gate automatically.

## Working rules

1. Keep changes inside the one-offering enrollment/drop/promotion slice. Do not
   add a frontend, catalog, identity integration, external prerequisite service,
   new database, deployment stack, or unrelated feature.
2. Before implementation, inspect the current project structure, interfaces,
   persistence, test framework, and working-tree changes. Use the documented
   Python 3 fallback only if no suitable starter implementation exists. Do not
   overwrite or revert work that is not part of the task.
3. Preserve existing transactions/locks and error/result conventions. Keep
   capacity checks, duplicate checks, and state mutations within the appropriate
   serialization boundary.
4. Apply the documented eligibility policy consistently: reject ineligible
   enrollment; on promotion skip but retain an ineligible waitlist entry and
   continue to the earliest eligible learner.
5. Make expected business outcomes explicit. Unexpected errors must not be
   converted into success-shaped results or silently ignored.
6. Add focused tests for changed behavior, including state invariants and
   state-preserving failures. The final application code must exceed 80%
   statement/line and branch coverage, with tests mapped to every functional
   requirement. Run the smallest relevant test/build command during development
   and report what ran and its result accurately. Do not use `time.sleep` in
   tests; use an injectable deterministic clock.
7. Treat AI output as untrusted engineering input. Record the prompts, relevant
   response summaries, accepted/edited/rejected suggestions, affected decisions
   or files, and independent verification. Never include secrets in prompt
   records.
8. Update directly related documentation and keep requirements, design,
   assumptions, risks, and implementation behavior aligned. If they conflict,
   stop for human clarification rather than silently redefining policy.
9. Keep limitations candid. In particular, do not characterize the in-memory
   fallback as durable, cross-process safe, or production-ready infrastructure.
10. Before sign-off, run applicable static security, dependency vulnerability,
    and secret scans. Resolve or formally disposition high/critical findings;
    report tool versions and results. Security tooling must not become an
    unnecessary runtime dependency.
