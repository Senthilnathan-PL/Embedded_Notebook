"""
Console logger and automatic terminal window management for Embedded Notebook.

Mirrors stdout/stderr to a session log file under `.embedded/logs/` and, when
the application is launched without an attached terminal (e.g., from a desktop
launcher or GUI), opens a terminal window streaming the live log.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path


class _TeeStream:
    """Write-through stream that mirrors output to the original stream and a log file."""

    def __init__(self, original, log_file):
        self._original = original
        self._log_file = log_file

    def write(self, data):
        if self._original is not None:
            try:
                self._original.write(data)
            except Exception:
                pass
        if self._log_file is not None and not self._log_file.closed:
            try:
                self._log_file.write(data)
                self._log_file.flush()
            except Exception:
                pass
        return len(data)

    def flush(self):
        if self._original is not None:
            try:
                self._original.flush()
            except Exception:
                pass
        if self._log_file is not None and not self._log_file.closed:
            try:
                self._log_file.flush()
            except Exception:
                pass

    def isatty(self):
        if self._original is not None and hasattr(self._original, "isatty"):
            return self._original.isatty()
        return False

    def fileno(self):
        if self._original is not None and hasattr(self._original, "fileno"):
            return self._original.fileno()
        raise OSError("Stream has no file descriptor")

    def __getattr__(self, name):
        return getattr(self._original, name)


class ConsoleSession:
    """Manages the active log file, stream teeing, and optional terminal process."""

    def __init__(self, log_path: Path, orig_stdout, orig_stderr, log_file, proc=None):
        self.log_path = log_path
        self._orig_stdout = orig_stdout
        self._orig_stderr = orig_stderr
        self._log_file = log_file
        self._proc = proc
        self._closed = False

    def close(self):
        if self._closed:
            return
        self._closed = True
        try:
            sys.stdout.flush()
            sys.stderr.flush()
        except Exception:
            pass
        sys.stdout = self._orig_stdout
        sys.stderr = self._orig_stderr
        if self._log_file is not None and not self._log_file.closed:
            try:
                self._log_file.close()
            except Exception:
                pass
        if self._proc is not None and self._proc.poll() is None:
            try:
                self._proc.terminate()
            except Exception:
                pass


def log_event(category: str, message: str):
    """Print a timestamped usage or execution event to the console log."""
    ts = time.strftime("%H:%M:%S")
    print(f"[{ts}] [{category}] {message}", flush=True)


def has_terminal() -> bool:
    """Return True if stdout or stderr is attached to an interactive terminal."""
    for stream in (sys.stdout, sys.stderr):
        if stream is not None and hasattr(stream, "isatty"):
            try:
                if stream.isatty():
                    return True
            except Exception:
                pass
    return False


def should_open_terminal(argv=None) -> bool:
    """Decide whether a new terminal window should be spawned for console logs."""
    if has_terminal():
        return False
    args = argv if argv is not None else sys.argv[1:]
    if "--no-terminal" in args:
        return False
    if os.environ.get("EMBEDDED_NOTEBOOK_NO_TERMINAL") == "1":
        return False
    if os.environ.get("PYTEST_CURRENT_TEST"):
        return False
    if os.environ.get("QT_QPA_PLATFORM") == "offscreen":
        return False
    if sys.platform.startswith("linux") and not (
        os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")
    ):
        return False
    return True


def _linux_terminal_command(log_path: Path, pid: int) -> list[str] | None:
    """Build a command list to open an available Linux terminal tailing log_path."""
    tail_cmd = ["tail", f"--pid={pid}", "-n", "+1", "-f", str(log_path)]
    candidates = [
        ("x-terminal-emulator", ["-T", "Embedded Notebook - Console Logger", "-e", *tail_cmd]),
        ("gnome-terminal", ["--title=Embedded Notebook - Console Logger", "--", *tail_cmd]),
        ("konsole", ["-p", "tabtitle=Embedded Notebook - Console Logger", "-e", *tail_cmd]),
        ("xfce4-terminal", ["--title=Embedded Notebook - Console Logger", "-e",
                            f"tail --pid={pid} -n +1 -f '{log_path}'"]),
        ("mate-terminal", ["--title=Embedded Notebook - Console Logger", "-e",
                           f"tail --pid={pid} -n +1 -f '{log_path}'"]),
        ("lxterminal", ["--title=Embedded Notebook - Console Logger", "-e",
                        f"tail --pid={pid} -n +1 -f '{log_path}'"]),
        ("alacritty", ["-t", "Embedded Notebook - Console Logger", "-e", *tail_cmd]),
        ("kitty", ["--title", "Embedded Notebook - Console Logger", *tail_cmd]),
        ("wezterm", ["start", "--", *tail_cmd]),
        ("xterm", ["-T", "Embedded Notebook - Console Logger", "-e", *tail_cmd]),
    ]
    for binary, args in candidates:
        exe = shutil.which(binary)
        if exe:
            return [exe, *args]
    return None


def open_log_terminal(log_path: Path) -> subprocess.Popen | None:
    """Spawn a detached terminal window tailing `log_path`."""
    try:
        if sys.platform == "win32":
            flags = getattr(subprocess, "CREATE_NEW_CONSOLE", 0)
            escaped = str(log_path).replace("'", "''")
            ps_cmd = (
                "$Host.UI.RawUI.WindowTitle = 'Embedded Notebook - Console Logger'; "
                f"Get-Content -Path '{escaped}' -Wait -Tail 50"
            )
            return subprocess.Popen(
                ["powershell", "-NoProfile", "-Command", ps_cmd],
                creationflags=flags,
            )
        if sys.platform == "darwin":
            escaped = str(log_path).replace('"', '\\"')
            script = f'tell application "Terminal" to do script "tail -n +1 -f \\"{escaped}\\""'
            return subprocess.Popen(["osascript", "-e", script])
        cmd = _linux_terminal_command(log_path, os.getpid())
        if cmd:
            return subprocess.Popen(
                cmd,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
    except Exception:
        return None
    return None


def setup_console_logger(app_root: Path | None = None, argv=None) -> ConsoleSession:
    """Initialize session log file, tee stdout/stderr, and open a terminal if needed."""
    root = Path(app_root) if app_root is not None else Path(__file__).resolve().parent.parent
    log_dir = root / ".embedded" / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / "session.log"

    orig_stdout = sys.stdout
    orig_stderr = sys.stderr
    log_file = open(log_path, "w", encoding="utf-8", buffering=1)

    sys.stdout = _TeeStream(orig_stdout, log_file)
    sys.stderr = _TeeStream(orig_stderr, log_file)

    print("=" * 60, flush=True)
    print("  Embedded Notebook - Console Logger", flush=True)
    print(f"  Session started: {time.strftime('%Y-%m-%d %H:%M:%S')}", flush=True)
    print(f"  Log file: {log_path}", flush=True)
    print("  Live usage and execution stream active.", flush=True)
    print("=" * 60, flush=True)

    proc = open_log_terminal(log_path) if should_open_terminal(argv) else None
    return ConsoleSession(log_path, orig_stdout, orig_stderr, log_file, proc=proc)
