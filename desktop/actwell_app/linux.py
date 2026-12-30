"""Linux with X11: screenshots, the mouse and the keyboard, and the Esc key."""

import os
import struct
import threading
import time

from PIL import ImageGrab
from Xlib import XK, X, display, error
from Xlib.ext import ge, randr, shape, xinput, xtest

from . import picture
from .poster import Refused
from .words import t

XK.load_keysym_group("xf86")
XK.load_keysym_group("xkb")

KEYS = {
    "return": "Return", "tab": "Tab", "space": "space", "delete": "BackSpace", "escape": "Escape", "forwarddelete": "Delete",
    "home": "Home", "end": "End", "pageup": "Page_Up", "pagedown": "Page_Down", "left": "Left", "right": "Right", "up": "Up",
    "down": "Down", "help": "Help", "capslock": "Caps_Lock", "volumeup": "XF86_AudioRaiseVolume", "volumedown": "XF86_AudioLowerVolume",
    "mute": "XF86_AudioMute", "cmd": "Super_L", "rightcmd": "Super_R", "shift": "Shift_L", "rightshift": "Shift_R", "control": "Control_L",
    "rightcontrol": "Control_R", "option": "Alt_L", "rightoption": "Alt_R", **{f"f{n}": f"F{n}" for n in range(1, 13)},
}
ESCAPE, SHIFT, ALTGR = 0xFF1B, 0xFFE1, 0xFE03


def _keysym(c: str) -> int:
    if c == "\n":
        return 0xFF0D
    if c == "\t":
        return 0xFF09
    n = ord(c)
    return n if 0x20 <= n <= 0x7E or 0xA0 <= n <= 0xFF else 0x01000000 + n


# One watch at a time, shared with the device: Actwell's own Esc must reach the app.
_watch = None


class Device:
    def __init__(self):
        self.d = display.Display()
        # Whether the task was stopped: long texts and scrolls ask before each step.
        self.stopped = lambda: False

    def _fake(self, kind: int, detail: int = 0, **more) -> None:
        xtest.fake_input(self.d, kind, detail, **more)
        self.d.sync()

    def move(self, place) -> None:
        self._fake(X.MotionNotify, x=int(place[0]), y=int(place[1]))

    def press(self, button: str, down: bool) -> None:
        self._fake(X.ButtonPress if down else X.ButtonRelease, {"left": 1, "middle": 2, "right": 3}[button])

    def scroll(self, dx: int, dy: int) -> None:
        # A notch of the wheel is three lines.
        for lines, back, on in ((dy, 5, 4), (dx, 7, 6)):
            for _ in range(max(1, round(abs(lines) / 3)) if lines else 0):
                if self.stopped():
                    return
                for kind in (X.ButtonPress, X.ButtonRelease):
                    self._fake(kind, back if lines < 0 else on)

    def _map(self) -> tuple:
        low, high = self.d.display.info.min_keycode, self.d.display.info.max_keycode
        return low, [list(row) for row in self.d.get_keyboard_mapping(low, high - low + 1)]

    def _find(self, rows, low: int, keysym: int):
        """The key codes that give `keysym`, in order: Shift or AltGr first when it needs them."""
        # Columns: alone, Shift, two of the second group, AltGr, AltGr and Shift.
        for column, helpers in ((0, []), (1, [SHIFT]), (4, [ALTGR]), (5, [SHIFT, ALTGR])):
            for i, row in enumerate(rows):
                if column < len(row) and row[column] == keysym:
                    codes = [next((low + j for j, r in enumerate(rows) if h in r), 0) for h in helpers]
                    if all(codes):
                        return codes + [low + i]
        return None

    def stroke(self, name: str) -> list:
        keysym = XK.string_to_keysym(KEYS[name]) if name in KEYS else _keysym(name) if len(name) == 1 else 0
        low, rows = self._map()
        found = self._find(rows, low, keysym) if keysym else None
        if not found:
            raise Refused(t(f"this keyboard has no key {name}", f"ce clavier n'a pas de touche {name}"))
        return found

    def key(self, stroke: list, down: bool) -> None:
        escape = _watch is not None and stroke[-1] == _watch.code
        if escape and down:
            _watch.pause()
        for code in stroke if down else reversed(stroke):
            self._fake(X.KeyPress if down else X.KeyRelease, code)
        if escape and not down:
            time.sleep(0.05)
            _watch.resume()

    def type(self, text: str) -> None:
        text = text.replace("\r\n", "\n")
        low, rows = self._map()
        caps = bool(self.d.screen().root.query_pointer().mask & X.LockMask)
        free = [low + i for i, row in enumerate(rows) if not any(row)][-8:]
        if caps:
            self._tap([self.stroke("capslock")[-1]])
        try:
            while text and not self.stopped():
                # As much as the keyboard and the free key codes can write.
                extra: dict = {}
                end = 0
                for c in text:
                    if c not in extra and not self._find(rows, low, _keysym(c)):
                        if len(extra) == len(free):
                            break
                        extra[c] = free[len(extra)]
                    end += 1
                if end == 0:
                    raise Refused(t("this keyboard cannot write this text", "ce clavier ne peut pas écrire ce texte"))
                for c, code in extra.items():
                    self.d.change_keyboard_mapping(code, [[_keysym(c)] * len(rows[0])])
                self.d.sync()
                if extra:
                    time.sleep(0.2)  # Apps read the new keys.
                for c in text[:end]:
                    if self.stopped():
                        break
                    self._tap([extra[c]] if c in extra else self._find(rows, low, _keysym(c)))
                if extra:
                    time.sleep(0.3)  # They look a key up when they handle it, so not before.
                    for code in extra.values():
                        self.d.change_keyboard_mapping(code, [[0] * len(rows[0])])
                    self.d.sync()
                text = text[end:]
        finally:
            if caps:
                self._tap([self.stroke("capslock")[-1]])

    def _tap(self, stroke: list) -> None:
        for code in stroke:
            self._fake(X.KeyPress, code)
        for code in reversed(stroke):
            self._fake(X.KeyRelease, code)
        time.sleep(0.004)


def _main_screen(d) -> tuple:
    root = d.screen().root
    try:
        monitors = randr.get_monitors(root).monitors
        m = next((m for m in monitors if m.primary), monitors[0])
        return m.x, m.y, m.width_in_pixels, m.height_in_pixels
    except Exception:  # Without RandR, the whole desktop.
        size = root.get_geometry()
        return 0, 0, size.width, size.height


def _windows(d) -> list:
    """Every window of the window manager, from the lowest to the highest."""
    root = d.screen().root
    known = root.get_full_property(d.intern_atom("_NET_CLIENT_LIST_STACKING"), X.AnyPropertyType)
    found = []
    for id in known.value if known else [c.id for c in root.query_tree().children]:
        window = d.create_resource_object("window", id)
        try:
            if window.get_attributes().map_state != X.IsViewable:
                continue
            size, at = window.get_geometry(), window.translate_coords(root, 0, 0)
            names = " ".join(window.get_wm_class() or ())
            # translate_coords gives where the root's corner is, seen from the window.
            left, top = -at.x, -at.y
            # A window above may be translucent in ways that X11 does not tell, so none hides a secret.
            found.append((picture.is_password_manager(names), False, (left, top, left + size.width, top + size.height)))
        except error.XError:
            continue
    return found


def shoot():
    """The main screen as a JPEG, and its place on the desktop."""
    d = display.Display()
    try:
        x, y, wide, high = _main_screen(d)
        image = ImageGrab.grab(xdisplay=os.environ.get("DISPLAY", "")).crop((x, y, x + wide, y + high))
        picture.black_out(image, _windows(d), (x, y))
    finally:
        d.close()
    return picture.to_jpeg(image), (x, y, wide, high)


def right_edge() -> int:
    """Of the main screen."""
    d = display.Display()
    try:
        x, _, wide, _ = _main_screen(d)
        return x + wide
    finally:
        d.close()


def dress_panel(window) -> bool:
    """False: X11 has no window that screenshots leave out, so the panel hides for them."""
    return False


def click_through(window, on: bool) -> None:
    window.update_idletasks()
    d = display.Display()
    try:
        # Tk puts the panel in a window of its own, which it does not tell: every window up to the
        # root must let the click through, or the outer one swallows it.
        target, all = d.create_resource_object("window", window.winfo_id()), []
        while target and target != d.screen().root:
            all.append(target)
            target = target.query_tree().parent
        for target in all:
            if on:
                target.shape_rectangles(shape.SO.Set, shape.SK.Input, X.Unsorted, 0, 0, [])
            else:
                target.shape_mask(shape.SO.Set, shape.SK.Input, 0, 0, X.NONE)
        d.sync()
    finally:
        d.close()


class EscapeWatch:
    """Calls `pressed` when the user, not Actwell, presses Esc, whatever other keys are down."""

    def __init__(self, pressed):
        global _watch
        self.d = display.Display()
        self.code = self.d.keysym_to_keycode(ESCAPE)
        self.lock = threading.Lock()
        self.open, self.paused = True, False
        # Raw events tell of every key, also while a menu has the keyboard (from version 2.1).
        xinput.XIQueryVersion(display=self.d.display, opcode=self.d.display.get_extension_major(xinput.extname), major_version=2, minor_version=2)
        self.d.screen().root.xinput_select_events([(xinput.AllMasterDevices, xinput.RawKeyPressMask)])
        self.d.sync()

        def listen():
            while True:
                with self.lock:
                    if not self.open:
                        return
                    hit = self._drain() and not self.paused
                if hit:
                    pressed()
                time.sleep(0.03)

        threading.Thread(target=listen, daemon=True).start()
        _watch = self

    def _drain(self) -> bool:
        """Read what came, and tell whether Esc was in it."""
        events = [self.d.next_event() for _ in range(self.d.pending_events())]
        # The library leaves raw events as bytes: the device, the time, then the key code.
        return any(e.type == ge.GenericEventCode and e.evtype == xinput.RawKeyPress and struct.unpack_from("=HII", e.data)[2] == self.code for e in events)

    def resume(self) -> None:
        with self.lock:
            if self.open:
                self.d.sync()
                self._drain()  # Actwell's own.
                self.paused = False

    def pause(self) -> None:
        with self.lock:
            self.paused = True

    def close(self) -> None:
        global _watch
        _watch = None
        with self.lock:
            self.open = False
            self.d.close()


def why_not() -> str:
    """Why Actwell cannot work here, or ""."""
    if os.environ.get("XDG_SESSION_TYPE") == "wayland":
        return t("This session uses Wayland, where an app may not move the mouse. Sign out, and choose a session with “Xorg” or “X11” at the sign-in screen (the gear). If there is no such choice, Actwell cannot work on this desktop: this is the case of Ubuntu 25.10 and later.",
                 "Cette session utilise Wayland, où une app n'a pas le droit de bouger la souris. Ferme la session et choisis une session « Xorg » ou « X11 » à l'écran de connexion (la roue dentée). Si ce choix n'existe pas, Actwell ne peut pas marcher sur ce bureau : c'est le cas d'Ubuntu 25.10 et des versions suivantes.")
    return ""
