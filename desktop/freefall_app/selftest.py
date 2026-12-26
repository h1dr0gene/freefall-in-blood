"""`Freefall --self-test FOLDER` checks the real thing on this computer, in a window of its own:
typing, keys, clicks, screenshots, the Esc key, and a whole session with the pretend model
(tools/fake_model.py, at FREEFALL_TEST_MODEL). It writes `report.txt` and pictures to FOLDER, and
exits with 1 when something failed. The same as mac/Sources/FreefallApp/SelfTest.swift."""

import json
import os
import sys
import threading
import time
import tkinter as tk
import traceback
from pathlib import Path

from PIL import Image, ImageGrab

from . import brain, picture
from .app import App, system
from .poster import Poster
from .runner import Runner, Task
from .settings import Settings

TYPED = "Bonjour é 漢 👍🏽 <a@b.c> {1}\nligne 2"
HOLDS = {"a key": {"kind": "key_down", "key": "shift", "code": 56}, "the mouse": {"kind": "mouse_down", "x": 5, "y": 5, "button": "left", "clicks": 1}}


def pretend_brain(what: str) -> None:
    """A brain that says one thing: ask/WHAT, then how it ends."""
    event, end = what.split("/")

    def say(**m):
        sys.stdout.buffer.write(json.dumps(m).encode() + b"\n")
        sys.stdout.buffer.flush()

    sys.stdin.buffer.readline()
    events = [HOLDS.get(event, {"kind": "unicode", "text": "A"})]
    say(type="act", outcome="run" if event in HOLDS else "score", line="test", verb="x", events=events)
    if end != "waits":
        sys.stdin.buffer.readline()
    if end == "fails":
        say(type="end", how="error", text="test")
    if end != "leaves":
        sys.stdin.buffer.read()


class Notebook:
    """A device that only writes down what it is told."""

    def __init__(self):
        self.lines: list = []

    def __getattr__(self, name):
        return lambda *a: None if name in ("move",) else self.lines.append((name, *a))

    def stroke(self, name):
        return [name]


class SelfTest:
    def __init__(self, folder: Path):
        self.folder, self.report, self.failed = folder, [], False
        self.app = App(Settings(folder / "no-settings.json"))
        self.app.keeps_window = True

    def note(self, line: str) -> None:
        self.report.append(line)
        if sys.stdout:
            print(line.encode("ascii", "backslashreplace").decode(), flush=True)

    def check(self, what: str, ok: bool, detail="") -> None:
        self.failed |= not ok
        self.note(f"{'ok' if ok else 'FAILED'}: {what}" + (f" ({detail})" if detail != "" else ""))

    def pause(self, seconds: float) -> None:
        """Let the windows work meanwhile."""
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self.app.root.update()
            time.sleep(0.005)

    def until(self, ready, seconds: float = 20) -> bool:
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            if ready():
                return True
            self.pause(0.02)
        return False

    def grab(self, name: str, window=None) -> None:
        image = ImageGrab.grab() if sys.platform == "win32" else ImageGrab.grab(xdisplay=os.environ["DISPLAY"])
        if window:
            x, y = window.winfo_rootx(), window.winfo_rooty()
            image = image.crop((x, y, x + window.winfo_width(), y + window.winfo_height()))
        image.convert("RGB").save(self.folder / f"{name}.png")

    # Nothing stays down, and stop means stop

    def rehearsal(self, what: str):
        me = [sys.executable] if getattr(sys, "frozen", False) else [sys.executable, str(Path(__file__).resolve().parents[1] / "main.py")]
        book = Notebook()
        return Runner(self.app.jobs.put, Poster(book), None, [*me, "--pretend-brain", what]), book

    def stops(self) -> None:
        task = lambda: Task(text="test", provider="none")
        runner, book = self.rehearsal("text/waits")
        runner.start(task())
        asked = self.until(lambda: runner.phase == "asking")
        runner.answer(True)
        self.pause(0.03)
        runner.stop()
        runner.start(task())
        self.until(lambda: runner.phase == "asking")
        self.pause(0.5)
        self.check("a stopped task posts nothing after a quick restart", asked and not book.lines, book.lines)
        runner.answer(True)
        self.pause(0.5)
        self.check("the next task still works", book.lines == [("type", "A")], book.lines)
        runner.stop()
        for what in HOLDS:
            for how in ("leaves", "fails"):
                runner, book = self.rehearsal(f"{what}/{how}")
                runner.start(task())
                self.until(lambda: runner.phase == "ended")
                self.pause(0.2)
                self.check(f"{what} is released when the brain {how}", [line[-1] for line in book.lines] == [True, False], book.lines)
            runner, book = self.rehearsal(f"{what}/waits")
            runner.start(task())
            self.until(lambda: book.lines)
            runner.shut_down()
            self.check(f"{what} is released before the app quits", [line[-1] for line in book.lines] == [True, False], book.lines)

    def secrets(self) -> None:
        image = Image.new("RGB", (100, 100), "white")
        picture.black_out(image, [(True, True, (0, 0, 60, 60)), (False, True, (0, 0, 30, 30)), (False, False, (30, 30, 60, 60))], (0, 0))
        got = [image.getpixel(p) for p in ((10, 10), (45, 45), (80, 80))]
        self.check("a password manager is painted black, where it shows", got == [(255,) * 3, (0,) * 3, (255,) * 3], got)

    # Pictures of the app

    def pictures(self) -> None:
        app, r = self.app, self.app.runner
        app.front()
        app.root.geometry("+40+40")
        act = {"type": "act", "outcome": "score", "line": "click 412 230", "events": [{"kind": "mouse_down", "x": 900, "y": 420}]}
        danger = {"type": "act", "outcome": "ask", "line": "press alt+f4", "reason": "quits or closes: alt+f4"}
        self.pause(0.7)
        self.grab("app-task", app.root)
        app.tabs.select(app.setup)
        self.pause(0.5)
        self.grab("app-settings", app.root)
        app.tabs.select(app.automations)
        self.pause(0.5)
        app.automations.show([{"slug": "a", "name": "Ouvrir mes notes", "kind": "code", "folder": ""}, {"slug": "b", "name": "Trier les factures du mois", "kind": "agent", "folder": ""}])
        self.pause(0.3)
        self.grab("app-automations", app.root)
        app.tabs.select(app.task)
        r.log = [("done", "press win"), ("done", 'type "notes"')]
        r.task = Task(text="Ouvrir mes notes")
        r._show("ended", {"type": "end", "how": "done", "text": "", "can_save": True, "can_code": True, "suggest": "code"})
        self.pause(0.5)
        self.grab("app-automate", app.root)
        app.root.withdraw()
        for name, m in (("panel-click", act), ("panel-danger", danger)):
            r._show("asking", m)
            self.pause(0.5)
            hidden = not app.panel.stays_in_pictures
            if hidden:
                system.user32.SetWindowDisplayAffinity(system._hwnd(app.panel), 0)
                self.pause(0.2)
            self.grab(name)
            if hidden:
                system.dress_panel(app.panel)
        r.log = []
        r._show("idle")
        self.pause(0.3)

    # The real thing

    def everything(self) -> None:
        app = self.app
        self.stops()
        self.secrets()
        why = system.why_not()
        if why:
            return self.note(f"not allowed: {why}")
        self.pictures()

        # The place that the pretend model clicks must be in the text.
        jpeg, (left, top, wide, high) = system.shoot()
        (self.folder / "screen.jpg").write_bytes(jpeg)
        self.check("a screenshot", len(jpeg) > 3000, f"{len(jpeg)} bytes, {wide}x{high}")
        scale = max(1, max(wide, high) / picture.LONGEST_SIDE)
        click = (left + 100.5 * scale, top + 200.5 * scale)
        window = tk.Toplevel(app.root)
        window.title("Freefall self-test")
        window.geometry(f"520x300+{int(click[0]) - 60}+{int(click[1]) - 60}")
        window.attributes("-topmost", True)
        presses = []
        tk.Button(window, text="Count", command=lambda: presses.append(1)).pack(side="bottom", pady=12)
        text = tk.Text(window, font=("TkDefaultFont", 16))
        text.pack(fill="both", expand=True)
        button = window.pack_slaves()[0]
        escapes = []
        text.bind("<Escape>", lambda _: escapes.append(1))
        said = lambda: text.get("1.0", "end-1c")
        window.lift()
        self.pause(1)

        poster = app.runner.poster

        def post(*events) -> str:
            result = []

            def job():
                try:
                    for e in events:
                        poster.post(e)
                    result.append("")
                except Exception as e:
                    result.append(repr(e))

            threading.Thread(target=job).start()
            self.until(lambda: result)
            self.pause(0.5)
            return result[0] if result else "no answer"

        def click_at(x, y):
            return post({"kind": "mouse_move", "x": x, "y": y}, {"kind": "mouse_down", "x": x, "y": y, "button": "left"}, {"kind": "mouse_up", "x": x, "y": y, "button": "left"})

        problem = click_at(*click)
        self.check("a click brings the keyboard to the window", app.root.focus_displayof() == text, problem)
        problem = post({"kind": "unicode", "text": TYPED})
        self.check("typed text arrives", said() == TYPED, f"{problem}{said()!r}")
        problem = post(*({"kind": k, "key": key} for k, key in (("key_down", "control"), ("key_down", "/"), ("key_up", "/"), ("key_up", "control"), ("key_down", "delete"), ("key_up", "delete"))))
        self.check("a shortcut selects all, and a key erases it", said() == "", f"{problem}{said()!r}")
        problem = click_at(button.winfo_rootx() + 20, button.winfo_rooty() + 10)
        self.check("a click presses the button", presses == [1], f"{problem}{len(presses)}")
        click_at(*click)

        # Esc from the user stops, Esc from Freefall goes to the app.
        stopped = []
        watch = system.EscapeWatch(lambda: stopped.append(1))
        problem = post({"kind": "key_down", "key": "escape"}, {"kind": "key_up", "key": "escape"})
        self.pause(0.3)
        self.check("Esc from the model goes to the app, and does not stop", len(escapes) == 1 and not stopped, f"{problem}{len(escapes)} {len(stopped)}")
        self.press_escape_as_the_user()
        self.pause(0.5)
        self.check("Esc from the user stops", len(stopped) == 1, len(stopped))
        problem = post({"kind": "key_down", "key": "shift"})
        self.press_escape_as_the_user()
        self.pause(0.5)
        post({"kind": "key_up", "key": "shift"})
        self.check("also while the model holds a key", len(stopped) == 2, f"{problem}{len(stopped)}")
        watch.close()

        # A stop also ends one long scroll.
        halt = threading.Event()
        poster.device.stopped = halt.is_set
        threading.Timer(0.3, halt.set).start()
        began = time.monotonic()
        post({"kind": "scroll", "dx": 0, "dy": -60000})
        self.check("a long scroll ends when the task stops", time.monotonic() - began < 2, f"{time.monotonic() - began:.1f} s")
        poster.device.stopped = lambda: False

        # The panel, while events are posted, lets them through.
        app.runner._show("asking", {"type": "act", "outcome": "score", "line": "x", "events": []})
        self.pause(0.3)
        answers = []
        app.runner.answer = lambda *a, **k: answers.append(a)
        allow = app.panel.body.pack_slaves()[2].winfo_children()[0]
        at = (allow.winfo_rootx() + 10, allow.winfo_rooty() + 10)
        system.click_through(app.panel, True)
        self.pause(0.2)
        click_at(*at)
        through = list(answers)
        system.click_through(app.panel, False)
        self.pause(0.2)
        click_at(*click)
        focus = app.root.focus_displayof()
        click_at(*at)
        self.check("the model cannot press Allow", not through, through)
        self.check("the user can", answers == [(True,)], answers)
        self.check("the panel leaves the keyboard where it was", focus == text and focus == app.root.focus_displayof(), str(app.root.focus_displayof()))
        del app.runner.answer
        app.runner._show("idle")
        click_at(*click)

        model = os.environ.get("FREEFALL_TEST_MODEL")
        if not model:
            return self.note("no session: FREEFALL_TEST_MODEL is not set")
        r = app.runner
        r.start(Task(text="say hello", provider="vllm:friendly", base_url=model))
        asked = []
        end = time.monotonic() + 60
        while time.monotonic() < end and r.phase != "ended":
            self.pause(0.1)
            if r.phase == "asking":
                asked.append(r.message["line"])
                r.answer(True, always=True)
        ended = r.message
        self.check("a session with the pretend model ends well", r.phase == "ended" and ended.get("how") == "done", f"{ended.get('how')} {ended.get('text')}")
        self.check("the first click was asked", asked[:1] == ["click 100 200"], asked)
        self.check("what the model typed is in the window", said() == "bonjour", said())
        self.grab("after-session")
        self.check("the session can be automated", ended.get("can_save") is True)
        for kind in ("agent", "code"):
            if kind == "code":
                text.delete("1.0", "end")
                r.start(Task(text="say hello", provider="vllm:friendly", base_url=model, allow_routine=True))
                self.until(lambda: r.phase == "ended", 60)
            r.save(kind, f"Self test {kind} {os.getpid()}")
            self.until(lambda: r.phase in ("saved", "ended"), 30)
            if r.phase != "saved":
                self.check(f"an automation is saved ({kind})", False, r.message)
                continue
            a = r.message["automation"]
            self.check(f"an automation is saved ({kind})", Path(a["folder"], a["file"]).is_file(), a["slug"])
            self.check("it is listed", a in brain.automations())
            text.delete("1.0", "end")
            r.start(Task(automation=a["slug"], provider="vllm:friendly", base_url=model, allow_routine=True))
            self.until(lambda: r.phase == "ended", 60)
            self.check("it runs again without a question", r.message.get("how") == "done", r.message.get("text"))
            self.check("it types the same text", said() == "bonjour", said())
            for f in Path(a["folder"]).iterdir():
                f.unlink()
            Path(a["folder"]).rmdir()

    def press_escape_as_the_user(self) -> None:
        if sys.platform == "win32":
            system.user32.keybd_event(0x1B, 1, 0, 0)
            system.user32.keybd_event(0x1B, 1, 2, 0)
            return
        d = system.display.Display()
        code = d.keysym_to_keycode(system.ESCAPE)
        for kind in (system.X.KeyPress, system.X.KeyRelease):
            system.xtest.fake_input(d, kind, code)
        d.sync()
        d.close()


def run(folder: str) -> int:
    path = Path(folder)
    path.mkdir(parents=True, exist_ok=True)
    test = SelfTest(path)
    try:
        test.everything()
    except Exception:
        test.check("the self-test itself", False, traceback.format_exc())
    test.note("RESULT: failed" if test.failed else "RESULT: passed")
    (path / "report.txt").write_text("\n".join(test.report) + "\n", "utf-8")
    test.app.quit()
    return 1 if test.failed else 0
