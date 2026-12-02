# Contributing

This project is limited to enrollment, dropping, and FIFO waitlist promotion for
one course offering. Read [requirements.md](./requirements.md),
[architecture.md](./architecture.md), and [AGENTS.md](./AGENTS.md) before making
changes.

## Development setup

The no-starter fallback uses Python 3.12 or newer, with no third-party runtime
dependencies.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
pre-commit install
```

Run checks from the repository root:

```sh
python -m unittest discover -s tests/unit -t .
python -m unittest discover -s tests/integration -t .
ruff check .
ruff format --check .
mypy
bandit -c pyproject.toml -r course_registration
coverage run --branch -m unittest discover -s tests/unit -t .
coverage run --append --branch -m unittest discover -s tests/integration -t .
coverage json -o coverage.json
python scripts/check_coverage.py coverage.json
pip-audit --skip-editable
```

Try the interactive single-offering workflow:

```sh
course-registration --capacity 2
```

At the prompt, use `enroll <learner-id> <eligible|ineligible>`,
`drop <learner-id>`, `list [enrolled|waitlisted]`, and `quit`.

Do not use `time.sleep` in tests. Use the deterministic test clock from
`tests.support` so tests do not depend on wall-clock timing.

## Branching

- Branch from the repository's default branch.
- Use `feature/<short-description>` for feature work and
  `fix/<short-description>` for corrections.
- Keep each branch focused on one bounded change; do not include unrelated
  infrastructure or scope expansion.

## Commit messages

Use Conventional Commits:

```text
<type>(<optional-scope>): <imperative summary>
```

Common types: `feat`, `fix`, `test`, `docs`, `refactor`, `build`, and `ci`.
Examples:

```text
feat(waitlist): add FIFO promotion after drop
test(enrollment): cover duplicate waitlist requests
docs(architecture): clarify eligibility policy
```

## Before opening a change for review

1. Run the focused tests, then the full unit and integration test commands.
2. Run formatting, lint, strict type checking, coverage, and applicable security
   scans.
3. Ensure statement/line and branch coverage each exceed 80%, with tests mapped
   to all functional requirements.
4. Install and run the configured hooks with `pre-commit run --all-files`.
5. Summarize behavior, verification evidence, and any remaining limitations.
