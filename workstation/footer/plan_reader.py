"""Read scaffold plan progress for terminal status lines."""
from __future__ import annotations

import re
from pathlib import Path
from typing import NamedTuple


class PlanSummary(NamedTuple):
    name: str
    done: int
    total: int
    stopped: bool
    detail: str


def project_root(start) -> Path | None:
    """The scaffolded project the session is in: the nearest folder upwards with .scaffold/manifest.json."""
    if not start:
        return None
    folder = Path(start)
    for candidate in (folder, *folder.parents):
        if (candidate / ".scaffold" / "manifest.json").is_file():
            return candidate
    return None


def read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return ""


def plan_summaries(root: Path):
    """Read active plans and their next step or recorded stop reason."""
    active = []
    for plan in sorted((root / "docs" / "plans").glob("*.md")):
        if plan.name == "README.md":
            continue
        text = read(plan)
        header = re.split(r"^## ", text, maxsplit=1, flags=re.M)[0]
        status_line = re.search(r"^Status:[ \t]*(.+)$", header, re.M)
        status = status_line.group(1).strip() if status_line else ""
        if not status.lower().startswith(("approved", "in progress", "stopped")):
            continue
        steps = re.search(r"^## Steps\s*$(.*?)(?=^## |\Z)", text, re.M | re.S)
        boxes = re.findall(r"^- \[([ xX])\][ \t]*(.*)$", steps.group(1) if steps else "", re.M)
        done = sum(1 for mark, _ in boxes if mark != " ")
        stopped = status.lower().startswith("stopped")
        if stopped:
            reason = re.search(r"^Stop reason:[ \t]*(.*)$", header, re.I | re.M)
            detail = reason.group(1).strip() if reason else status[len("stopped"):].strip(" \t:-–—()")
            if not detail:
                notes = re.search(r"^## Notes[ \t]*$(.*?)(?=^## |\Z)", text, re.M | re.S)
                reasons = re.findall(r"^[ \t]*(?:- )?(?:Stopped|Stop reason):[ \t]*(.+)$",
                                     notes.group(1) if notes else "", re.I | re.M)
                detail = reasons[-1] if reasons else ""
        else:
            title = next((title for mark, title in boxes if mark == " "), "")
            detail = re.sub(r"^\d+[.)][ \t]+", "", title).strip()
        name = re.sub(r"^\d{4}-\d{2}-\d{2}-", "", plan.stem)
        active.append(PlanSummary(name, done, len(boxes), stopped, detail))
    return active


def active_plans(root: Path):
    """Four-field progress records used by the Claude status line."""
    return [(plan.name, plan.done, plan.total, plan.stopped) for plan in plan_summaries(root)]
