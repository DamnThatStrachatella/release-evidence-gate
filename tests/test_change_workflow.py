import importlib.util
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
SPEC = importlib.util.spec_from_file_location(
    "change_workflow", ROOT / "scripts/change_workflow.py"
)
CHANGE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CHANGE)


class ChangeWorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.fixture.cleanup)
        cls.fixtures = Path(cls.fixture.name)
        cls.original = CHANGE.source_manifest(ROOT)
        cls.good = cls.fixtures / "good"
        cls.bad = cls.fixtures / "bad"
        cls.good_state = CHANGE.prepare(cls.good)
        cls.bad_state = CHANGE.prepare(cls.bad, "regression")

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.run = Path(temporary.name) / "run"
        shutil.copytree(self.good, self.run)

    def review(self, **kw):
        args = {"reviewer": "reviewer", "decision": "approve", "findings": []}
        args.update(kw)
        return CHANGE.record_review(self.run, **args)

    def accept(self, binding, **kw):
        return CHANGE.accept(self.run, binding, approver=kw.get("approver", "manager"))

    def test_baseline_and_actual_new_requirement_gap(self):
        self.assertTrue(self.good_state["eligible"])
        self.assertTrue(all(self.good_state["checks"].values()))
        log = (self.run / "probes/before.log").read_text(encoding="utf-8")
        self.assertIn("FAIL: test_suspended_manager", log)
        self.assertIn("FAIL: test_flag_is_strict", log)
        self.assertNotIn("ERROR:", log)
        self.assertEqual(CHANGE.source_manifest(ROOT), self.original)

    def test_candidate_runs_real_five_stage_gate(self):
        result = json.loads((self.run / "checks/candidate/report.json").read_bytes())
        self.assertEqual(
            {x["name"] for x in result["stages"]}, CHANGE.verify.__globals__["REQUIRED"]
        )
        self.assertTrue(all(x["passed"] for x in result["stages"]))
        self.assertIn("Ran 5 tests", (self.run / "probes/after.log").read_text(encoding="utf-8"))

    def test_accept_exports_only_reviewed_patch_not_source(self):
        receipt = self.accept(self.review())
        self.assertTrue(receipt["accepted"])
        self.assertFalse(receipt["deployed"])
        self.assertEqual(
            (self.run / "accepted.patch").read_bytes(), (self.run / "candidate.patch").read_bytes()
        )
        self.assertEqual(CHANGE.source_manifest(ROOT), self.original)

    def test_no_review_and_wrong_binding_fail(self):
        with self.assertRaises(ValueError):
            self.accept("anything")
        self.review()
        with self.assertRaises(ValueError):
            self.accept("different review")
        self.assertFalse((self.run / "accepted.patch").exists())

    def test_separate_actor_labels_required(self):
        with self.assertRaises(ValueError):
            self.review(reviewer="fixture-worker")
        binding = self.review()
        with self.assertRaises(ValueError):
            self.accept(binding, approver="fixture-worker")

    def test_unresolved_review_blocks_passing_checks(self):
        binding = self.review(decision="request_changes", findings=["Need ownership clarification"])
        result = self.accept(binding)
        self.assertFalse(result["accepted"])
        self.assertFalse((self.run / "accepted.patch").exists())

    def test_approval_with_findings_still_blocks(self):
        self.assertFalse(self.accept(self.review(findings=["Unresolved defect"]))["accepted"])

    def test_regression_cannot_be_approved_into_success(self):
        self.assertFalse(self.bad_state["eligible"])
        self.assertFalse(self.bad_state["checks"]["candidate_passed"])
        self.assertFalse(self.bad_state["checks"]["owner_acceptance_passed"])
        binding = CHANGE.record_review(
            self.bad, reviewer="reviewer", decision="approve", findings=[]
        )
        self.assertFalse(CHANGE.accept(self.bad, binding, approver="manager")["accepted"])
        self.assertFalse((self.bad / "accepted.patch").exists())

    def test_candidate_change_after_review_invalidates_acceptance(self):
        binding = self.review()
        target = self.run / "workspace/sample/policy.py"
        target.write_bytes(target.read_bytes() + b"\n# changed\n")
        with self.assertRaises(ValueError):
            self.accept(binding)
        self.assertFalse((self.run / "accepted.patch").exists())

    def test_added_file_invalidates_review(self):
        (self.run / "workspace/extra.py").write_text("pass", encoding="utf-8")
        with self.assertRaises(ValueError):
            self.review()

    def test_changed_evidence_is_not_rebound_by_new_review(self):
        for name in (
            "owner/acceptance.py",
            "owner/checks.json",
            "checks/candidate/report.json",
            "candidate.patch",
        ):
            with self.subTest(name=name):
                path = self.run / name
                old = path.read_bytes()
                path.write_bytes(old + b" ")
                with self.assertRaises(ValueError):
                    self.review()
                path.write_bytes(old)

    def test_source_change_after_checks_invalidates_acceptance(self):
        binding = self.review()
        with patch.object(CHANGE, "source_manifest", return_value={"changed": "digest"}):
            with self.assertRaises(ValueError):
                self.accept(binding)

    def test_exact_review_and_acceptance_replays(self):
        binding = self.review()
        self.assertEqual(binding, self.review())
        self.assertFalse(self.accept(binding)["replayed"])
        self.assertTrue(self.accept(binding)["replayed"])
        with self.assertRaises(ValueError):
            self.accept(binding, approver="another-manager")
        with self.assertRaises(ValueError):
            self.review(decision="request_changes", findings=["Changed mind"])

    def test_accepted_patch_tampering_is_detected_on_retry(self):
        binding = self.review()
        self.accept(binding)
        (self.run / "accepted.patch").write_text("changed", encoding="utf-8")
        with self.assertRaises(ValueError):
            self.accept(binding)

    def test_restart_after_artifact_before_receipt_is_reconciled(self):
        binding = self.review()
        save = CHANGE.save

        def fail_receipt(path, value):
            if value.get("receipt") is not None:
                raise OSError("simulated interrupted receipt persistence")
            return save(path, value)

        with patch.object(CHANGE, "save", side_effect=fail_receipt), self.assertRaises(OSError):
            self.accept(binding)
        self.assertTrue((self.run / "accepted.patch").exists())
        self.assertTrue(self.accept(binding)["accepted"])
        self.assertTrue(self.accept(binding)["replayed"])

    def test_preexisting_conflicting_artifact_is_not_overwritten(self):
        binding = self.review()
        (self.run / "accepted.patch").write_text("other content", encoding="utf-8")
        with self.assertRaises(ValueError):
            self.accept(binding)
        self.assertEqual((self.run / "accepted.patch").read_text(), "other content")

    def test_existing_run_cannot_be_overwritten(self):
        with self.assertRaises(FileExistsError):
            CHANGE.prepare(self.run)
        self.assertTrue((self.run / "candidate.patch").is_file())

    def test_invalid_review_is_rejected(self):
        for kwargs in (
            {"reviewer": ""},
            {"decision": "maybe"},
            {"decision": "request_changes"},
            {"findings": ["x" * 201]},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                self.review(**kwargs)

    def test_unknown_recipe_and_source_overlap_fail_before_execution(self):
        with self.assertRaises(ValueError):
            CHANGE.prepare(self.run / "unknown", "arbitrary-code")
        with self.assertRaises(ValueError):
            CHANGE.prepare(ROOT / "sample/run")

    def test_linked_inputs_are_not_treated_as_regular_files(self):
        with (
            patch.object(CHANGE.stat, "S_ISREG", return_value=False),
            self.assertRaises(ValueError),
        ):
            CHANGE.checked_file(self.run / "candidate.patch")

    def test_cli_requires_explicit_local_execution_acknowledgement(self):
        with (
            patch.object(sys, "argv", ["change_workflow", "--output", str(self.run / "unused")]),
            self.assertRaises(SystemExit) as raised,
        ):
            CHANGE.main()
        self.assertEqual(raised.exception.code, 2)
