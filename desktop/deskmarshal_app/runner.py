"""One task, from its start to the automation that it may become. It carries out what the brain says,
asks the user, and stops at once when told to. The same as mac/Sources/DeskmarshalApp/Runner.swift."""

import base64
import queue
import threading
import time
from dataclasses import dataclass, field

from . import brain
from .poster import Refused
from .words import t


@dataclass
class Task:
    text: str = ""
    automation: str = ""
    provider: str = ""
    base_url: str = ""
    secrets: dict = field(default_factory=dict)
    # Clicks and typing run without a question. Risky shortcuts and texts that gate/ knows still ask.
    allow_routine: bool = False


class Runner:
    """Every method is for the window's thread. `ui(job)` runs a job there."""

    def __init__(self, ui, poster, shoot, argv=None):
        self.ui, self.poster, self.shoot = ui, poster, shoot
        self.argv = argv or [brain.program(), "session"]
        self.phase, self.message = "idle", {}  # idle, working, asking, ended, saving, saved
        self.log: list = []  # (done, said, refused or declined; text)
        self.task = Task()
        self.brain = None
        # Set once and for all when a task stops: the next one gets its own.
        self.stopped = threading.Event()
        self.on_change = self.on_start = self.on_end = lambda: None
        # Around the events that are posted, so that they never land on Deskmarshal's own panel.
        self.on_posting = lambda on: None
        self.jobs: queue.Queue = queue.Queue()
        threading.Thread(target=self._work, daemon=True).start()

    def _work(self) -> None:
        while True:
            self.jobs.get()()

    @property
    def busy(self) -> bool:
        return self.phase in ("working", "asking", "saving")

    def _show(self, phase: str, message=None) -> None:
        self.phase, self.message = phase, message if message is not None else {}
        self.on_change()

    def _working(self, what: str) -> None:
        self._show("working", {"text": what})

    # From the user

    def start(self, task: Task) -> None:
        if self.busy:
            return
        self.dismiss()
        self.task, self.log, self.stopped = task, [], threading.Event()
        try:
            self.brain = brain.Brain(self.argv, task.secrets, self.ui, self._hear, self._left)
        except OSError as e:
            return self._finish("error", t(f"the brain does not start: {e}", f"le cerveau ne démarre pas : {e}"))
        self._working(t("Starting", "Démarrage"))
        self.on_start()
        self.brain.send(type="start", text=task.text, automation=task.automation, provider=task.provider, base_url=task.base_url, max_turns=30)

    def answer(self, yes: bool, always: bool = False) -> None:
        if self.phase != "asking":
            return
        m = self.message
        if not yes:
            self.log.append(("declined", m.get("line", "")))
            self._working(t("Thinking", "Réflexion"))
            self.brain.send(type="did", how="declined")
            return
        # Never for a line that must always ask.
        if always and m["outcome"] == "score":
            self.task.allow_routine = True
        self._carry_out(m, "late")

    def stop(self) -> None:
        """Stop now: no more events, no more brain, and nothing left down."""
        if not self.busy:
            return
        if self.phase == "saving":
            return self.dismiss()
        self.stopped.set()
        self.brain.kill()
        self._finish("stopped", "")

    def shut_down(self) -> None:
        """The app quits: like `stop`, but nothing is down any more when this returns."""
        self.stopped.set()
        if self.brain:
            self.brain.kill()
            self.brain = None
        done = threading.Event()
        self.jobs.put(lambda: (self.poster.release_all(), done.set()))
        done.wait(3)

    def save(self, kind: str, name: str) -> None:
        if self.phase == "ended" and self.message.get("can_save"):
            self._show("saving")
            self.brain.send(type="save", kind=kind, name=name)

    def dismiss(self) -> None:
        self._drop_brain()
        self._show("idle")

    def _drop_brain(self) -> None:
        if self.brain:
            self.brain.finish()
            self.brain = None

    def _let_go(self) -> None:
        """However a task ends, its events stop and nothing stays down."""
        self.stopped.set()
        self.jobs.put(self.poster.release_all)
        self.on_posting(False)

    # From the brain

    def _hear(self, who, m: dict) -> None:
        if who is not self.brain:
            return  # A brain that was stopped has nothing more to say.
        kind = m["type"]
        if kind == "thinking":
            self._working(t("Thinking", "Réflexion"))
        elif kind == "look":
            self._look(m["turn"] == 1)
        elif kind == "act":
            if m["outcome"] == "run" or (m["outcome"] == "score" and self.task.allow_routine):
                self._carry_out(m, "ran")
            else:
                self._show("asking", m)
        elif kind == "refused":
            self.log.append(("refused", f"{m.get('line', '')} ({m.get('reason', '')})"))
            self.on_change()
        elif kind == "end":
            self._let_go()
            if not m.get("can_save"):
                self._drop_brain()
            self._show("ended", m)
            self.on_end()
        elif kind == "saved":
            self._drop_brain()
            self._show("saved", m)
        elif kind == "not_saved":
            self._finish("error", m.get("text", ""))

    def _left(self, who) -> None:
        if who is self.brain and who is not None:
            self.brain = None
            if self.busy:
                self._finish("error", t("the brain stopped", "le cerveau s'est arrêté"))

    def _finish(self, how: str, text: str) -> None:
        self._let_go()
        self._drop_brain()
        self._show("ended", {"type": "end", "how": how, "text": text})
        self.on_end()

    def _look(self, first: bool) -> None:
        self._working(t("Looking at the screen", "Regarde l'écran"))
        asked, stopped = self.brain, self.stopped

        def job():
            # Let the last action show: a window that opens, a page that scrolls.
            if stopped.wait(0.4 if first else 0.8):
                return
            try:
                jpeg, (x, y, w, h) = self.shoot()
            except Exception as e:  # Whatever goes wrong, the task must end and say so.
                why = t(f"no screenshot: {e}", f"pas de capture d'écran : {e}")
                self.ui(lambda: self._finish("error", why) if self.brain is asked else None)
                return
            asked.send(type="frame", image=base64.b64encode(jpeg).decode(), x=x, y=y, width=w, height=h)

        self.jobs.put(job)

    def _carry_out(self, m: dict, how: str) -> None:
        events, asked, stopped = m.get("events") or [], self.brain, self.stopped
        if m["verb"] in ("say", "done"):
            self.log.append(("said", m.get("text", "")))
            self.on_change()
        elif m["verb"] != "note":
            self._working(m["line"])
        if not events:
            asked.send(type="did", how=how)
            return
        self.on_posting(True)

        def job():
            # After a click on Allow, let the panel get out of the way.
            stopped.wait(0.15 if how == "late" else 0.02)
            failure = None
            self.poster.device.stopped = stopped.is_set
            for e in events:
                if stopped.is_set():
                    break
                if e["kind"] == "sleep":
                    stopped.wait(e["ms"] / 1000)
                    continue
                try:
                    self.poster.post(e)
                except Refused as why:
                    failure = str(why)
                    break
            if failure or stopped.is_set():
                self.poster.release_all()
            time.sleep(0.03)  # The events reach their app after this returns.
            self.ui(lambda: self._carried_out(asked, stopped, m, how, failure))

        self.jobs.put(job)

    def _carried_out(self, asked, stopped, m: dict, how: str, failure) -> None:
        # After a stop, the panel may belong to the next task already.
        if asked is not self.brain or stopped.is_set():
            return
        self.on_posting(False)
        if failure:
            asked.send(type="did", how="failed", why=failure)
            return
        if m["line"] != "release all":
            self.log.append(("done", m["line"]))
            self.on_change()
        asked.send(type="did", how=how)
