"""`Actwell --self-test FOLDER` checks the real thing on this computer, in a window of its own:
typing, keys, clicks, screenshots, the Esc key, and a whole session with the pretend model
(tools/fake_model.py, at ACTWELL_TEST_MODEL). It writes `report.txt` and pictures to FOLDER, and
exits with 1 when something failed. The same as mac/Sources/ActwellApp/SelfTest.swift."""

import io
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import tkinter as tk
import traceback
from pathlib import Path

from PIL import Image, ImageGrab

from . import brain, picture, words
from .app import App, system
from .poster import Poster
from .runner import Runner, Task
from .settings import Settings
from .vault import Vault
from .views import EXAMPLES
from .words import t

TYPED = "Bonjour é 漢 👍🏽 <a@b.c> {1}\nligne 2"
HOLDS = {"a key": {"kind": "key_down", "key": "shift", "code": 56}, "the mouse": {"kind": "mouse_down", "x": 5, "y": 5, "button": "left", "clicks": 1}}


def pretend_brain(what: str) -> None:
    """A brain that says one thing: WHAT/HOW IT ENDS. `ask` must always ask the user, and `click` waits
    for a file that gives the place."""
    event, end = what.split("/", 1)

    def say(**m):
        sys.stdout.buffer.write(json.dumps(m).encode() + b"\n")
        sys.stdout.buffer.flush()

    sys.stdin.buffer.readline()
    if event == "click":
        say(type="thinking")
        while not os.path.exists(end):
            time.sleep(0.05)
        x, y = json.loads(Path(end).read_text("utf-8"))
        place = {"x": x, "y": y, "button": "left", "clicks": 1}
        say(type="act", outcome="score", line="click", verb="click", events=[{"kind": "mouse_move", "x": x, "y": y}, {"kind": "mouse_down", **place}, {"kind": "mouse_up", **place}])
        sys.stdin.buffer.readline()
        say(type="thinking")
        sys.stdin.buffer.read()
        return
    events = [HOLDS.get(event, {"kind": "unicode", "text": "A"})]
    say(type="act", outcome="run" if event in HOLDS else "ask" if event == "ask" else "score", line="test", verb="x", events=events)
    if end != "waits":
        sys.stdin.buffer.readline()
    if end == "fails":
        say(type="end", how="error", text="test")
    if end != "leaves":
        sys.stdin.buffer.read()


def pretend_vault(x: str, y: str) -> None:
    """A red window that calls itself a password manager: its class on Linux, its program on Windows."""
    if sys.platform == "win32":
        assert system.user32  # For the real pixels.
    root = tk.Tk(className="Bitwarden")
    root.geometry(f"200x150+{x}+{y}")
    root.configure(bg="#ff0000")
    root.attributes("-topmost", True)
    root.mainloop()


def myself() -> list:
    return [sys.executable] if getattr(sys, "frozen", False) else [sys.executable, str(Path(__file__).resolve().parents[1] / "main.py")]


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
        for old in ("settings.json", "keys.json"):
            (folder / old).unlink(missing_ok=True)
        self.app = App(Settings(folder / "settings.json", Vault("Actwell self-test", folder / "keys.json")))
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
        book = Notebook()
        return Runner(self.app.jobs.put, Poster(book), None, [*myself(), "--pretend-brain", what]), book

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

    def rules(self) -> None:
        """What a yes to everything covers."""
        text = {"text": "test", "provider": "none"}
        runner, book = self.rehearsal("ask/waits")
        runner.start(Task(**text, allow_routine=True))
        self.until(lambda: runner.phase == "asking" or book.lines)
        self.pause(0.3)
        self.check("on its own, a dangerous step still asks", runner.phase == "asking" and not book.lines, f"{runner.phase} {book.lines}")
        runner.stop()
        for what, expected in (("ask", False), ("text", True)):
            runner, book = self.rehearsal(f"{what}/waits")
            runner.start(Task(**text))
            self.until(lambda: runner.phase == "asking")
            runner.answer(True, always=True)
            self.pause(0.5)
            self.check(f"a yes for the whole task {'covers clicks and typing' if expected else 'never covers a dangerous step'}", runner.task.allow_routine is expected and len(book.lines) == 1, book.lines)
            runner.stop()

    def vault(self) -> None:
        """The whole way: a password manager is on the screen, and not in the screenshot."""
        me = myself()
        if sys.platform == "win32":
            if not getattr(sys, "frozen", False):
                return self.note("not checked: a real password manager window (only in the packed app)")
            me = [str(Path(sys.executable).with_name("Bitwarden.exe"))]
            shutil.copyfile(sys.executable, me[0])
        window = subprocess.Popen([*me, "--pretend-vault", "300", "300"])
        try:
            def color(image, scale=1.0):
                r, g, b = image.convert("RGB").getpixel((round(400 * scale), round(400 * scale)))
                return "red" if r > 200 and g < 60 and b < 60 else "black" if max(r, g, b) < 30 else f"{r},{g},{b}"

            def raw():
                return ImageGrab.grab() if sys.platform == "win32" else ImageGrab.grab(xdisplay=os.environ["DISPLAY"])

            self.until(lambda: color(raw()) == "red")
            before = color(raw())
            jpeg, (_, _, wide, high) = system.shoot()
            (self.folder / "vault.jpg").write_bytes(jpeg)
            image = Image.open(io.BytesIO(jpeg))
            after = color(image, image.width / wide)
            self.check("a password manager on the screen is black in the screenshot", (before, after) == ("red", "black"), f"{before}, then {after}")
            # Something see-through above it must not bring it back.
            veil = tk.Toplevel(self.app.root, bg="#ffffff")
            veil.overrideredirect(True)
            veil.geometry("260x210+270+270")
            veil.attributes("-topmost", True)
            veil.wait_visibility()
            veil.attributes("-alpha", 0.3)
            veil.lift()
            self.pause(0.5)
            jpeg, (_, _, wide, high) = system.shoot()
            veil.destroy()
            (self.folder / "vault-veiled.jpg").write_bytes(jpeg)
            image = Image.open(io.BytesIO(jpeg))
            self.check("also under a see-through window", color(image, image.width / wide) == "black", color(image, image.width / wide))
        finally:
            window.kill()
            window.wait()
            if sys.platform == "win32":
                self.until(lambda: not self._remove(me[0]), 5)
        self.pause(0.3)

    @staticmethod
    def _remove(path: str) -> bool:
        """Whether it is still there."""
        try:
            os.unlink(path)
        except OSError:
            pass
        return os.path.exists(path)

    def under_the_panel(self) -> None:
        """In a session, the model clicks where the panel is: what is below gets it, never the panel."""
        app, r = self.app, self.app.runner
        clicks = []
        below = tk.Toplevel(app.root, bg="#3a6ea5")
        below.geometry(f"460x300+{system.right_edge() - 470}+20")
        below.bind("<Button-1>", lambda _: clicks.append(1))
        self.pause(0.5)
        place, argv = self.folder / "place.json", r.argv
        r.argv = [*myself(), "--pretend-brain", f"click/{place}"]
        try:
            for name in ("Stop", "the text"):
                place.unlink(missing_ok=True)
                clicks.clear()
                r.start(Task(text="test", provider="none", allow_routine=True))
                self.until(lambda: r.message.get("text") == t("Thinking", "Réflexion"))
                self.pause(0.3)
                row = app.panel.body.winfo_children()[0]
                target = row.winfo_children()[0 if name == "Stop" else 1]
                at = [target.winfo_rootx() + target.winfo_width() // 2, target.winfo_rooty() + target.winfo_height() // 2]
                place.with_suffix(".new").write_text(json.dumps(at), "utf-8")
                place.with_suffix(".new").replace(place)
                self.until(lambda: r.log or r.phase == "ended", 5)
                self.pause(0.5)
                self.check(f"a click of the model on {name} goes to the window below", clicks == [1] and r.phase == "working", f"{len(clicks)} clicks, {r.phase}")
                # Then the panel is whole again, for the user.
                hidden = not app.panel.stays_in_pictures
                if hidden:
                    system.user32.SetWindowDisplayAffinity(system._hwnd(app.panel), 0)
                    self.pause(0.2)
                stop = app.panel.body.winfo_children()[0].winfo_children()[0]
                x, y = stop.winfo_rootx(), stop.winfo_rooty()
                screen = ImageGrab.grab() if sys.platform == "win32" else ImageGrab.grab(xdisplay=os.environ["DISPLAY"])
                shown = screen.convert("RGB").getpixel((x + 3, y + 3))
                if hidden:
                    system.dress_panel(app.panel)
                self.check("the panel is still shown", min(shown) > 200, shown)
                self.click(x + 10, y + 10)
                self.check("and the user can stop with it", r.phase == "ended" and r.message.get("how") == "stopped", r.phase)
                r.dismiss()
        finally:
            r.argv = argv
            place.unlink(missing_ok=True)
            below.destroy()

    def click(self, x: int, y: int) -> None:
        done = threading.Event()

        def job():
            for e in ({"kind": "mouse_move", "x": x, "y": y}, {"kind": "mouse_down", "x": x, "y": y, "button": "left"}, {"kind": "mouse_up", "x": x, "y": y, "button": "left"}):
                self.app.runner.poster.post(e)
            done.set()

        threading.Thread(target=job).start()
        self.until(done.is_set, 5)
        self.pause(0.5)

    def secrets(self) -> None:
        image = Image.new("RGB", (100, 100), "white")
        picture.black_out(image, [(True, True, (0, 0, 60, 60)), (False, True, (0, 0, 30, 30)), (False, False, (30, 30, 60, 60))], (0, 0))
        got = [image.getpixel(p) for p in ((10, 10), (45, 45), (80, 80))]
        self.check("a password manager is painted black, where it shows", got == [(255,) * 3, (0,) * 3, (255,) * 3], got)

    # The first launch

    def first_launch(self) -> None:
        """Nothing is chosen: one question, then a key that is refused, one that works, a free model and
        the sign-in page."""
        app, s, model = self.app, self.app.settings, os.environ.get("ACTWELL_TEST_MODEL")
        app.front()
        app.root.geometry("+40+40")
        self.pause(0.7)
        self.check("the first launch asks only which AI to use", app.welcome is not None and not app.tabs.winfo_ismapped() and not s.ready)
        self.grab("first-choose", app.root)
        choice, opened = app.first_choice, []
        app.open_outside = opened.append
        self.check("everything fits in the window", choice.winfo_reqheight() <= choice.winfo_height(), f"{choice.winfo_reqheight()} of {choice.winfo_height()}")
        choice.show("browser", "https://auth.openai.com/")
        self.pause(0.4)
        self.grab("first-browser", app.root)
        choice.show("no-ollama")
        self.pause(0.4)
        self.grab("first-ollama", app.root)
        if not model:
            app.greeted()
            return self.note("the rest of the first launch is not checked: ACTWELL_TEST_MODEL is not set")
        choice.run("anthropic", "wrong", model)
        self.until(lambda: choice.trouble)
        self.check("a wrong key is refused in plain words", choice.phase == "key" and "HTTP" not in choice.trouble and "401" in choice.detail and not s.ready, choice.detail)
        self.pause(0.4)
        self.grab("first-wrong-key", app.root)
        choice.run("key", "sk-nobody-knows", model)
        self.until(lambda: choice.phase == "whose")
        self.pause(0.4)
        self.grab("first-whose-key", app.root)
        self.check("an unknown key: it asks whose it is", choice.phase == "whose", choice.phase)
        # A download, then what the user chose is kept.
        shown = []
        choice.run("local", "", model)
        self.until(lambda: choice.phase == "busy" and (shown.append(choice.count.cget("text")) or "1650" in shown[-1]))
        self.pause(0.05)
        self.grab("first-download", app.root)
        self.until(lambda: app.welcome is None)
        self.check("a free model is downloaded, with a bar", len(set(shown)) > 2 and s.provider == "ollama" and app.tabs.winfo_ismapped(), sorted(set(shown))[-1:])
        choice = app.setup.connect
        app.tabs.select(app.setup)
        choice.show("choose")
        self.pause(0.3)
        choice.run("key", "sk-ant-test", model)
        self.until(lambda: choice.phase == "ready")
        self.check("a key is enough: the service and the model are found", (s.provider, s.models.get("anthropic")) == ("anthropic", "claude-haiku-5-5"), f"{s.provider} {s.models}")
        again = Settings(s.file, s.vault)
        self.check("the next launch asks nothing", again.ready and again.model()["secrets"] == {"ACTWELL_KEY": "sk-ant-test"})
        self.check("the key is not in the settings file", "sk-ant-test" not in s.file.read_text("utf-8"))
        if sys.platform != "win32":
            self.check("only this user can read the keys", s.vault.file.stat().st_mode & 0o777 == 0o600, oct(s.vault.file.stat().st_mode))
        s.models["anthropic"] = "friendly"

    # A desktop where it cannot work

    def wayland(self) -> None:
        """It says so, with what to do, in both languages: at the first launch, before it asks anything,
        and later in the place of a task, where nothing can be started."""
        app, tab, french, session = self.app, self.app.task, words.FRENCH, os.environ.get("XDG_SESSION_TYPE")
        app.front()
        app.tabs.select(tab)
        os.environ["XDG_SESSION_TYPE"] = "wayland"
        for words.FRENCH, name, no_choice in ((False, "en", "If there is no such choice"), (True, "fr", "Si ce choix n'existe pas")):
            tab.text, tab.shown = "x", None
            tab.show()
            self.pause(0.5)
            why, parts = system.why_not(), tab.body.winfo_children()
            self.check(f"with Wayland, it says what to do ({name})", all(x in why for x in ("Wayland", "Xorg", no_choice, "Ubuntu 25.10")) and any("text" in p.keys() and str(p.cget("text")) == why for p in parts), why)
            self.check(f"and nothing can be started ({name})", [p.instate(["disabled"]) for p in parts if p.winfo_class() == "TButton"] == [True])
            self.check(f"and the message fits in the window ({name})", tab.body.winfo_reqheight() <= tab.body.winfo_height(), f"{tab.body.winfo_reqheight()} of {tab.body.winfo_height()}")
            self.grab(f"app-wayland-{name}", app.root)
            app.tabs.pack_forget()
            app.greet()
            self.pause(0.5)
            parts = app.welcome.winfo_children()
            self.check(f"the first launch says it too, and asks for no AI ({name})", app.first_choice is None and [p.winfo_class() for p in parts] == ["TLabel", "TLabel", "TButton"] and str(parts[1].cget("text")) == why)
            self.check(f"and it fits in the window ({name})", app.welcome.winfo_reqheight() <= app.welcome.winfo_height(), f"{app.welcome.winfo_reqheight()} of {app.welcome.winfo_height()}")
            self.grab(f"first-wayland-{name}", app.root)
            app.welcome.destroy()
            app.welcome = None
            app.tabs.pack(fill="both", expand=True)
        words.FRENCH = french
        if session is None:
            del os.environ["XDG_SESSION_TYPE"]
        else:
            os.environ["XDG_SESSION_TYPE"] = session
        tab.text, tab.shown = "", None
        tab.show()

    # Pictures of the app

    def pictures(self) -> None:
        app, r = self.app, self.app.runner
        app.front()
        app.root.geometry("+40+40")
        act = {"type": "act", "outcome": "score", "line": "click 412 230", "events": [{"kind": "mouse_down", "x": 900, "y": 420}]}
        danger = {"type": "act", "outcome": "ask", "line": "press alt+f4", "reason": "quits or closes: alt+f4"}
        app.tabs.select(app.task)
        app.task.fill(EXAMPLES[0])
        self.pause(0.7)
        self.check("an example fills the field, ready to start", app.task.entry.get("1.0", "end").strip() == EXAMPLES[0])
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
        if not system.why_not():
            self.first_launch()
        self.stops()
        self.rules()
        self.secrets()
        if sys.platform == "linux":
            self.wayland()
        why = system.why_not()
        if why:
            return self.note(f"not allowed: {why}")
        self.pictures()
        self.vault()
        self.under_the_panel()

        # The place that the pretend model clicks must be in the text.
        jpeg, (left, top, wide, high) = system.shoot()
        (self.folder / "screen.jpg").write_bytes(jpeg)
        self.check("a screenshot", len(jpeg) > 3000, f"{len(jpeg)} bytes, {wide}x{high}")
        scale = max(1, max(wide, high) / picture.LONGEST_SIDE)
        click = (left + 100.5 * scale, top + 200.5 * scale)
        window = tk.Toplevel(app.root)
        window.title("Actwell self-test")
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
        poster.device.stopped = lambda: False  # The last task was stopped.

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

        # Esc from the user stops, Esc from Actwell goes to the app.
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

        model = os.environ.get("ACTWELL_TEST_MODEL")
        if not model:
            return self.note("no session: ACTWELL_TEST_MODEL is not set")
        r = app.runner
        r.start(Task(text="say hello", **app.settings.model()))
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
    for vendor in ("anthropic", "ollama"):
        test.app.settings.vault.write(vendor, "")
    test.note("RESULT: failed" if test.failed else "RESULT: passed")
    (path / "report.txt").write_text("\n".join(test.report) + "\n", "utf-8")
    test.app.quit()
    return 1 if test.failed else 0
