"""Local stdio MCP provider for the Codex CLI status line."""
from __future__ import annotations

import json
import os
import sqlite3
import subprocess
import sys
import time
from contextlib import closing
from functools import lru_cache
from pathlib import Path
from uuid import UUID

from plan_reader import plan_summaries, project_root

URI = "ui://scaffold-footer/status"
TOOL = {
    "name": "statusline", "title": "Scaffold footer",
    "description": "Display project plan and cache usage in the Codex CLI.",
    "inputSchema": {"type": "object", "properties": {}},
    "_meta": {"openai/ui": {"entrypoints": [{"type": "statusline", "resourceUri": URI}]}},
}


def quota_windows(snapshot):
    """Codex can return either duration in either slot, alongside unrelated limit buckets."""
    result = {}
    if snapshot.get("limit_id") not in (None, "codex"):
        return result
    for key in ("primary", "secondary"):
        window = snapshot.get(key) or {}
        minutes, used = window.get("window_minutes"), window.get("used_percent")
        if minutes in (300, 10080) and isinstance(used, (float, int)):
            result[minutes] = window
    return result


@lru_cache(maxsize=16)
def rollout_usage(path, size, modified):
    # Key by file revision. Read only complete token records in a bounded tail.
    with path.open("rb") as stream:
        start = max(0, size - 1024 * 1024)
        stream.seek(start)
        lines = stream.read(size - start).splitlines()
    percent = None
    windows = {}
    for line in reversed(lines[1:] if start else lines):
        if b'"token_count"' not in line:
            continue
        try:
            event = json.loads(line)
        except ValueError:
            continue
        payload = event.get("payload") or {}
        if event.get("type") != "event_msg" or payload.get("type") != "token_count":
            continue
        usage = (payload.get("info") or {}).get("last_token_usage") or {}
        total, cached = usage.get("input_tokens"), usage.get("cached_input_tokens")
        if percent is None and isinstance(total, int) and isinstance(cached, int) and total > 0 and 0 <= cached <= total:
            percent = round(100 * cached / total)
        for minutes, window in quota_windows(payload.get("rate_limits") or {}).items():
            windows.setdefault(minutes, window)
        if percent is not None and len(windows) == 2:
            break
    return percent, windows


def thread_usage(thread_id):
    # The provider snapshot contains lifetime totals. The local thread index identifies
    # the selected thread's rollout, including when the user switches to an older thread.
    if not isinstance(thread_id, str):
        return None, {}
    home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex").resolve()
    try:
        key = str(UUID(thread_id))
        uri = (home / "state_5.sqlite").as_uri() + "?mode=ro"
        with closing(sqlite3.connect(uri, uri=True, timeout=0.05)) as db:
            row = db.execute("SELECT rollout_path FROM threads WHERE id = ?", (key,)).fetchone()
        if row:
            filename = row[0]
            # SQLite can store the Win32 extended-length spelling of the same local path.
            if os.name == "nt":
                if filename.startswith("\\\\?\\UNC\\"):
                    filename = "\\\\" + filename[8:]
                elif filename.startswith("\\\\?\\") and filename[5:7] == ":\\":
                    filename = filename[4:]
            path = Path(filename).resolve()
            if path.is_relative_to(home) and path.name.endswith(f"-{key}.jsonl"):
                stat = path.stat()
                return rollout_usage(path, stat.st_size, stat.st_mtime_ns)
    except (AttributeError, OSError, ValueError, sqlite3.Error):
        pass
    return None, {}


@lru_cache(maxsize=8)
def git_summary(cwd, interval):
    """Keep Git probes within the provider's one-second response budget."""
    deadline = time.monotonic() + 0.45

    def git(*args):
        return subprocess.run(["git", "-C", cwd, *args],  # noqa: S603, S607
                              capture_output=True, text=True, errors="replace",
                              timeout=max(0.01, deadline - time.monotonic())).stdout.strip()

    summary = ""
    branch = ""
    try:
        # -z keeps paths with spaces or newlines intact. A rename has a second path.
        status = git("--no-optional-locks", "status", "--porcelain=v2", "--branch", "-z", "-uall")
        records = iter(status.split("\0"))
        changed = 0
        for record in records:
            if record.startswith("# branch.head "):
                branch = record[len("# branch.head "):]
            elif record.startswith(("1 ", "2 ", "u ", "? ")):
                changed += 1
                if record.startswith("2 "):
                    next(records, None)
        if not branch:
            return ""
        label = f"{changed} changed" if changed else "clean"
        summary = f"{branch} ({label})"
        base = git("symbolic-ref", "--short", "refs/remotes/origin/HEAD")
        comparison = ""
        for ref in (base,) if base else ("main", "master"):
            comparison = git("merge-base", ref, "HEAD")
            if comparison:
                break
        # Include staged and unstaged tracked lines alongside the branch's committed diff.
        # Untracked files contribute to the status count until Git has a diff for them.
        totals = git("diff", "--numstat", "--no-ext-diff", comparison or "HEAD", "--")
        added = removed = 0
        for line in totals.splitlines():
            counts = line.split("\t", 2)
            if len(counts) == 3 and counts[0].isdigit() and counts[1].isdigit():
                added += int(counts[0])
                removed += int(counts[1])
        if added or removed:
            summary += f" +{added} -{removed}"
        return summary
    except (OSError, subprocess.SubprocessError):
        pass
    return summary or branch


def render(state):
    thread = state.get("thread") or {}
    cwd = (thread.get("workspace") or {}).get("cwd")
    model = thread.get("model") or {}
    fields = []

    def add(label, color):
        if label:
            fields.append({"type": "text", "props": {"color": color}, "children": [label]})

    add(" ".join(filter(None, [model.get("display_name"), model.get("reasoning_level")])), "status-model")
    percent, recent_windows = thread_usage(thread.get("id"))
    if percent is not None:
        add(f"last request: {percent}% cached", "status-usage")
    else:
        add("last request: cache unavailable", "status-metadata")
    if cwd:
        add(Path(cwd).name or cwd, "status-path")
        add(git_summary(cwd, int(time.monotonic() // 10)), "status-branch")
    context = ((thread.get("usage") or {}).get("context") or {}).get("used_percentage")
    if context is not None:
        add(f"context {context:.0f}%", "status-usage")
    windows = {}
    for limit in (state.get("account") or {}).get("rate_limits") or []:
        windows.update(quota_windows(limit))
    for minutes, label in ((300, "5h"), (10080, "weekly")):
        window = windows.get(minutes) or recent_windows.get(minutes) or {}
        reset = window.get("resets_at")
        if window and (reset is None or reset > time.time()):
            add(f"{label} {window['used_percent']:.0f}% used", "status-limit")
        elif minutes == 10080:
            add(f"{label} unavailable", "status-metadata")
    root = project_root(cwd)
    plans = plan_summaries(root) if root else []
    if plans:
        plan = plans[0]
        label = f"plan {plan.name}"
        if plan.total:
            label += f" {plan.done}/{plan.total}"
        if plan.stopped:
            label += " stopped"
        if len(plans) > 1:
            label += f" +{len(plans) - 1}"
        if plan.detail:
            detail = " ".join(plan.detail.split())
            if len(detail) > 60:
                detail = detail[:59].rstrip() + "…"
            label += f" · {detail}"
        add(label, "status-progress")
    return {"type": "row", "props": {"gap": 2, "wrap": "wrap"}, "children": fields}


def respond(method, params):
    if method == "initialize":
        return {"protocolVersion": "2025-06-18", "serverInfo": {"name": "scaffold-footer", "version": "1"},
                "capabilities": {"resources": {}, "tools": {}}}
    if method == "tools/list":
        return {"tools": [TOOL]}
    if method == "resources/templates/list":
        return {"resourceTemplates": []}
    if method == "resources/list":
        return {"resources": [{"uri": URI, "name": "Scaffold footer", "mimeType": "application/json"}]}
    if method == "resources/read" and params.get("uri") == URI:
        state = params.get("_meta", {}).get("com.openai/codex-statusline-state", {})
        return {"contents": [{"uri": URI, "mimeType": "application/json", "text": json.dumps(render(state))}]}
    if method == "tools/call" and params.get("name") == TOOL["name"]:
        return {"content": [{"type": "text", "text": f"Scaffold footer resource: {URI}"}]}
    if method == "ping":
        return {}
    raise KeyError(method)


if __name__ == "__main__":
    for line in sys.stdin.buffer:
        reply = {"jsonrpc": "2.0", "id": None}
        try:
            request = json.loads(line)
            if "id" not in request:
                continue
            reply["id"] = request["id"]
            reply["result"] = respond(request["method"], request.get("params", {}))
        except KeyError:
            reply["error"] = {"code": -32601, "message": "Unknown method or resource"}
        except (TypeError, ValueError, AttributeError):
            reply["error"] = {"code": -32602, "message": "Invalid request"}
        print(json.dumps(reply), flush=True)
