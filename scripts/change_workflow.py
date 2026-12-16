"""Rehearse one trusted source change; accept a patch, never deploy it.

This copies files, not OS permissions. Do not execute hostile/generated code here.
"""

import argparse
import difflib
import hashlib
import json
import os
import re
import stat
from pathlib import Path

from demo import profile
from release_gate import run_stage, verify

ROOT = Path(__file__).resolve().parents[1]
FILES = (
    "sample/__init__.py",
    "sample/policy.py",
    "sample/test_policy.py",
    "scripts/release_gate.py",
    "scripts/mutations.py",
    "scripts/load_smoke.py",
    "pyproject.toml",
)
TARGET = "sample/policy.py"
SPEC = {
    "id": "deny-suspended-approver-v1",
    "requirement": "A suspended manager must never approve. Missing flag defaults to False; only the boolean False permits approval. Preserve existing tenant/role/status/amount rules.",
    "editable_files": [TARGET],
    "implementation": "fixed reviewed offline recipe, not a live code-writing agent",
}
ACCEPTANCE = """import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv.pop(1)).resolve()))
from sample.policy import can_approve

class OwnerAcceptance(unittest.TestCase):
    def setUp(self):
        self.actor = {"role": "manager", "tenant": "alpha"}
        self.request = {"tenant": "alpha", "status": "pending", "amount": 10}
    def test_valid(self):
        self.assertTrue(can_approve(self.actor, self.request))
        self.actor["suspended"] = False
        self.assertTrue(can_approve(self.actor, self.request))
    def test_suspended_manager(self):
        self.actor["suspended"] = True
        self.assertFalse(can_approve(self.actor, self.request))
    def test_flag_is_strict(self):
        values = []
        for flag in (0, 1, None, ""):
            self.actor["suspended"] = flag
            values.append(can_approve(self.actor, self.request))
        self.assertEqual(values, [False] * 4)
    def test_tenant(self):
        self.request["tenant"] = "beta"
        self.assertFalse(can_approve(self.actor, self.request))
    def test_role(self):
        self.actor["role"] = "reader"
        self.assertFalse(can_approve(self.actor, self.request))

if __name__ == "__main__":
    unittest.main(verbosity=2)
"""


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return json.dumps(value, sort_keys=True, indent=2).encode("utf-8") + b"\n"


def save(path, value):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_bytes(encoded(value))
    temporary.replace(path)


def read(path):
    return json.loads(path.read_bytes())


def checked_file(path):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or getattr(info, "st_file_attributes", 0) & 1024:
        raise ValueError("only regular non-reparse files are supported")
    if info.st_size > 1_048_576:
        raise ValueError("fixture/evidence file exceeds 1 MiB")
    return path.read_bytes()


def manifest(directory):
    info = directory.lstat()
    if not stat.S_ISDIR(info.st_mode) or getattr(info, "st_file_attributes", 0) & 1024:
        raise ValueError("only non-reparse directories are supported")
    result = {}
    for folder, directories, files in os.walk(directory, followlinks=False):
        for name in directories:
            info = (Path(folder) / name).lstat()
            if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 1024:
                raise ValueError("linked directories are not supported")
        for name in files:
            path = Path(folder) / name
            result[path.relative_to(directory).as_posix()] = sha(checked_file(path))
            if len(result) > 200:
                raise ValueError("fixture/evidence inventory exceeds 200 files")
    return result


def source_manifest(source):
    for name in ("sample", "scripts"):
        info = (source / name).lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 1024:
            raise ValueError("linked source directories are not supported")
    return {name: sha(checked_file(source / name)) for name in FILES}


def fingerprint(run):
    return sha(
        encoded(
            {
                "workspace": manifest(run / "workspace"),
                "owner": manifest(run / "owner"),
                "checks": manifest(run / "checks"),
                "probes": manifest(run / "probes"),
                "patch": sha(checked_file(run / "candidate.patch")),
            }
        )
    )


def probe(run, name):
    return run_stage(
        {
            "name": name,
            "command": [
                "python",
                "-B",
                "-I",
                str(run / "owner/acceptance.py"),
                str(run / "workspace"),
            ],
            "timeout_seconds": 30,
        },
        run / "workspace",
        run / "probes",
    )


def prepare(output, scenario="passing", *, source=ROOT, implementer="fixture-worker"):
    if scenario not in {"passing", "regression"}:
        raise ValueError("unknown reviewed recipe")
    if not isinstance(implementer, str) or not implementer.strip() or len(implementer) > 80:
        raise ValueError("explicit bounded implementer required")
    source, output = source.resolve(strict=True), output.resolve()
    if (
        output == source
        or source.is_relative_to(output)
        or any(output.is_relative_to(source / name) for name in ("sample", "scripts"))
    ):
        raise ValueError("run output must not overlap source inputs")
    original = source_manifest(source)
    output.mkdir(parents=True, exist_ok=False)
    for name in ("workspace", "owner", "checks", "probes"):
        (output / name).mkdir()
    workspace = output / "workspace"
    for name in FILES:
        target = workspace / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(checked_file(source / name))
    (output / "owner/acceptance.py").write_text(ACCEPTANCE, encoding="utf-8")
    save(output / "owner/spec.json", SPEC)
    config = profile()
    config["stages"][0]["command"].append("--no-cache")
    config_path = output / "owner/checks.json"
    save(config_path, config)
    baseline = verify(workspace, config_path, output / "checks/baseline")
    before = probe(output, "before")
    before_log = (output / "probes/before.log").read_text(encoding="utf-8")
    failures = set(re.findall(r"^FAIL: (test_\w+)", before_log, re.MULTILINE))
    gap_proven = (
        before["exit"] == 1
        and before["error"] is None
        and failures == {"test_suspended_manager", "test_flag_is_strict"}
        and "ERROR:" not in before_log
        and "Ran 5 tests" in before_log
    )
    old = (workspace / TARGET).read_text(encoding="utf-8")
    anchor = '        actor["role"] == "manager"'
    if old.count(anchor) != 1:
        raise ValueError("reviewed patch anchor changed")
    new = old.replace(anchor, anchor + '\n        and actor.get("suspended", False) is False')
    if scenario == "regression":
        new = new.replace('actor["tenant"] == request["tenant"]', "True")
    (workspace / TARGET).write_text(new, encoding="utf-8")
    diff = "".join(
        difflib.unified_diff(
            old.splitlines(True), new.splitlines(True), fromfile="a/" + TARGET, tofile="b/" + TARGET
        )
    )
    (output / "candidate.patch").write_text(diff, encoding="utf-8")
    candidate_before = manifest(workspace)
    candidate = verify(workspace, config_path, output / "checks/candidate")
    after = probe(output, "after")
    candidate_after = manifest(workspace)
    changed = {
        key
        for key in original.keys() | candidate_after.keys()
        if original.get(key) != candidate_after.get(key)
    }
    checks = {
        "baseline_passed": baseline["passed"],
        "new_requirement_gap_proven": gap_proven,
        "candidate_passed": candidate["passed"],
        "owner_acceptance_passed": after["passed"],
        "only_allowed_file_changed": changed == {TARGET},
        "workspace_unchanged_during_checks": candidate_before == candidate_after,
        "source_unchanged": source_manifest(source) == original,
    }
    state = {
        "version": 1,
        "source": str(source),
        "implementer": implementer,
        "source_manifest": original,
        "candidate_manifest": candidate_after,
        "checks": checks,
        "eligible": all(checks.values()),
        "review": None,
        "receipt": None,
        "fingerprint": fingerprint(output),
    }
    save(output / "state.json", state)
    return state


def validate(run):
    state = read(run / "state.json")
    if source_manifest(Path(state["source"])) != state["source_manifest"]:
        raise ValueError("source changed; prepare a new run")
    if manifest(run / "workspace") != state["candidate_manifest"]:
        raise ValueError("candidate changed; prepare a new run")
    if fingerprint(run) != state["fingerprint"]:
        raise ValueError("checks, patch or owner evidence changed")
    return state


def record_review(run, *, reviewer, decision, findings):
    run = run.resolve(strict=True)
    state = validate(run)
    if not isinstance(reviewer, str) or not reviewer.strip() or len(reviewer) > 80:
        raise ValueError("explicit bounded reviewer required")
    if reviewer == state["implementer"]:
        raise ValueError("reviewer must differ from implementer")
    if decision not in {"approve", "request_changes"}:
        raise ValueError("explicit review decision required")
    if (
        not isinstance(findings, list)
        or len(findings) > 8
        or any(
            not isinstance(item, str) or not item.strip() or len(item) > 200 for item in findings
        )
    ):
        raise ValueError("bounded findings required")
    if decision == "request_changes" and not findings:
        raise ValueError("requested changes need an explanation")
    review = {
        "reviewer": reviewer,
        "decision": decision,
        "findings": findings,
        "input_fingerprint": state["fingerprint"],
    }
    if state["review"] is not None and state["review"] != review:
        raise ValueError("review is immutable; prepare a new run")
    state["review"] = review
    save(run / "state.json", state)
    return sha(encoded(review))


def accept(run, binding, *, approver):
    run = run.resolve(strict=True)
    state = validate(run)
    review = state["review"]
    if review is None or binding != sha(encoded(review)):
        raise ValueError("exact recorded review confirmation required")
    if not isinstance(approver, str) or not approver.strip() or len(approver) > 80:
        raise ValueError("explicit bounded approver required")
    if approver == state["implementer"]:
        raise ValueError("implementer cannot accept their own candidate")
    accepted = state["eligible"] and review["decision"] == "approve" and not review["findings"]
    receipt = {
        "accepted": accepted,
        "state": "accepted_patch" if accepted else "blocked",
        "approver": approver,
        "review_binding": binding,
        "input_fingerprint": state["fingerprint"],
        "patch_sha256": sha(checked_file(run / "candidate.patch")),
        "deployed": False,
        "source_modified": False,
    }
    if state["receipt"] is not None:
        if state["receipt"] != receipt:
            raise ValueError("conflicting acceptance replay")
        if accepted and sha(checked_file(run / "accepted.patch")) != receipt["patch_sha256"]:
            raise ValueError("accepted patch changed")
        return {**receipt, "replayed": True}
    if accepted:
        # Never apply to source. Copy the reviewed patch into a release-candidate artifact.
        artifact = run / "accepted.patch"
        raw = checked_file(run / "candidate.patch")
        if artifact.exists():
            if checked_file(artifact) != raw:
                raise ValueError("conflicting accepted artifact")
        else:
            with artifact.open("xb") as stream:
                stream.write(raw)
    state["receipt"] = receipt
    save(run / "state.json", state)
    return {**receipt, "replayed": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--scenario", choices=["passing", "regression", "review-blocked"], default="passing"
    )
    parser.add_argument("--allow-local-execution", action="store_true")
    args = parser.parse_args()
    if not args.allow_local_execution:
        parser.error("--allow-local-execution required; known trusted fixture only")
    try:
        state = prepare(args.output, "regression" if args.scenario == "regression" else "passing")
        binding = record_review(
            args.output,
            reviewer="fixture-reviewer",
            decision="request_changes" if args.scenario == "review-blocked" else "approve",
            findings=["Fixture review requests clarification before acceptance"]
            if args.scenario == "review-blocked"
            else [],
        )
        receipt = accept(args.output, binding, approver="fixture-manager")
        print(json.dumps({"checks": state["checks"], "receipt": receipt}, indent=2))
        return 0 if receipt["accepted"] else 1
    except (ValueError, OSError, TypeError) as error:
        print("change-workflow:", type(error).__name__, str(error))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
