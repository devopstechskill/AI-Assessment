import json
import sys
from pathlib import Path

THRESHOLD_PERCENT = 80.0


def main() -> int:
    report_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("coverage.json")
    report = json.loads(report_path.read_text(encoding="utf-8"))
    totals = report["totals"]

    statement_count = totals["num_statements"]
    statement_coverage = (
        100.0 * totals["covered_lines"] / statement_count if statement_count else 0.0
    )
    branch_count = totals["num_branches"]
    branch_coverage = (
        100.0 * totals["covered_branches"] / branch_count if branch_count else 100.0
    )

    print(f"Statement/line coverage: {statement_coverage:.1f}%")
    print(f"Branch coverage: {branch_coverage:.1f}%")

    if statement_coverage <= THRESHOLD_PERCENT:
        print(f"Statement/line coverage must be greater than {THRESHOLD_PERCENT:.0f}%.")
        return 1
    if branch_coverage <= THRESHOLD_PERCENT:
        print(f"Branch coverage must be greater than {THRESHOLD_PERCENT:.0f}%.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
