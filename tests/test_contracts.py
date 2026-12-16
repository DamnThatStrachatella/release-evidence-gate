import hashlib
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("gate_contracts", ROOT / "scripts/release_gate.py")
GATE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(GATE)


class ContractTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.config = self.root / "checks.json"
        self.value = {
            "version": 1,
            "stages": [
                {"name": name, "command": ["python", "-c", "pass"]}
                for name in sorted(GATE.REQUIRED)
            ],
        }

    def save(self):
        self.config.write_text(json.dumps(self.value), encoding="utf-8")

    def test_duplicate_json_keys_rejected(self):
        with self.assertRaises(ValueError):
            GATE.parse_config(b'{"version":1,"version":1,"stages":[]}')

    def test_unknown_top_level_key_rejected(self):
        self.value["stagez"] = []
        self.save()
        with self.assertRaises(ValueError):
            GATE.load_config(self.config)

    def test_unknown_stage_key_rejected(self):
        self.value["stages"][0]["timeout_secondz"] = 1
        self.save()
        with self.assertRaises(ValueError):
            GATE.load_config(self.config)

    def test_null_byte_in_command_rejected(self):
        self.value["stages"][0]["command"] = ["python\0"]
        self.save()
        with self.assertRaises(ValueError):
            GATE.load_config(self.config)

    def test_timeout_bounds_rejected(self):
        for timeout in (0, 601, 1.5, None):
            self.value["stages"][0]["timeout_seconds"] = timeout
            self.save()
            with self.subTest(timeout=timeout), self.assertRaises(ValueError):
                GATE.load_config(self.config)

    def test_config_error_leaves_no_evidence_directory(self):
        self.value["stages"] = []
        self.save()
        output = self.root / "run"
        with self.assertRaises(ValueError):
            GATE.verify(self.root, self.config, output)
        self.assertFalse(output.exists())

    def test_hash_describes_config_loaded_not_later_file_contents(self):
        self.save()
        original = self.config.read_bytes()

        def stage_result(stage, root, logs):
            self.config.write_text("changed during execution", encoding="utf-8")
            return {"name": stage["name"], "exit": 0, "passed": True, "error": None}

        with patch.object(GATE, "run_stage", side_effect=stage_result):
            report = GATE.verify(self.root, self.config, self.root / "run")
        self.assertEqual(report["config_sha256"], hashlib.sha256(original).hexdigest())
        self.assertEqual(len(report["stages"]), 5)

    def test_cli_requires_explicit_execution_acknowledgement(self):
        self.save()
        result = subprocess.run(
            [
                sys.executable,
                "-B",
                str(ROOT / "scripts/release_gate.py"),
                "--project",
                str(self.root),
                "--config",
                str(self.config),
                "--output",
                str(self.root / "run"),
            ],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("--allow-local-execution required", result.stderr)
        self.assertFalse((self.root / "run").exists())

    def test_successful_report_matches_persisted_json(self):
        self.save()
        output = self.root / "run"
        report = GATE.verify(self.root, self.config, output)
        self.assertTrue(report["passed"])
        self.assertEqual(report, json.loads((output / "report.json").read_text()))
        self.assertTrue(all((output / (name + ".log")).is_file() for name in GATE.REQUIRED))

    def test_never_overwrites_previous_evidence(self):
        self.save()
        output = self.root / "run"
        output.mkdir()
        sentinel = output / "report.json"
        sentinel.write_text("previous run", encoding="utf-8")
        with self.assertRaises(ValueError):
            GATE.verify(self.root, self.config, output)
        self.assertEqual(sentinel.read_text(), "previous run")


if __name__ == "__main__":
    unittest.main()
