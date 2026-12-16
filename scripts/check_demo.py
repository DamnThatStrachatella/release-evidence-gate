"""Verify expected passes AND expected blocks without masking demo exit codes."""

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXPECTED = {
    "passing": (0, set()),
    "regression": (1, {"tests", "adversarial", "load"}),
    "tool-failure": (1, {"security"}),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    for scenario, (expected_exit, failures) in EXPECTED.items():
        evidence = output / scenario
        result = subprocess.run(
            [
                sys.executable,
                "-B",
                "-X",
                "utf8",
                "scripts/demo.py",
                "--scenario",
                scenario,
                "--output",
                str(evidence),
            ],
            cwd=ROOT,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
        (output / (scenario + ".log")).write_text(result.stdout + result.stderr, encoding="utf-8")
        if result.returncode != expected_exit:
            print(scenario, "unexpected exit", result.returncode)
            return 1
        report = json.loads((evidence / "report.json").read_text(encoding="utf-8"))
        actual_failures = {stage["name"] for stage in report["stages"] if not stage["passed"]}
        if actual_failures != failures or report["passed"] != (not failures):
            print(scenario, "unexpected report", actual_failures)
            return 1
        print(scenario, "expected verdict confirmed; demo exit", result.returncode)
    print("Three scenario contracts verified. Blocked scenarios still exit 1 when run directly.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
