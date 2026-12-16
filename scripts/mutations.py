"""Run behavioral tests against four isolated, deterministic policy mutations."""

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MUTATIONS = {
    "role-bypass": ('actor["role"] == "manager"', 'actor["role"] in ("manager", "reader")'),
    "tenant-bypass": ('actor["tenant"] == request["tenant"]', "True"),
    "status-bypass": ('request["status"] == "pending"', "True"),
    "unbounded-amount": ('0 < request["amount"] <= 100', 'request["amount"] > 0'),
}


def run_tests(root):
    return subprocess.run(
        [sys.executable, "-B", "-X", "utf8", "-m", "unittest", "sample.test_policy", "-v"],
        cwd=root,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )


def main():
    baseline = run_tests(ROOT)
    print("Baseline behavioral tests:", baseline.returncode, flush=True)
    print(baseline.stdout + baseline.stderr, flush=True)
    if baseline.returncode != 0:
        print("Baseline failed; mutation results are not valid.")
        return 2
    original = (ROOT / "sample/policy.py").read_text(encoding="utf-8")
    detected = 0
    for name, (old, new) in MUTATIONS.items():
        if original.count(old) != 1:
            print("Mutation anchor is not unique:", name)
            return 2
        with tempfile.TemporaryDirectory(prefix="gate-mutant-") as temporary:
            project = Path(temporary)
            shutil.copytree(
                ROOT / "sample", project / "sample", ignore=shutil.ignore_patterns("__pycache__")
            )
            (project / "sample/policy.py").write_text(original.replace(old, new), encoding="utf-8")
            result = run_tests(project)
            # A crash, import error or empty test suite must not count as detection.
            caught = (
                result.returncode == 1
                and "FAIL:" in result.stderr
                and "Ran 6 tests" in result.stderr
                and "ERROR:" not in result.stderr
            )
            detected += caught
            print(name, "DETECTED" if caught else "SURVIVED_OR_INVALID", flush=True)
            print(result.stdout + result.stderr, flush=True)
    print(f"Detected {detected}/{len(MUTATIONS)} policy mutations")
    return 0 if detected == len(MUTATIONS) else 1


if __name__ == "__main__":
    raise SystemExit(main())
