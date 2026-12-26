"""The Blood program, `deskmarshal session`, and what it says."""

import json
import os
import queue
import subprocess
import sys
import threading
from pathlib import Path

# What the brain gets of the environment, besides the key of the chosen provider.
KEPT = [
    "HOME", "USER", "LOGNAME", "SHELL", "LANG", "TMPDIR", "CODEX_HOME", "DESKMARSHAL_CODEX_BIN",
    "USERPROFILE", "USERNAME", "SYSTEMROOT", "SYSTEMDRIVE", "WINDIR", "COMSPEC", "TEMP", "TMP", "APPDATA", "LOCALAPPDATA", "PROGRAMFILES", "PROGRAMDATA",
]
HIDDEN = {"creationflags": 0x08000000} if sys.platform == "win32" else {}  # CREATE_NO_WINDOW


def program() -> str:
    if os.environ.get("DESKMARSHAL_BRAIN"):
        return os.environ["DESKMARSHAL_BRAIN"]
    here = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parents[1]
    return str(here / ("deskmarshal-brain.exe" if sys.platform == "win32" else "deskmarshal-brain"))


def environment(secrets: dict) -> dict:
    env = {k: v for k, v in os.environ.items() if k.upper() in KEPT}
    env["PATH"] = os.path.join(os.environ.get("SYSTEMROOT", r"C:\Windows"), "System32") if sys.platform == "win32" else "/usr/bin:/bin:/usr/sbin:/sbin"
    return {**env, **{k: v for k, v in secrets.items() if v}}


def automations() -> list:
    try:
        done = subprocess.run([program(), "automations", "--json"], env=environment({}), capture_output=True, timeout=20, stdin=subprocess.DEVNULL, **HIDDEN)
    except (OSError, subprocess.TimeoutExpired):
        return []
    return [json.loads(line) for line in done.stdout.decode("utf-8", "replace").splitlines() if line.startswith("{")]


class Brain:
    """A running session. `on_message` and `on_end` are called through `ui`, on the window's thread."""

    def __init__(self, argv: list, secrets: dict, ui, on_message, on_end):
        self.process = subprocess.Popen(argv, env=environment(secrets), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, **HIDDEN)
        self.outbox: queue.Queue = queue.Queue()

        def read():
            for line in self.process.stdout:
                try:
                    message = json.loads(line)
                except ValueError:
                    continue
                ui(lambda m=message: on_message(self, m))
            self.process.wait()
            ui(lambda: on_end(self))

        def write():
            try:
                while (message := self.outbox.get()) is not None:
                    self.process.stdin.write(json.dumps(message).encode() + b"\n")
                    self.process.stdin.flush()
                self.process.stdin.close()
            except OSError:
                pass  # The brain is gone: `read` says so.

        for job in (read, write):
            threading.Thread(target=job, daemon=True).start()

    def send(self, **message) -> None:
        self.outbox.put(message)

    def finish(self) -> None:
        """Nothing more to say: the brain ends by itself."""
        self.outbox.put(None)

    def kill(self) -> None:
        self.outbox.put(None)
        if self.process.poll() is None:
            self.process.kill()
