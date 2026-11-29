import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


CHECKER = Path(__file__).resolve().parents[1] / "core/files/docs/process/tools/check_docs.py"


class LogArchiveTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.write_doc("README.md", "[Rendering](rendering.md)\n[Export](export.md)")
        self.write_doc("rendering.md", "[First](rendering/2026-1.md#entry)\n[Second](rendering/2026-2.md#entry)")
        self.write_doc("export.md", "[Previous year](export/2025.md#entry)")
        for archive in ("rendering/2026-1.md", "rendering/2026-2.md", "export/2025.md"):
            self.write_doc(archive, "## Entry")

    def write_doc(self, name, body):
        path = self.root / "docs/log" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("# Log\n\n**Summary:** Test log.\n\n" + body, encoding="utf-8")

    def check(self, expected_code):
        result = subprocess.run(
            [sys.executable, str(CHECKER), "--root", str(self.root), "--strict"],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(result.returncode, expected_code, result.stdout + result.stderr)
        return result.stdout

    def test_annual_and_numbered_archives(self):
        self.assertIn("6 documents", self.check(0))

    def test_only_the_matching_topic_can_index_its_parts(self):
        self.write_doc("rendering.md", "[First](rendering/2026-1.md#entry)\n`[Second](rendering/2026-2.md)`")
        self.write_doc("export.md", "[Year](export/2025.md)\n[Rendering](rendering/2026-2.md)")
        output = self.check(1)
        self.assertIn("docs/log/rendering/2026-2.md:1: error [index] not linked from its index docs/log/rendering.md", output)
        self.assertIn("1 errors, 0 warnings", output)

    def test_archive_without_a_topic(self):
        self.write_doc("assets/2026.md", "## Entry")
        self.assertIn("not linked from its index docs/log/assets.md", self.check(1))
