"""Verify actual passing and blocked source-change CLI contracts."""

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--allow-local-execution", action="store_true")
    args = parser.parse_args()
    if not args.allow_local_execution:
        parser.error("--allow-local-execution required; known trusted fixtures only")
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    for scenario, expected_exit, eligible in (
        ("passing", 0, True),
        ("regression", 1, False),
        ("review-blocked", 1, True),
    ):
        run = output / scenario
        result = subprocess.run(
            [
                sys.executable,
                "-B",
                "-X",
                "utf8",
                "scripts/change_workflow.py",
                "--scenario",
                scenario,
                "--output",
                str(run),
                "--allow-local-execution",
            ],
            cwd=ROOT,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=180,
            check=False,
        )
        (output / (scenario + ".log")).write_text(result.stdout + result.stderr, encoding="utf-8")
        if result.returncode != expected_exit:
            print(scenario, "unexpected direct exit", result.returncode)
            return 1
        state = json.loads((run / "state.json").read_bytes())
        if (
            state["eligible"] != eligible
            or state["receipt"]["accepted"] != (expected_exit == 0)
            or (run / "accepted.patch").exists() != (expected_exit == 0)
        ):
            print(scenario, "unexpected eligibility, receipt or artifact")
            return 1
        if not state["checks"]["source_unchanged"] or state["receipt"]["deployed"]:
            print(scenario, "source/deployment boundary violated")
            return 1
        print(scenario, "expected contract; direct CLI exit", result.returncode)
    print("Three source-change contracts verified; blocked direct commands still exit 1.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
