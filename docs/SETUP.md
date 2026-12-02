# Local Setup and Run Guide

## Prerequisites

- Python 3.12 or newer.
- A shell and Git.
- No database, cache, container runtime, API server, or external service.

## Local bring-up

From the repository root:

```sh
python3 --version
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
course-registration --help
```

The package has no third-party runtime dependencies. The optional `dev` extra
installs lint, type-check, coverage, and security tools.

## Environment variables

There are no application-specific environment variables. Configure offering
capacity with the `--capacity` command-line option. The store is process-local
and is discarded when the CLI exits.

## CLI walkthrough (verified)

Run an isolated enrollment/drop/promotion journey by piping commands into the
installed console script:

```sh
printf 'enroll learner-001 eligible\nlist enrolled\nenroll learner-002 eligible\nlist waitlisted\ndrop learner-001\nlist enrolled\nquit\n' \
  | course-registration --capacity 1
```

The verified output includes these results (timestamps omitted):

```text
{"learner_id":"learner-001","outcome":"ENROLLED"}
{"learner_id":"learner-002","outcome":"WAITLISTED"}
{"learner_id":"learner-001","dropped":true,"promotion":"PROMOTED"}
```

`list` currently returns the repository's first page of at most 50 records.
There is no CLI pagination option.

## HTTP and curl

This project exposes **zero HTTP/gRPC endpoints**. There are no live endpoints
to call with `curl`; curl walkthroughs, HTTP status codes, and endpoint health
checks do not apply. The supported interface is the local CLI described in
[API_CONTRACT.md](./API_CONTRACT.md).

## Test and verification commands

```sh
python -m compileall -q course_registration tests scripts
python -m unittest discover -s tests/unit -t .
python -m unittest discover -s tests/integration -t .
```

See [TEST_STRATEGY.md](./TEST_STRATEGY.md) for requirement-to-test mapping,
coverage evidence, performance measurements, and known gaps.
