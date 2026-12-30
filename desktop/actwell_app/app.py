"""The app: the window, the panel, the Esc key and one `Runner`."""

import queue
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import ttk

from . import views
from .connect import Connect
from .poster import Poster
from .runner import Runner, Task
from .settings import Settings
from .views import AutomationsTab, Panel, SettingsTab, TaskTab, open_outside, style
from .voice import Voice, ask_brain
from .words import t

if sys.platform == "win32":
    from . import windows as system
else:
    from . import linux as system


class App:
    def __init__(self, settings=None):
        self.system = system
        self.settings = settings or Settings()
        self.jobs: queue.Queue = queue.Queue()
        self.root = tk.Tk(className="Actwell")
        self.root.withdraw()
        self.root.title("Actwell")
        self.root.protocol("WM_DELETE_WINDOW", self.quit)
        style(self.root)
        icon = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1])) / "actwell.png"
        self.icon = tk.PhotoImage(master=self.root, file=str(icon))
        self.root.iconphoto(True, self.icon)
        dots = self.root.winfo_fpixels("1i") / 96
        self.root.geometry(f"{round(680 * dots)}x{round(600 * dots)}")
        self.root.minsize(round(560 * dots), round(480 * dots))
        self.watch = None
        self.keeps_window = False  # For the self-test, which works in a window of its own.
        self.runner = Runner(self.jobs.put, Poster(system.Device()), self.shoot)
        self.panel = Panel(self.root, self.runner, system)
        self.panel.WIDE = round(360 * dots)
        self.voice = Voice(self.jobs.put, system.EscapeWatch)
        self.root.bind("<Escape>", lambda _: self.voice.is_open and self.voice.cancel())
        self.open_outside = open_outside
        self.tabs = ttk.Notebook(self.root)
        self.task = TaskTab(self.tabs, self)
        self.automations = AutomationsTab(self.tabs, self)
        self.setup = SettingsTab(self.tabs, self)
        for tab, title in ((self.task, t("Task", "Tâche")), (self.automations, t("Automations", "Automatisations")), (self.setup, t("Settings", "Réglages"))):
            self.tabs.add(tab, text=title)
        self.welcome = None
        if self.settings.ready:
            self.tabs.pack(fill="both", expand=True)
        else:
            self.greet()
        self.tabs.bind("<<NotebookTabChanged>>", lambda _: self.tabs.index("current") == 1 and self.automations.reload())
        self.runner.on_change = self.changed
        self.runner.on_start = self.started
        self.runner.on_end = self.ended
        self.runner.on_posting = lambda on: system.click_through(self.panel, on)
        self._work()

    def greet(self) -> None:
        """The first launch: only one question on the window, and none where Actwell cannot work."""
        self.welcome = ttk.Frame(self.root, padding=28)
        self.welcome.pack(fill="both", expand=True)
        self.first_choice = None
        why = system.why_not()
        if why:
            ttk.Label(self.welcome, text=t("Actwell cannot work in this session", "Actwell ne peut pas marcher dans cette session"), style="Title.TLabel").pack(anchor="w")
            views.wrapping(self.welcome, why).pack(fill="x", pady=(12, 20))
            ttk.Button(self.welcome, text=t("Quit", "Quitter"), command=self.quit, style="Main.TButton").pack(anchor="w")
            return
        choice = Connect(self.welcome, self, views, self.greeted, welcome=True)
        choice.pack(fill="both", expand=True)
        self.first_choice = choice
        choice.look_around()

    def greeted(self) -> None:
        self.welcome.destroy()
        self.welcome = None
        self.setup.connect.show("ready")
        self.tabs.pack(fill="both", expand=True)
        self.tabs.select(self.task)
        self.front()
        self.task.entry.focus_set()

    def _work(self) -> None:
        """Run what other threads left for the window."""
        while True:
            try:
                job = self.jobs.get_nowait()
            except queue.Empty:
                break
            try:
                job()
            except Exception:  # A mistake here must not leave a task running with nobody to stop it.
                self.root.report_callback_exception(*sys.exc_info())
                self.jobs.put(self.runner.stop)
        self.root.after(15, self._work)

    def in_background(self, work, then) -> None:
        def run():
            result = work()
            self.jobs.put(lambda: then(result))

        threading.Thread(target=run, daemon=True).start()

    def shoot(self):
        """Runs away from the window's thread. The panel is never in a screenshot."""
        if not self.panel.stays_in_pictures:
            return system.shoot()
        self.jobs.put(self.panel.withdraw)
        threading.Event().wait(0.2)
        try:
            return system.shoot()
        finally:
            self.jobs.put(self.panel.show)

    def changed(self) -> None:
        self.task.show()
        self.panel.show()

    def launch(self, task: Task) -> None:
        if self.voice.phase != "getting":  # A download goes on.
            self.voice.cancel()
        self.tabs.select(self.task)
        self.runner.start(task)

    def started(self) -> None:
        # Give the screen back to the app that the user was in.
        if not self.keeps_window:
            self.root.withdraw()
        self.watch = system.EscapeWatch(lambda: self.jobs.put(self.runner.stop))
        self.panel.show()

    def ended(self) -> None:
        if self.watch:
            self.watch.close()
            self.watch = None
        self.panel.show()
        if not self.keeps_window:
            self.front()

    def front(self) -> None:
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()

    def quit(self) -> None:
        self.voice.cancel()
        self.runner.shut_down()
        for choice in (self.welcome and self.first_choice, self.setup.connect):
            if choice:
                choice.cancel()
        self.root.destroy()


def main() -> None:
    if "--self-test" in sys.argv:
        from . import selftest

        sys.exit(selftest.run(sys.argv[sys.argv.index("--self-test") + 1]))
    app = App()
    app.in_background(lambda: ask_brain("forget"), lambda _: None)
    app.front()
    app.root.mainloop()
