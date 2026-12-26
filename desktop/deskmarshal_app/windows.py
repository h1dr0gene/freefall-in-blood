"""Windows: screenshots, the mouse and the keyboard, and the Esc key."""

import ctypes
import threading
from ctypes import wintypes as w

from PIL import ImageGrab

from . import picture
from .poster import Refused
from .words import t

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
dwmapi = ctypes.WinDLL("dwmapi")
# Coordinates are real pixels, on every screen.
user32.SetProcessDpiAwarenessContext.argtypes = [ctypes.c_void_p]
user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))

# Marks the events that Deskmarshal posts, so that Esc from the model is not Esc from the user.
MARK = 0x46524545

KEYS = {
    "return": 0x0D, "tab": 0x09, "space": 0x20, "delete": 0x08, "escape": 0x1B, "forwarddelete": 0x2E, "home": 0x24, "end": 0x23,
    "pageup": 0x21, "pagedown": 0x22, "left": 0x25, "up": 0x26, "right": 0x27, "down": 0x28, "help": 0x2F, "capslock": 0x14,
    "volumeup": 0xAF, "volumedown": 0xAE, "mute": 0xAD, "cmd": 0x5B, "rightcmd": 0x5C, "shift": 0xA0, "rightshift": 0xA1,
    "control": 0xA2, "rightcontrol": 0xA3, "option": 0xA4, "rightoption": 0xA5, **{f"f{n}": 0x6F + n for n in range(1, 13)},
}
# These need the "extended" bit: without it, some apps read the number pad.
EXTENDED = {0x2E, 0x24, 0x23, 0x21, 0x22, 0x25, 0x26, 0x27, 0x28, 0x5B, 0x5C, 0xA3, 0xA5, 0xAD, 0xAE, 0xAF}


class MouseInput(ctypes.Structure):
    _fields_ = [("dx", w.LONG), ("dy", w.LONG), ("data", w.DWORD), ("flags", w.DWORD), ("time", w.DWORD), ("extra", ctypes.c_size_t)]


class KeyInput(ctypes.Structure):
    _fields_ = [("vk", w.WORD), ("scan", w.WORD), ("flags", w.DWORD), ("time", w.DWORD), ("extra", ctypes.c_size_t)]


class Either(ctypes.Union):
    _fields_ = [("mouse", MouseInput), ("key", KeyInput)]


class Input(ctypes.Structure):
    _fields_ = [("type", w.DWORD), ("u", Either)]


class HookKey(ctypes.Structure):
    _fields_ = [("vk", w.DWORD), ("scan", w.DWORD), ("flags", w.DWORD), ("time", w.DWORD), ("extra", ctypes.c_size_t)]


user32.SendInput.argtypes = [w.UINT, ctypes.POINTER(Input), ctypes.c_int]
user32.VkKeyScanExW.argtypes = [w.WCHAR, w.HKL]
user32.VkKeyScanExW.restype = ctypes.c_short
user32.GetKeyboardLayout.restype = w.HKL
user32.GetForegroundWindow.restype = w.HWND
user32.GetWindowThreadProcessId.argtypes = [w.HWND, ctypes.POINTER(w.DWORD)]
user32.GetAncestor.argtypes = [w.HWND, w.UINT]
user32.GetAncestor.restype = w.HWND
user32.GetWindowLongW.argtypes = [w.HWND, ctypes.c_int]
user32.SetWindowLongW.argtypes = [w.HWND, ctypes.c_int, w.LONG]
user32.SetWindowDisplayAffinity.argtypes = [w.HWND, w.DWORD]
user32.SetLayeredWindowAttributes.argtypes = [w.HWND, w.DWORD, ctypes.c_ubyte, w.DWORD]
user32.IsWindowVisible.argtypes = [w.HWND]
user32.GetWindowRect.argtypes = [w.HWND, ctypes.POINTER(w.RECT)]
kernel32.OpenProcess.restype = w.HANDLE
kernel32.QueryFullProcessImageNameW.argtypes = [w.HANDLE, w.DWORD, w.LPWSTR, ctypes.POINTER(w.DWORD)]
kernel32.CloseHandle.argtypes = [w.HANDLE]
WindowProc = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, w.HWND, w.UINT, w.WPARAM, w.LPARAM)
user32.SetWindowLongPtrW.argtypes = [w.HWND, ctypes.c_int, ctypes.c_void_p]
user32.SetWindowLongPtrW.restype = ctypes.c_void_p
user32.GetWindowLongPtrW.argtypes = [w.HWND, ctypes.c_int]
user32.GetWindowLongPtrW.restype = ctypes.c_void_p
user32.CallWindowProcW.argtypes = [ctypes.c_void_p, w.HWND, w.UINT, w.WPARAM, w.LPARAM]
user32.CallWindowProcW.restype = ctypes.c_ssize_t
dwmapi.DwmGetWindowAttribute.argtypes = [w.HWND, w.DWORD, ctypes.c_void_p, w.DWORD]


class Device:
    stopped = staticmethod(lambda: False)  # Whether the task was stopped: a long text asks before each letter.

    def _send(self, *inputs) -> None:
        many = (Input * len(inputs))(*inputs)
        if user32.SendInput(len(inputs), many, ctypes.sizeof(Input)) != len(inputs):
            raise Refused(t("Windows refused the event: an administrator window or the lock screen is in front", "Windows a refusé le geste : une fenêtre administrateur ou l'écran de verrouillage est devant"))

    def _mouse(self, flags: int, dx: int = 0, dy: int = 0, data: int = 0) -> None:
        self._send(Input(0, Either(mouse=MouseInput(dx, dy, data & 0xFFFFFFFF, flags, 0, MARK))))

    def move(self, place) -> None:
        left, top, wide, high = (user32.GetSystemMetrics(n) for n in (76, 77, 78, 79))  # All the screens.
        # MOVE, ABSOLUTE, VIRTUALDESK: a place is a part of 65536 of the desktop. Half a pixel more
        # keeps the rounding inside the pixel.
        x, y = (int((int(p) - start + 0.5) * 65536 / size) for p, start, size in ((place[0], left, wide), (place[1], top, high)))
        self._mouse(0x1 | 0x8000 | 0x4000, x, y)

    def press(self, button: str, down: bool) -> None:
        if user32.GetSystemMetrics(23):  # The user swapped the buttons.
            button = {"left": "right", "right": "left"}.get(button, button)
        self._mouse({"left": (0x4, 0x2), "right": (0x10, 0x8), "middle": (0x40, 0x20)}[button][down])

    def scroll(self, dx: int, dy: int) -> None:
        # A line is 40 pixels, and a notch of the wheel (120) is three lines.
        if dy:
            self._mouse(0x800, data=dy * 40)
        if dx:
            self._mouse(0x1000, data=-dx * 40)

    def stroke(self, name: str):
        """The keys that make `name` on the user's keyboard, in order."""
        if name in KEYS:
            return [KEYS[name]]
        layout = user32.GetKeyboardLayout(user32.GetWindowThreadProcessId(user32.GetForegroundWindow(), None))
        found = user32.VkKeyScanExW(name[0], layout)
        if name == "fn" or len(name) != 1 or found == -1:
            raise Refused(t(f"this keyboard has no key {name}", f"ce clavier n'a pas de touche {name}"))
        shifts = found >> 8
        return [vk for bit, vk in ((1, 0xA0), (2, 0xA2), (4, 0xA4)) if shifts & bit] + [found & 0xFF]

    def key(self, stroke: list, down: bool) -> None:
        for vk in stroke if down else reversed(stroke):
            flags = (0 if down else 2) | (1 if vk in EXTENDED else 0)
            self._send(Input(1, Either(key=KeyInput(vk, user32.MapVirtualKeyW(vk, 0), flags, 0, MARK))))

    def type(self, text: str) -> None:
        for c in text.replace("\r\n", "\n"):
            if self.stopped():
                return
            if c in "\n\t":
                stroke = [KEYS["return" if c == "\n" else "tab"]]
                self.key(stroke, True)
                self.key(stroke, False)
                continue
            raw = c.encode("utf-16-le")
            units = [int.from_bytes(raw[i : i + 2], "little") for i in range(0, len(raw), 2)]
            self._send(*(Input(1, Either(key=KeyInput(0, u, 4 | up, 0, MARK))) for up in (0, 2) for u in units))


def _windows() -> list:
    """Every visible window, from the lowest to the highest."""
    found = []

    @ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
    def each(hwnd, _):
        cloaked, box, pid = w.DWORD(), w.RECT(), w.DWORD()
        dwmapi.DwmGetWindowAttribute(hwnd, 14, ctypes.byref(cloaked), 4)
        if not user32.IsWindowVisible(hwnd) or cloaked.value or not user32.GetWindowRect(hwnd, ctypes.byref(box)):
            return True
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        name, size = ctypes.create_unicode_buffer(1024), w.DWORD(1024)
        process = kernel32.OpenProcess(0x1000, False, pid.value)
        if process:
            kernel32.QueryFullProcessImageNameW(process, 0, name, ctypes.byref(size))
            kernel32.CloseHandle(process)
        opaque = not user32.GetWindowLongW(hwnd, -20) & (0x80000 | 0x20)  # Neither layered nor click-through.
        found.append((picture.is_password_manager(name.value.rsplit("\\", 1)[-1]), opaque, (box.left, box.top, box.right, box.bottom)))
        return True

    user32.EnumWindows(each, 0)
    return found[::-1]


def shoot():
    """The main screen as a JPEG, and its place on the desktop."""
    image = ImageGrab.grab()
    picture.black_out(image, _windows(), (0, 0))
    return picture.to_jpeg(image), (0, 0, image.width, image.height)


def right_edge() -> int:
    """Of the main screen."""
    return user32.GetSystemMetrics(0)


def _hwnd(window):
    window.update_idletasks()
    return user32.GetAncestor(window.winfo_id(), 2)


_kept: list = []  # Windows calls these for as long as their windows live.


def _never_activate(hwnd) -> None:
    """Tk activates a window that is clicked, whatever its style says."""
    before = None

    @WindowProc
    def answer(hwnd, message, wide, long):
        if message == 0x21:  # WM_MOUSEACTIVATE
            return 3  # MA_NOACTIVATE: the click counts, the keyboard stays where it is.
        return user32.CallWindowProcW(before, hwnd, message, wide, long)

    before = user32.GetWindowLongPtrW(hwnd, -4)
    _kept.append(answer)
    user32.SetWindowLongPtrW(hwnd, -4, ctypes.cast(answer, ctypes.c_void_p))


def dress_panel(window) -> bool:
    """Never take the keyboard, and stay out of screenshots. False when it must be hidden for them."""
    hwnd = _hwnd(window)
    user32.SetWindowLongW(hwnd, -20, user32.GetWindowLongW(hwnd, -20) | 0x08000000 | 0x80)  # NOACTIVATE, TOOLWINDOW
    user32.SetWindowLongW(hwnd, -20, user32.GetWindowLongW(hwnd, -20) | 0x80000)  # LAYERED, and opaque
    user32.SetLayeredWindowAttributes(hwnd, 0, 255, 2)
    if not getattr(window, "stays_inactive", False):
        window.stays_inactive = True
        _never_activate(hwnd)
    return bool(user32.SetWindowDisplayAffinity(hwnd, 0x11))  # EXCLUDEFROMCAPTURE


def click_through(window, on: bool) -> None:
    hwnd = _hwnd(window)
    style = user32.GetWindowLongW(hwnd, -20)
    user32.SetWindowLongW(hwnd, -20, style | 0x20 if on else style & ~0x20)


class EscapeWatch:
    """Calls `pressed` when the user, not Deskmarshal, presses Esc."""

    def __init__(self, pressed):
        self.thread_id = 0
        ready = threading.Event()
        kind = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_int, w.WPARAM, w.LPARAM)
        user32.CallNextHookEx.argtypes = [w.HHOOK, ctypes.c_int, w.WPARAM, w.LPARAM]
        user32.CallNextHookEx.restype = ctypes.c_ssize_t
        user32.SetWindowsHookExW.argtypes = [ctypes.c_int, kind, w.HINSTANCE, w.DWORD]
        user32.SetWindowsHookExW.restype = w.HHOOK

        @kind
        def hook(code, what, info):
            if code == 0 and what in (0x100, 0x104):  # Key down
                k = ctypes.cast(info, ctypes.POINTER(HookKey)).contents
                if k.vk == 0x1B and k.extra != MARK:
                    pressed()
            return user32.CallNextHookEx(None, code, what, info)

        def listen():
            self.thread_id = kernel32.GetCurrentThreadId()
            handle = user32.SetWindowsHookExW(13, hook, None, 0)
            ready.set()
            message = w.MSG()
            while user32.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
                pass
            user32.UnhookWindowsHookEx(ctypes.c_void_p(handle))

        threading.Thread(target=listen, daemon=True).start()
        ready.wait(2)

    def close(self) -> None:
        user32.PostThreadMessageW(self.thread_id, 0x12, 0, 0)  # WM_QUIT


def why_not() -> str:
    """Why Deskmarshal cannot work here, or ""."""
    return ""
