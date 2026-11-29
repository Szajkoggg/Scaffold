# Playbook: set up a workstation

**Summary:** Installs the user's personal layer on this computer: personal skills (`grill-me`, `scaffold`) for
Claude Code and Codex, the personal rules, the status line and settings. Safe to rerun: it updates what it installed
and never overwrites what the user changed.

What is installed is listed in `workstation/workstation.json`; the personal rules are `workstation/personal.md`.
Personal skills go to `~/.claude/skills/` and `~/.agents/skills/`. When updating a workstation that used
`~/.codex/skills/`, the manifest retires clean scaffold copies. If it reports an edited legacy copy, compare
it with the new destination, keep the user's edits there, and resolve the duplicate with the user. Other
personal skills remain under their existing paths.

## Steps

1. **Check prerequisites**: Python 3.9+ (`python --version`, on Windows also `py --version`), Git, and which tools
   are installed (`~/.claude`, `~/.codex`). Say what is missing; a tool that is not installed can still get its
   files.
2. **Dry run**: `python <scaffold>/scaffold.py workstation --dry-run`. Show the user the list in a few lines: what
   is added, updated, what conflicts.
3. **Ask once** whether to go ahead, naming any conflict. A conflict (`!`) is a file that exists but did not come
   from the scaffold, or was edited since: recommend per file which version to keep, after reading both.
4. **Install**: the same command without `--dry-run`. Then resolve conflicts the user decided: copy the chosen
   version from `~/.scaffold/incoming-workstation/` over the file, or keep it; rerun the command so the manifest
   (`~/.scaffold/workstation.json`) records the result.
5. **Personal rules** are written between `<!-- scaffold:personal -->` markers in `~/.claude/CLAUDE.md` and
   `~/.codex/AGENTS.md`; whatever else is in those files stays as it is.
   **Environment variables** (`env` in `workstation.json`) are set for the user: fixed values (`DISABLE_TELEMETRY`)
   and paths found on this machine (`BLENDER`: the newest Blender install). On Windows the script sets them with
   `setx`; elsewhere it prints the line for the shell profile. A path not found is reported, not guessed: ask the
   user where the tool is, or leave it unset if the machine does not need it.
6. **Report**: what was installed, what was kept, and that a new chat (or a restart of the tool) is needed for skills,
   settings and environment variables to load; MCP servers started by a tool see a new variable only after that
   tool restarts.

For the Codex CLI footer alone, use python scaffold.py workstation --codex-footer-only. The full setup also
installs this preset. Existing footer selections are preserved. Merging into existing TOML requires Python 3.11+.

Workstation setup sets Codex's user defaults to `approval_policy = "on-request"` and
`approvals_reviewer = "auto_review"` ("Approve for me"). Explicit user settings take precedence.
To install just these defaults on an existing machine, run `python scaffold.py workstation --codex-approvals-only`.

Full workstation setup installs the shared Git staging guard as a system Codex hook for all local users.
It requests OS administrator approval when the machine copy needs changing. Windows needs a machine-installed
Python with administrator-owned files. On macOS and Linux the installer prefers `/usr/bin/python3`.
The installed hook runs the system copy of the script in isolated Python. Other system hooks stay in place.
For this step alone, run `python scaffold.py workstation --codex-managed-hook-only`. After restarting Codex,
`/hooks` lists the system entry as managed. The project fallback can stay unapproved on this machine.
With `--home DIR`, setup exercises the installer under `DIR/.scaffold/system-codex` without elevation.

The full setup installs Graphite, Honey, Paper and Vaporwave in `~/.codex/themes/`. In the Codex CLI,
use `/theme` to preview one on code and diffs and save the selection. For the matching terminal background
and ANSI colors, select the same color scheme in the Windows Terminal profile.

The full install also delivers an optional custom Codex CLI footer. When the user wants it, register
`~/.codex/scaffold-footer/codex_footer.py` with `codex mcp add scaffold-footer -- <python> -B -u <script>`
using absolute paths. Enable `codex features enable tui_extensions_statusline` and select the provider
with `tui.status_line_provider = { server = "scaffold-footer", tool = "statusline" }` in the user config.
Restart the CLI. The provider reads the active plan under the displayed thread's project and the last
request's cached fraction from its local rollout. Until a sample is available the cache field reads `cache unavailable`. To switch back,
choose the built-in footer in `/statusline`.

## When the user wants something added

A personal setting, skill or rule the user wants on every computer goes into `workstation/` in the scaffold
repository (not only into this computer's files), then this playbook is rerun. Remind the user to commit and push the
scaffold repository.
