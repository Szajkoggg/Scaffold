"""PreToolUse hook for Claude Code and Codex. See git.md, "Stage explicit paths"."""
import json
import re
import sys


# Keep quoted arguments together, including separators inside a commit message. Neither shell is evaluated.
WORD = r"""(?:'(?:''|[^'])*'|"(?:\\.|`.|[^"\\`])*"|[\\`][\s\S]|[^\s;&|<'"\\`])+"""
TOKEN = re.compile(
    r"""(?P<space>[ \t\r]+|[\\`]\r?\n)|(?P<comment>\#[^\n]*)"""
    r"""|(?P<here_string>@(?P<quote>['"])[ \t]*\r?\n[\s\S]*?^(?P=quote)@)"""
    r"""|(?P<heredoc><<-?[ \t]*(?P<delimiter>['"]?[\w.-]+['"]?))"""
    r"""|(?P<separator>[;&|\n])|(?P<word>""" + WORD + r""")|(?P<literal>.)""",
    re.MULTILINE,
)
ASSIGNMENT = re.compile(r"[A-Za-z_]\w*=")


def segments(command):
    words = []
    delimiters = []
    pos = 0
    while pos < len(command):
        token = TOKEN.match(command, pos)
        pos = token.end()
        kind, value = token.lastgroup, token.group()
        if kind in ("space", "comment"):
            continue
        if kind == "heredoc":
            delimiters.append(token["delimiter"].strip("'\""))
        if kind == "separator":
            if words:
                yield words
            words = []
            if value == "\n":
                for delimiter in delimiters:
                    end = re.compile(r"^\t*" + re.escape(delimiter) + r"\r?$", re.MULTILINE).search(command, pos)
                    pos = end.end() if end else len(command)
                delimiters.clear()
        else:
            if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
                value = value[1:-1]
            words.append(value)
    if words:
        yield words


def blanket_staging(words):
    i = 0
    while i < len(words) and ASSIGNMENT.match(words[i]):
        i += 1
    if i == len(words) or re.split(r"[\\/]", words[i])[-1].lower() not in ("git", "git.exe"):
        return False
    i += 1
    while i < len(words) and words[i].startswith("-"):
        i += 2 if words[i] in ("-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env") else 1
    if i >= len(words) or words[i] not in ("add", "commit"):
        return False
    adding = words[i] == "add"
    # Letters after an option taking a value belong to that value (e.g. commit -mdata or -Ffile).
    value_flags = "U" if adding else "mFCctuS"
    takes_value = ({"--chmod", "--pathspec-from-file", "--unified", "--inter-hunk-context"} if adding else
                   {"--message", "--file", "--reuse-message", "--reedit-message", "--template", "--author",
                    "--date", "--cleanup", "--fixup", "--squash", "--trailer", "--pathspec-from-file"})
    i += 1
    options = True
    while i < len(words):
        arg = words[i]
        i += 1
        if adding and arg in (".", "./", ".\\"):
            return True
        if not options:
            continue
        if arg == "--":
            options = False
        elif arg == "--all":
            return True
        elif arg in takes_value:
            i += 1
        elif arg.startswith("-") and not arg.startswith("--"):
            for offset, flag in enumerate(arg[1:], 2):
                if flag == ("A" if adding else "a"):
                    return True
                if flag in value_flags:
                    # -u and -S for commit take optional, attached values.
                    if offset == len(arg) and (adding or flag not in "uS"):
                        i += 1
                    break
    return False


def main():
    event = json.load(sys.stdin)
    command = event.get("tool_input", {}).get("command", "")
    if isinstance(command, str) and any(blanket_staging(words) for words in segments(command)):
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": "Stage explicit paths with git add -- <files>, then commit the staged changes.",
        }}))


if __name__ == "__main__":
    main()
