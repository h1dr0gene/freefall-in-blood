"""Text in French on a computer set to French, else in English."""

import locale
import os
import sys


def _is_french() -> bool:
    if sys.platform == "win32":
        import ctypes

        return ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF == 0x0C
    for name in ("LC_ALL", "LC_MESSAGES", "LANGUAGE", "LANG"):
        if os.environ.get(name):
            return os.environ[name].startswith("fr")
    return (locale.getlocale()[0] or "").startswith("fr")


FRENCH = _is_french()


def t(english: str, french: str) -> str:
    return french if FRENCH else english
