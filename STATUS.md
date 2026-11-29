# Status

**Summary:** Core, the modules, the workstation layer and the proposal flow have been tested in scratch folders.
The full-check guidance covers helper scripts, and the documentation checker detects unfinished prose markers.

<!-- A snapshot, rewritten at the end of each working session; history is in the git log. Under ~60 lines. -->

Updated: 2026-11-29

## Now

- **Core**: rules, nine principles, sessions (two can share a tree when one only writes plans), plans (open
  questions with defaults, a length guide, a folder for the material a plan refers to), research,
  documentation with its checker, health, eight agent roles with model and effort, six plan templates.
- **Review**: the reviewer reads a change by a method (whole functions, deletions, peers, inputs), checks it against
  its plan (missing, different, extra), reviews plans before approval on offer, raises the bar on later rounds, and
  labels every finding fix or decision; the module reviewers label theirs the same way. A second reviewer from the
  other model family (`codex exec`, `claude -p`) is offered for risky changes.
- **Modules ready**: `unity`, `dotnet`, `typescript`, `blender`, `web-ui`, `python`, `release`, `backend`.
  **Partial**: `visual-review` (no review-sheet generator) and `asset-pipeline` (no validator); both wait for a
  project that needs them (their `NOTES.md`, "Open").
- **Workstation**: personal rules, skills (`scaffold`, `scaffold-propose`, `grill-me`), status line, desktop
  notifications (`notify.py`: a permission prompt, or a turn over 30 s finished), Claude Code and Codex CLI themes with matching
  Windows Terminal schemes, the Codex footer, environment variables. The optional Codex CLI footer shares Claude's
  plan reader and shows the next unchecked step or recorded stop reason, cache reuse, quota usage and Git changes.
  Installed on two workstations; notifications on one so far. Setup defaults Codex to "Approve for me" and
  preserves explicit user preferences.
- **scaffold.py** stops when the clone is behind its upstream (apply, update, workstation) and when a project was
  updated from a scaffold commit the clone lacks (update; `status` warns). `--stale-ok` goes on.
- **Wrap-up guard**: Claude Code warns at 90% from its status line. Local Codex warns at an estimated 85%
  from its transcript. The reader recognized a live usage sample. Warning, rearming and turn-end behavior
  pass synthetic checks. A live warning before compaction still needs verification.
- **Proposals**: #1, #2, #5 and #7 are closed and published on GitHub. Topic logs can split within a year, and the
  documentation checker requires every archive part to be linked from its topic. Workstation setup installs a managed
  Codex staging guard. Scratch install, update and invocation pass. Installation on this Windows machine awaits UAC approval.
  Project hooks remain available. #3, #4 and #6 await a decision.

## Next

1. **Continue real-project trials**: scaffold a new project and exercise the update workflow. Note every friction:
   fix it here, or let the project propose it (`playbooks/propose.md`). Watch live: the wrap-up guard firing, a
   plan review, a permission-prompt notification (the hook filters on `notification_type`, unconfirmed live).
2. **Install the workstation on the second computer** (pulls the clone first, by the new freshness check).
3. **Build the waiting parts with the first project that needs them**: the review-sheet generator
   (`visual-review`) and an asset validator (`asset-pipeline`).
4. **Ideas, not decided** (from a review of others' Claude Code repos; wait for real use to show the need):
   - a review offered at commit time, for larger unplanned diffs;
   - tagging a plan's key decisions (reuses, extends, new, diverges, breaking);
   - a list of owed follow-ups raised when their area is touched, unless `STATUS.md` "Next" already does it;
   - on update, offering the rules a project's `AGENTS.md` lacks from the current template;
   - a language-independent code check (files past their size trigger, `WORKAROUND:` markers);
   - CI templates per stack; git-describe versioning in `release`.
5. **Decided against splitting the scaffold into one repository per skill**: shared text would be copied or need a
   contract repository, versions would drift, and owned files, the manifest and `scaffold.py update` assume one
   repository.

## Open questions

None.

## Health

- All eight presets apply and update in scratch folders. Each delivers six Codex project skills and passes
  the pre-bootstrap docs check (0 errors, 5 warnings). A scratch workstation receives personal guidance, three
  skills and a parseable Codex footer. A fresh Codex session in a generated project still needs a workflow trial.
- The workstation delivers Codex personal skills to `~/.agents/skills` and reports edited legacy files for
  merging. Codex receives named core and selected module agents and runs the reviewer before
  closing a code-changing plan. A live delegation trial is pending.
- The scaffold's Python scripts pass the `python` module's ruff rules (`uvx ruff`; tools started by name carry
  `noqa: S603, S607`). Two lines from before 2026-11-27 are past 120 characters (`scaffold.py`, the status line's
  docstring).
- Audited 2026-11-27: agent wrappers match their roles and "Runs at" tables, skills cite existing sections, no
  personal names in delivered content. `visual-review` and `asset-pipeline` have no `## Sources` yet (their
  `NOTES.md`, "Open").
- **Gap**: `scaffold.py` has no automated tests; it was tested by hand (apply, update, status, detect, workstation
  into a scratch home, the freshness and downgrade checks against throwaway clones). Worth a small test suite
  before larger changes to it.
