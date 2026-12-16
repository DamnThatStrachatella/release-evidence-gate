"""Exercise the actual release gate in a temporary synthetic project."""

import argparse
import json
import shutil
import sys
import tempfile
from pathlib import Path

from release_gate import verify

ROOT = Path(__file__).resolve().parents[1]


def profile():
    return {
        "version": 1,
        "stages": [
            {"name": "quality", "command": ["python", "-m", "ruff", "check", "sample", "scripts"]},
            {"name": "tests", "command": ["python", "-m", "unittest", "sample.test_policy", "-v"]},
            {"name": "security", "command": ["python", "-m", "bandit", "-r", "sample", "-ll"]},
            {"name": "adversarial", "command": ["python", "scripts/mutations.py"]},
            {"name": "load", "command": ["python", "scripts/load_smoke.py"]},
        ],
    }


def demonstrate(scenario, output):
    # Only known local fixtures are executed; never run untrusted generated code here.
    with tempfile.TemporaryDirectory(prefix="release-gate-demo-") as temporary:
        project = Path(temporary)
        for directory in ("sample", "scripts"):
            shutil.copytree(
                ROOT / directory, project / directory, ignore=shutil.ignore_patterns("__pycache__")
            )
        shutil.copyfile(ROOT / "pyproject.toml", project / "pyproject.toml")
        if scenario == "regression":
            policy = project / "sample/policy.py"
            text = policy.read_text(encoding="utf-8")
            anchor = 'actor["tenant"] == request["tenant"]'
            if text.count(anchor) != 1:
                raise ValueError("regression anchor changed")
            policy.write_text(text.replace(anchor, "True"), encoding="utf-8")
        config = profile()
        if scenario == "tool-failure":
            config["stages"][2]["command"] = ["python", "-c", "raise SystemExit(7)"]
        config_path = project / "checks.json"
        config_path.write_text(json.dumps(config), encoding="utf-8")
        report = verify(project, config_path, output)
    print("Scenario:", scenario)
    for stage in report["stages"]:
        print(stage["name"], "PASS" if stage["passed"] else "FAIL", stage["error"] or stage["exit"])
    print("LOCAL_CHECKS_PASSED" if report["passed"] else "BLOCKED")
    print("Evidence:", output)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--scenario", choices=("passing", "regression", "tool-failure"), default="passing"
    )
    parser.add_argument(
        "--output",
        type=Path,
        required=True,
        help="new output directory; existing evidence is never overwritten",
    )
    args = parser.parse_args()
    try:
        report = demonstrate(args.scenario, args.output.resolve())
    except (OSError, ValueError, TypeError) as error:
        print("Demo setup failed:", type(error).__name__, file=sys.stderr)
        return 2
    # A deliberately blocked scenario still exits 1. Do not mask failures for a green demo.
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
