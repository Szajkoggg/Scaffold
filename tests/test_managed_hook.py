import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from workstation import managed_hook


class ManagedHookTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(prefix="scaffold hook ")
        self.addCleanup(scratch.cleanup)
        self.system = Path(scratch.name)
        self.registry = self.system / "hooks.json"
        self.target = self.system / managed_hook.SCRIPT_NAME

    def install(self, dry=False):
        managed_hook.install(self.system, Path(sys.executable), dry, scratch=True)

    def test_install_update_and_invocation(self):
        other = {"matcher": "^Bash$", "hooks": [{"type": "command", "command": "project-check"}]}
        self.registry.write_text(json.dumps({"description": "existing", "hooks": {"PreToolUse": [other]}}))
        original = self.registry.read_bytes()
        self.install(dry=True)
        self.assertEqual(self.registry.read_bytes(), original)
        self.assertFalse(self.target.exists())
        self.install()
        installed = self.registry.read_bytes()
        config = json.loads(installed)
        self.assertEqual(config["description"], "existing")
        preserved, guard = config["hooks"]["PreToolUse"]
        self.assertEqual(preserved, other)
        command = guard["hooks"][0]["command"]
        unrelated = self.system / "outside the project"
        unrelated.mkdir()
        for git_command in ("git add .", "git add -- README.md"):
            event = json.dumps({"tool_input": {"command": git_command}})
            argv = command if os.name == "nt" else ["/bin/sh", "-c", command]
            result = subprocess.run(argv, cwd=unrelated, input=event, text=True, capture_output=True, check=True)
            if git_command == "git add .":
                self.assertEqual(json.loads(result.stdout)["hookSpecificOutput"]["permissionDecision"], "deny")
            else:
                self.assertEqual(result.stdout, "")
        self.target.write_text("# old version")
        self.install()
        self.assertEqual(self.target.read_bytes(), managed_hook.SOURCE.read_bytes())
        self.assertEqual(self.registry.read_bytes(), installed)
        self.install()
        self.assertEqual(self.registry.read_bytes(), installed)

    def test_invalid_registry_survives(self):
        original = b"{unfinished"
        self.registry.write_bytes(original)
        with self.assertRaises(ValueError):
            self.install()
        self.assertEqual(self.registry.read_bytes(), original)
        self.assertFalse(self.target.exists())

    def test_preserves_unregistered_script(self):
        self.target.write_bytes(b"# system administrator's file")
        with self.assertRaisesRegex(ValueError, "not the registered scaffold hook"):
            self.install()
        self.assertEqual(self.target.read_bytes(), b"# system administrator's file")
        self.assertFalse(self.registry.exists())
