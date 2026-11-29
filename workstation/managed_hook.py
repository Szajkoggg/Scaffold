"""Install the scaffold's Git staging guard in the Codex system hook registry."""
import argparse
import ctypes
import json
import os
import shlex
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "core/files/docs/process/tools/check_git_staging.py"
LABEL = "Checking explicit Git staging (scaffold)"
SCRIPT_NAME = "scaffold-check-git-staging.py"


def system_dir():
    if os.name != "nt":
        return Path("/etc/codex")
    buf = ctypes.create_unicode_buffer(260)
    if ctypes.windll.shell32.SHGetFolderPathW(None, 0x23, None, 0, buf):
        raise OSError("Cannot locate the Windows common application data directory")
    return Path(buf.value) / "OpenAI" / "Codex"


def elevated():
    return bool(ctypes.windll.shell32.IsUserAnAdmin()) if os.name == "nt" else os.geteuid() == 0


def windows_setup(action, python):
    buf = ctypes.create_unicode_buffer(260)
    if not ctypes.windll.kernel32.GetSystemDirectoryW(buf, len(buf)):
        raise OSError("Cannot locate Windows PowerShell")
    shell = Path(buf.value) / "WindowsPowerShell/v1.0/powershell.exe"
    subprocess.run([str(shell), "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "RemoteSigned",
                    "-File", str(HERE / "managed_hook_windows.ps1"),
                    action, str(python)], check=True)  # noqa: S603 - fixed installer and arguments


def check_posix_path(path):
    # Allow platform symlinks such as macOS /etc, checking both the link and its resolved location.
    for item in {path, *path.parents, path.resolve(), *path.resolve().parents}:
        if item.is_symlink() and item.lstat().st_uid != 0:
            raise ValueError(f"managed hook path has a non-root-owned link: {item}")
        if item.exists():
            info = item.stat()
            if info.st_uid != 0 or info.st_mode & 0o022:
                raise ValueError(f"managed hook requires a root-owned path without group or other writes: {item}")


def registration(python, target):
    args = [python.as_posix(), "-I", "-S", "-B", target.as_posix()]
    command = subprocess.list2cmdline(args) if os.name == "nt" else shlex.join(args)
    return {"type": "command", "command": command, "statusMessage": LABEL, "timeout": 5}


def merged_registry(original, handler):
    data = json.loads(original.decode("utf-8-sig")) if original is not None else {}
    groups = data.setdefault("hooks", {}).setdefault("PreToolUse", [])
    found = False
    for group in groups:
        if group.get("matcher") == "^Bash$":
            for i, hook in enumerate(group["hooks"]):
                if hook.get("statusMessage") == LABEL and hook.get("type") == "command":
                    if found:
                        raise ValueError("duplicate scaffold staging guards in system hooks.json")
                    group["hooks"][i] = handler
                    found = True
    if not found:
        groups.append({"matcher": "^Bash$", "hooks": [handler]})
    if original is not None and data == json.loads(original.decode("utf-8-sig")):
        return original, found
    return (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode(), found


def read(path):
    try:
        return path.read_bytes()
    except FileNotFoundError:
        return None


def replace(path, original, data):
    # Publish only complete files. Preserve the existing registry's permissions.
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temp = Path(stream.name)
    try:
        temp.write_bytes(data)
        if os.name != "nt":
            temp.chmod(stat.S_IMODE(path.stat().st_mode) if original is not None else 0o644)
        if read(path) != original:
            raise ValueError(f"{path} changed during setup; retry the install")
        if os.name == "nt" and original is not None:
            kernel = ctypes.WinDLL("kernel32", use_last_error=True)
            if not kernel.ReplaceFileW(str(path), str(temp), None, 0, None, None):
                raise ctypes.WinError(ctypes.get_last_error())
        else:
            os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def install(root, python, dry, scratch):
    target, registry = root / SCRIPT_NAME, root / "hooks.json"
    if target.is_symlink() or registry.is_symlink():
        raise ValueError(f"managed hook files must be regular files under {root}")
    if not scratch:
        if os.name == "nt":
            windows_setup("Check", python)
        else:
            for path in (python, target, registry):
                check_posix_path(path)
    script = SOURCE.read_bytes()
    previous_script, original = read(target), read(registry)
    updated, registered = merged_registry(original, registration(python, target))
    if previous_script is not None and previous_script != script and not registered:
        raise ValueError(f"existing file is not the registered scaffold hook: {target}")
    if previous_script == script and updated == original:
        print(f"Managed staging hook already installed: {registry}")
        return
    if dry:
        print(f"Would install the managed staging hook: {registry}")
        return
    if not scratch and not elevated():
        if os.name == "nt":
            windows_setup("Elevate", python)
        else:
            subprocess.run(["/usr/bin/sudo", str(python), "-I", "-S", str(Path(__file__).resolve())],
                           check=True)  # noqa: S603 - elevate the machine-only installer
        return
    if not scratch and os.name == "nt":
        windows_setup("Prepare", python)
    else:
        root.mkdir(parents=True, exist_ok=True)
    if previous_script != script:
        replace(target, previous_script, script)
    if original != updated:
        replace(registry, original, updated)
    print(f"Installed managed staging hook: {registry}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scratch-home", type=Path)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    python = Path(sys.executable).resolve()
    root = system_dir()
    if args.scratch_home:
        root = args.scratch_home.resolve() / ".scaffold/system-codex"
    elif os.name != "nt" and Path("/usr/bin/python3").exists():
        python = Path("/usr/bin/python3")
    try:
        install(root, python, args.dry_run, bool(args.scratch_home))
    except (OSError, TypeError, KeyError, AttributeError, ValueError, subprocess.CalledProcessError) as exc:
        sys.exit(f"Could not install the managed Codex staging hook: {exc}")


if __name__ == "__main__":
    main()
