# Course Registration Waitlist

Bounded Python CLI for enrolling learners in one course offering, dropping
enrollments, and promoting the earliest eligible waitlisted learner.

## Run locally

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
course-registration --capacity 2
```

In the interactive session, use:

```text
enroll <learner-id> <eligible|ineligible>
drop <learner-id>
list [enrolled|waitlisted]
quit
```

The store is in-memory and scoped to the running process; quitting discards its
state. See [CONTRIBUTING.md](./CONTRIBUTING.md) for test and quality-check
commands, and [docs/API_CONTRACT.md](./docs/API_CONTRACT.md) for the operation
contract. The design is in [architecture.md](./architecture.md), and the
AI-assisted engineering activity is recorded in
[docs/AI_USE_RECORD.md](./docs/AI_USE_RECORD.md).
