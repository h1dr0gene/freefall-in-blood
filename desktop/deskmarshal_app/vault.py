"""Where the keys are kept: the Credential Manager on Windows, a file that only this user can read on
Linux. The Mac app uses the keychain."""

import json
import os
import sys
from pathlib import Path


class Vault:
    def __init__(self, name: str = "Deskmarshal", file: Path = Path.home() / ".deskmarshal" / "keys.json"):
        self.name, self.file = name, file

    if sys.platform == "win32":

        def read(self, vendor: str) -> str:
            found = ctypes.POINTER(Credential)()
            if not advapi.CredReadW(f"{self.name}/{vendor}", GENERIC, 0, ctypes.byref(found)):
                return ""
            try:
                return ctypes.string_at(found.contents.blob, found.contents.size).decode("utf-8", "replace")
            finally:
                advapi.CredFree(found)

        def write(self, vendor: str, key: str) -> bool:
            """An empty key removes it."""
            target = f"{self.name}/{vendor}"
            if not key:
                advapi.CredDeleteW(target, GENERIC, 0)
                return True
            data = key.encode()
            kept = Credential(type=GENERIC, target=target, size=len(data), blob=ctypes.cast(ctypes.create_string_buffer(data), ctypes.c_void_p), persist=2, user=vendor)
            return bool(advapi.CredWriteW(ctypes.byref(kept), 0))

    else:

        def _all(self) -> dict:
            try:
                kept = json.loads(self.file.read_text("utf-8"))
                return kept if isinstance(kept, dict) else {}
            except (OSError, ValueError):
                return {}

        def read(self, vendor: str) -> str:
            return str(self._all().get(vendor, ""))

        def write(self, vendor: str, key: str) -> bool:
            """An empty key removes it."""
            kept = {k: v for k, v in {**self._all(), vendor: key}.items() if v}
            part = self.file.with_suffix(".part")
            try:
                self.file.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                part.unlink(missing_ok=True)
                with os.fdopen(os.open(part, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as f:
                    json.dump(kept, f)
                part.replace(self.file)
                return True
            except OSError:
                return False


if sys.platform == "win32":
    import ctypes
    from ctypes import wintypes

    GENERIC = 1

    class Credential(ctypes.Structure):
        _fields_ = [
            ("flags", wintypes.DWORD), ("type", wintypes.DWORD), ("target", wintypes.LPWSTR), ("comment", wintypes.LPWSTR), ("written", wintypes.FILETIME),
            ("size", wintypes.DWORD), ("blob", ctypes.c_void_p), ("persist", wintypes.DWORD), ("attributes_count", wintypes.DWORD), ("attributes", ctypes.c_void_p),
            ("alias", wintypes.LPWSTR), ("user", wintypes.LPWSTR),
        ]

    advapi = ctypes.WinDLL("advapi32")
    advapi.CredReadW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.POINTER(ctypes.POINTER(Credential))]
    advapi.CredWriteW.argtypes = [ctypes.POINTER(Credential), wintypes.DWORD]
    advapi.CredDeleteW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD]
    advapi.CredFree.argtypes = [ctypes.c_void_p]
    advapi.CredFree.restype = None
