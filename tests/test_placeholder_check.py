import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


CHECKER = Path(__file__).resolve().parents[1] / "core/files/docs/process/tools/check_docs.py"


class PlaceholderCheckTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root / "docs").mkdir()

    def check(self, body, *flags):
        (self.root / "AGENTS.md").write_text("# Rules\n\n**Summary:** Rules.\n\n" + body, encoding="utf-8")
        return subprocess.run(
            [sys.executable, str(CHECKER), "--root", str(self.root), *flags],
            capture_output=True, text=True, check=False,
        )

    def test_default_markers(self):
        for marker in ("@@NAME@@", "TODO", "TBD: add results", "  XXX  ", "{{command}}"):
            with self.subTest(marker=marker):
                result = self.check(marker, "--strict")
                self.assertEqual(result.returncode, 1, result.stdout)
                self.assertIn("AGENTS.md:5: warning [placeholder]", result.stdout)
                self.assertIn(marker.strip().split(":")[0], result.stdout)
        self.assertEqual(self.check("@@NAME@@").returncode, 0)

    def test_examples_and_ordinary_prose(self):
        body = "TODO lists are useful.\nA TBD date.\n`@@NAME@@`\n~~~\nTODO\n~~~\n<!-- @@NAME@@ -->"
        self.assertEqual(self.check(body, "--strict").returncode, 0)
        self.assertEqual(self.check("```sh\n{{quick check}}\n```", "--strict").returncode, 1)

    def test_project_overrides_module_patterns(self):
        module_dir = self.root / "docs/process/check-docs.d"
        module_dir.mkdir(parents=True)
        (module_dir / "extra.json").write_text(json.dumps({"placeholder_patterns": ["PENDING"]}), encoding="utf-8")
        config = {"placeholder_patterns": [
            {"pattern": "PENDING", "disabled": True},
            {"pattern": r"@@\w+@@", "disabled": True},
            "<fill in>",
        ]}
        (self.root / "docs/check-docs.json").write_text(json.dumps(config), encoding="utf-8")
        self.assertEqual(self.check("@@NAME@@\nPENDING\n`<fill in>`", "--strict").returncode, 0)
        result = self.check("<fill in>", "--strict")
        self.assertEqual(result.returncode, 1)
        self.assertIn("<fill in>", result.stdout)

    def test_invalid_pattern_reports_config_path(self):
        (self.root / "docs/check-docs.json").write_text('{"placeholder_patterns":["["]}', encoding="utf-8")
        result = self.check("Ready.", "--strict")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("check-docs.json", result.stderr)
        self.assertIn("invalid placeholder_patterns", result.stderr)
