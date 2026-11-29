"""Warn the main Codex thread before compaction, using the latest local transcript usage sample."""
import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path

TAIL_BYTES = 1024 * 1024


def context_percent(transcript: Path):
    # Usage records include the effective window for this model and session. The lifetime total
    # grows across compactions, so only last_token_usage measures the active conversation.
    with transcript.open("rb") as stream:
        header = json.loads(stream.readline(TAIL_BYTES))
        source = header.get("payload", {}).get("source")
        if header.get("type") != "session_meta" or isinstance(source, dict) and "subagent" in source:
            return None
        start = max(0, stream.seek(0, 2) - TAIL_BYTES)
        stream.seek(start)
        lines = stream.read().splitlines()
    for line in reversed(lines[1:] if start else lines):
        if b'"token_count"' not in line and b'"compacted"' not in line:
            continue
        try:
            record = json.loads(line)
        except ValueError:
            continue  # Codex can still be appending the last record.
        if record.get("type") == "compacted":
            return None
        payload = record.get("payload", {})
        if record.get("type") == "event_msg" and payload.get("type") == "token_count":
            info = payload.get("info") or {}
            window = info.get("model_context_window")
            used = (info.get("last_token_usage") or {}).get("total_tokens")
            if isinstance(window, int) and window > 0 and isinstance(used, int) and used >= 0:
                return 100 * used / window
    return None


def main():
    data = json.load(sys.stdin)
    if not data.get("transcript_path") or data.get("agent_type") or data.get("agent_id"):
        return
    transcript = Path(data["transcript_path"])
    used = context_percent(transcript)
    if used is None:
        return
    threshold = float(os.environ.get("WRAP_UP_GUARD_AT", "85"))
    key = hashlib.sha256(os.fsencode(transcript)).hexdigest()
    marker = Path(tempfile.gettempdir()) / "codex-wrap-up" / key
    if used < threshold - 10:
        marker.unlink(missing_ok=True)
    if used < threshold:
        return
    marker.parent.mkdir(exist_ok=True)
    try:
        marker.touch(exist_ok=False)
    except FileExistsError:
        return
    notice = f"Estimated context usage is {used:.0f}%. Wrap up this session."
    instruction = (notice + ' Finish the current step, run docs/process/session.md "Wrap-up", '
                   "record unfinished work in docs/STATUS.md and end the session.")
    event = data["hook_event_name"]
    if event == "Stop":
        print(json.dumps({"decision": "block", "reason": instruction, "systemMessage": notice}))
    else:
        print(json.dumps({"systemMessage": notice, "hookSpecificOutput": {
            "hookEventName": event, "additionalContext": instruction}}))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        pass  # A missing transcript or changed schema must never interrupt work.
