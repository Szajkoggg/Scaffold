import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path

HOOK = Path(__file__).resolve().parents[1] / "core/files/docs/process/tools/check_git_staging.py"
spec = importlib.util.spec_from_file_location("check_git_staging", HOOK)
guard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)


class GitStagingTests(unittest.TestCase):
    def test_refuses_blanket_staging(self):
        for command in (
            "git add -A", "git add --all", "git add .", "git add -- ./", 'git add "."', "git add -vA",
            "git commit -a", "git commit --all", 'git commit -qam "reason"',
            "git status && git -C 'a directory' -c user.name=test add .", "echo ok; git commit -am note",
            "git status || git add .", "git status | git add -A", "git status\r\ngit add .",
            "GIT_OPTIONAL_LOCKS=0 git add -A", r'& "C:\Program Files\Git\cmd\git.exe" add .',
            "git commit -m 'a reason' -a", "git commit --author 'An Author' -a",
            "echo note # text\ngit add .", "cat <<'END'\nhello\nEND\ngit add .",
        ):
            with self.subTest(command=command):
                self.assertTrue(any(map(guard.blanket_staging, guard.segments(command))))

    def test_allows_explicit_paths_and_quoted_examples(self):
        for command in (
            "git add -- README.md", "git add './specific file'", "git add -- -A", "git commit -- -a",
            "git commit -m 'document git add .; git commit -a'", 'git commit -m "notes\n git add -A"',
            "git commit -mdata", "git commit -Fdata", "git commit -Cabc", "git commit -m -a",
            "git commit --message=-a", "git commit -Sabc", "git diff --all", "git status # git add .",
            "echo '&&' git add .", "cat <<'END'\ngit add .\nEND\ngit add -- one",
            "Set-Content note @'\ngit add .\n'@\ngit status", "git add -- 'semi;colon.txt'",
            "git status; echo 'unclosed",
        ):
            with self.subTest(command=command):
                self.assertFalse(any(map(guard.blanket_staging, guard.segments(command))))

    def test_hook_protocol(self):
        for tool in ("Bash", "PowerShell"):
            for command, blocked in (("git add .", True), ("git add -- note.md", False)):
                with self.subTest(tool=tool, command=command):
                    event = {"hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": {"command": command}}
                    result = subprocess.run([sys.executable, str(HOOK)], input=json.dumps(event),
                                            capture_output=True, text=True, check=True)
                    if blocked:
                        decision = json.loads(result.stdout)["hookSpecificOutput"]
                        self.assertEqual(decision["hookEventName"], "PreToolUse")
                        self.assertEqual(decision["permissionDecision"], "deny")
                        self.assertIn("explicit paths", decision["permissionDecisionReason"])
                    else:
                        self.assertEqual(result.stdout, "")
