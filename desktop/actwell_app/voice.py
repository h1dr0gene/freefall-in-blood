"""The microphone button: click, speak, click again, and the words are in the task field, where the user
reads them before starting. The sound is read on this computer (voice/ in the Blood program) and never
leaves it. The same as mac/Sources/ActwellApp/Voice.swift."""

import array
import hashlib
import io
import json
import os
import select
import shutil
import subprocess
import sys
import tarfile
import threading
import time
import tkinter as tk
import urllib.error
import urllib.request
import wave
from pathlib import Path
from tkinter import ttk

from . import brain
from .words import t

RATE = 16_000
ROOM = 1_300_000_000  # The download and what is in it, for the time of the installation.


def say_why(why: str) -> str:
    return {
        "short": t("That was too short. Click the microphone, speak, then click again.", "C'était trop court. Clique sur le micro, parle, puis clique encore."),
        "long": t("That was too long: two minutes at most.", "C'était trop long : deux minutes au plus."),
        "silent": t("The microphone gives no sound. Check that it is plugged in, turned on, and allowed in the privacy settings of this computer.",
                    "Le micro ne donne aucun son. Vérifie qu'il est branché, allumé, et autorisé dans les réglages de confidentialité de l'ordinateur."),
        "no_words": t("I heard no words. Try again, a little closer to the microphone.", "Je n'ai entendu aucun mot. Réessaie, un peu plus près du micro."),
        "no_mic": t("No microphone was found. Plug one in, or type your task.", "Aucun micro trouvé. Branche-en un, ou écris ta tâche."),
        "no_recorder": t("To use the microphone, install “alsa-utils” with your software manager.", "Pour utiliser le micro, installe « alsa-utils » avec ton gestionnaire de logiciels."),
        "no_room": t("There is not enough free space on the disk: 1.3 GB are needed.", "Il n'y a pas assez de place sur le disque : il faut 1,3 Go."),
        "no_network": t("The download stopped. Check the internet connection, then click the microphone again: it continues where it was.",
                        "Le téléchargement s'est arrêté. Vérifie la connexion internet, puis reclique sur le micro : il reprend où il en était."),
        "bad_file": t("The downloaded file is damaged, so it was thrown away. Try again.", "Le fichier téléchargé est abîmé, il a été jeté. Réessaie."),
    }.get(why, t("The speech recognition did not work. Try again, or type your task.", "La reconnaissance vocale n'a pas marché. Réessaie, ou écris ta tâche."))


class Trouble(Exception):
    """`why`, for `say_why`."""


# The microphone


class Microphone:
    """Records until `finish` or `cancel`. `level` goes from 0 to 1, for the user to see."""

    def __init__(self, seconds: int, on_full):
        self.sound, self.most, self.on_full = bytearray(), seconds * RATE * 2, on_full
        self.level = 0.0
        self.over = threading.Event()

    def heard(self, piece: bytes) -> None:
        if self.over.is_set():
            return
        self.sound += piece
        samples = array.array("h", piece[: len(piece) // 2 * 2])
        self.level = min(1.0, max(map(abs, samples), default=0) / 12_000)
        if len(self.sound) >= self.most:
            self.over.set()
            self.on_full()


class WindowsMicrophone(Microphone):
    def __init__(self, seconds: int, on_full):
        super().__init__(seconds, on_full)
        import sounddevice

        try:
            self.stream = sounddevice.RawInputStream(samplerate=RATE, channels=1, dtype="int16", callback=lambda piece, *_: self.heard(bytes(piece)))
            self.stream.start()
        except sounddevice.PortAudioError as e:
            raise Trouble("no_mic") from e

    def finish(self) -> bytes:
        time.sleep(0.2)  # The end of the last word is still on its way.
        self.cancel()
        return bytes(self.sound)

    def cancel(self) -> None:
        self.over.set()
        self.stream.close()


class LinuxMicrophone(Microphone):
    """With the recorder that the desktop has: PulseAudio's or PipeWire's, else ALSA's."""

    COMMANDS = [["parec", "--raw", f"--rate={RATE}", "--channels=1", "--format=s16le", "--latency-msec=50"], ["arecord", "-q", "-t", "raw", "-f", "S16_LE", "-r", str(RATE), "-c", "1"]]

    def __init__(self, seconds: int, on_full):
        super().__init__(seconds, on_full)
        # A packed app changes the library path for itself, not for others.
        env = {k: v for k, v in os.environ.items() if k != "LD_LIBRARY_PATH"}
        commands = [c for c in self.COMMANDS if shutil.which(c[0])]
        if not commands:
            raise Trouble("no_recorder")
        for command in commands:
            self.process = subprocess.Popen(command, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            # A recorder that has nothing to listen to ends, or says nothing.
            first = select.select([self.process.stdout], [], [], 4)[0] and self.process.stdout.read(320)
            if first:
                break
            self.process.kill()
            self.process.wait()
        else:
            raise Trouble("no_mic")
        self.heard(first)
        self.reader = threading.Thread(target=self._read, daemon=True)
        self.reader.start()

    def _read(self) -> None:
        while piece := self.process.stdout.read1(3200):
            self.heard(piece)

    def finish(self) -> bytes:
        time.sleep(0.2)
        self.process.terminate()
        self.reader.join(2)
        self.cancel()
        return bytes(self.sound)

    def cancel(self) -> None:
        self.over.set()
        self.process.kill()
        self.process.wait()


# The model


def ask_brain(*more: str) -> dict:
    try:
        done = subprocess.run([brain.program(), "voice", *more], env=brain.environment({}), capture_output=True, timeout=120, stdin=subprocess.DEVNULL, **brain.HIDDEN)
        return json.loads(done.stdout)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return {"why": "failed"}


class Reading:
    """The brain reads a sound (`voice hear`). It holds the sound and stops by itself when `cancel`, or the
    end of the app, closes its input."""

    def __init__(self, sound: bytes):
        with io.BytesIO() as whole:
            with wave.open(whole, "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(RATE)
                w.writeframes(sound)
            self.sound = whole.getvalue()
        self.process = subprocess.Popen([brain.program(), "voice", "hear"], env=brain.environment({}), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, **brain.HIDDEN)

    def answer(self) -> dict:
        late = threading.Timer(120, self._give_up)
        late.daemon = True
        late.start()
        try:
            try:
                self.process.stdin.write(b"%d\n" % len(self.sound) + self.sound)
                self.process.stdin.flush()
            except (OSError, ValueError):
                pass  # Cancelled, or the brain is gone.
            return json.loads(self.process.stdout.readline())
        except ValueError:
            return {"why": "failed"}
        finally:
            late.cancel()
            self.cancel()

    def _give_up(self) -> None:
        """The brain stops the speech program itself, so it gets a chance to."""
        threading.Thread(target=self.cancel, daemon=True).start()
        try:
            self.process.wait(10)
        except subprocess.TimeoutExpired:
            self.process.kill()

    def cancel(self) -> None:
        """Returns once the speech program has stopped and the sound is removed."""
        try:
            self.process.stdin.close()
        except (OSError, ValueError):
            pass
        try:
            self.process.wait(10)
        except subprocess.TimeoutExpired:
            self.process.kill()


def private_folder(path: Path) -> None:
    for folder in (path.parent, path):
        folder.mkdir(mode=0o700, exist_ok=True)


class InstallLock:
    """One installation at a time, whatever the app or the thread. The system lets go of it when an app dies."""

    def __init__(self, path: Path):
        self.file = open(path, "ab")

    def take(self) -> bool:
        try:
            if sys.platform == "win32":
                import msvcrt

                self.file.seek(0)
                msvcrt.locking(self.file.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(self.file, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return True
        except OSError:
            return False

    def close(self) -> None:
        """Lets go too."""
        self.file.close()


def download(model: dict, on_progress, cancelled, is_ready=lambda: ask_brain().get("ready") is True) -> None:
    """Get the model, check it and unpack it. What was already downloaded is kept for the next time."""
    folder = Path(model["folder"])
    private_folder(folder.parent)
    part = folder.with_suffix(".part")
    lock = InstallLock(folder.with_suffix(".lock"))
    try:
        while not lock.take():
            # Another app does it, or an installation that was just cancelled ends: show how far it is.
            try:
                on_progress(min(1.0, part.stat().st_size / model["bytes"]))
            except OSError:
                pass
            time.sleep(0.2)
            if cancelled():
                return
        if not is_ready():
            _install(model, folder, part, on_progress, cancelled)
    finally:
        lock.close()


def _install(model: dict, folder: Path, part: Path, on_progress, cancelled) -> None:
    size = model["bytes"]
    have = part.stat().st_size if part.exists() else 0
    if have > size:
        part.unlink()
        have = 0
    if shutil.disk_usage(folder.parent).free < ROOM - have:
        raise Trouble("no_room")
    try:
        if have < size:
            request = urllib.request.Request(model["url"], headers={"Range": f"bytes={have}-"} if have else {})
            with urllib.request.urlopen(request, timeout=30) as answer:
                if answer.status != 206:
                    have = 0
                with open(part, "ab" if have else "wb") as f:
                    while piece := answer.read(1 << 18):
                        if cancelled():
                            return
                        have += len(piece)
                        if have > size:
                            break
                        f.write(piece)
                        on_progress(have / size)
    except (urllib.error.URLError, OSError) as e:
        raise Trouble("no_network") from e
    if part.stat().st_size < size:
        raise Trouble("no_network")
    on_progress(1.0)
    fresh = folder.with_suffix(".new")
    # The file stays open from the check to the end, so what is unpacked is what was checked.
    with open(part, "rb") as whole:
        digest = hashlib.sha256()
        while piece := whole.read(1 << 20):
            if cancelled():
                return
            digest.update(piece)
        is_right = digest.hexdigest() == model["sha256"]
        if is_right:
            shutil.rmtree(fresh, ignore_errors=True)
            fresh.mkdir(mode=0o700)
            whole.seek(0)
            with tarfile.open(fileobj=whole, mode="r|bz2") as pack:
                for item in pack:
                    name = item.name.rsplit("/", 1)[-1]
                    if item.isreg() and name in model["files"]:
                        with pack.extractfile(item) as source, open(fresh / name, "wb") as f:
                            while piece := source.read(1 << 20):
                                if cancelled():
                                    return
                                f.write(piece)
    if not is_right:
        part.unlink()
        raise Trouble("bad_file")
    if cancelled():
        return
    shutil.rmtree(folder, ignore_errors=True)
    fresh.rename(folder)
    part.unlink()


# What the button does


class Voice:
    """Every method is for the window's thread. `ui(job)` runs a job there."""

    def __init__(self, ui, watch_escape, microphone=None):
        self.ui, self.watch_escape = ui, watch_escape
        self.microphone = microphone or (WindowsMicrophone if sys.platform == "win32" else LinuxMicrophone)
        self.phase = "idle"  # idle, looking, offer, getting, recording, reading
        self.note = ""
        self.progress = 0.0
        self.on_change = lambda: None
        self.on_text = lambda text: None
        self.model: dict = {}
        self.mic = self.watch = None
        # Each use has its own; what an old one still says is not heard.
        self.turn = object()
        # The sound that is being read, for `cancel`. The lock is for it and `turn` together.
        self.reading = None
        self.lock = threading.Lock()

    @property
    def is_open(self) -> bool:
        """The microphone is on, or its sound is being read."""
        return self.phase in ("recording", "reading")

    def _show(self, phase: str, note: str = "") -> None:
        self.phase, self.note = phase, note
        if not self.is_open and self.watch:
            self.watch.close()
            self.watch = None
        self.on_change()

    def _later(self, work, then) -> None:
        """Do `work` away from the window, then `then` with its result, unless the user cancelled."""
        turn = self.turn

        def job():
            try:
                result, trouble = work(), None
            except Trouble as e:
                result, trouble = None, str(e)
            except Exception:  # Whatever goes wrong, the button must come back.
                result, trouble = None, "failed"

            def finish():
                if self.turn is not turn:
                    if isinstance(result, Microphone):
                        result.cancel()
                elif trouble:
                    self.mic = None
                    self._show("idle", say_why(trouble))
                else:
                    then(result)

            self.ui(finish)

        threading.Thread(target=job, daemon=True).start()

    # From the user

    def press(self) -> None:
        if self.phase == "recording":
            self._read()
        elif self.phase in ("idle", "offer"):
            self.turn = object()
            self._show("looking")
            self._later(ask_brain, self._looked)

    def cancel(self) -> None:
        """Esc, the Cancel button, a task that starts, or the end of the app. The sound is thrown away."""
        with self.lock:
            self.turn = object()
            reading, self.reading = self.reading, None
        if reading:
            threading.Thread(target=reading.cancel, daemon=True).start()
        if self.mic:
            mic, self.mic = self.mic, None
            threading.Thread(target=mic.cancel, daemon=True).start()
        self._show("idle")

    def get_model(self) -> None:
        if self.phase != "offer":
            return
        self.turn = turn = object()
        self.progress = 0.0
        self._show("getting")

        def on_progress(part: float) -> None:
            shown = int(part * 100)
            if shown != int(self.progress * 100):
                self.progress = part
                self.ui(lambda: self.turn is turn and self.on_change())

        def then(_) -> None:
            self._show("idle", t("Ready. Click the microphone and speak.", "C'est prêt. Clique sur le micro et parle."))

        self._later(lambda: download(self.model, on_progress, lambda: self.turn is not turn), then)

    # What follows

    def _looked(self, model: dict) -> None:
        if "why" in model:
            return self._show("idle", say_why(model["why"]))
        self.model = model
        if not model["ready"]:
            return self._show("offer")
        turn = self.turn
        self._later(lambda: self.microphone(model["max_seconds"], lambda: self.ui(lambda: self.turn is turn and self._read())), self._recording)

    def _recording(self, mic) -> None:
        self.mic = mic
        try:
            self.watch = self.watch_escape(lambda: self.ui(lambda: self.is_open and self.cancel()))
        except Exception:  # The window has its own Esc.
            self.watch = None
        self._show("recording")

    def _read(self) -> None:
        if self.phase != "recording":
            return
        mic, self.mic, turn = self.mic, None, self.turn
        self._show("reading")

        def work() -> dict:
            sound = mic.finish()
            with self.lock:
                if self.turn is not turn:
                    return {}
                reading = self.reading = Reading(sound)
            answer = reading.answer()
            with self.lock:
                if self.reading is reading:
                    self.reading = None
            return answer

        def then(answer: dict) -> None:
            if answer.get("text"):
                self._show("idle", t("Read it again, then start.", "Relis, puis lance."))
                self.on_text(answer["text"])
            else:
                self._show("idle", say_why(answer.get("why", "failed")))

        self._later(work, then)


class VoiceButton(tk.Canvas):
    """The microphone, right of the task field, and a line under the field that says what happens."""

    SIDE = 44

    def __init__(self, parent, voice: Voice, entry: tk.Text, line: ttk.Frame, colors: dict):
        self.scale_ = parent.winfo_fpixels("1i") / 96
        side = round(self.SIDE * self.scale_)
        super().__init__(parent, width=side, height=side, bg=colors["back"], highlightthickness=0, cursor="hand2", takefocus=1)
        self.voice, self.entry, self.line, self.colors = voice, entry, line, colors
        self.on_text = lambda: None
        voice.on_change, voice.on_text = self.show, self.write
        self.bind("<Button-1>", lambda _: voice.press())
        for key in ("<space>", "<Return>"):
            self.bind(key, lambda _: voice.press())
        self.bind("<FocusIn>", lambda _: self.draw())
        self.bind("<FocusOut>", lambda _: self.draw())
        self.show()

    def write(self, text: str) -> None:
        """At the cursor, with a space where words would touch."""
        if not self.entry.winfo_exists():
            return
        before = self.entry.get("insert -1c", "insert")
        if self.entry.compare("insert", ">", "1.0") and before.strip():
            text = " " + text
        if self.entry.get("insert", "insert +1c").strip():
            text += " "
        self.entry.insert("insert", text)
        self.entry.see("insert")
        self.entry.focus_set()
        self.on_text()

    def draw(self) -> None:
        self.delete("all")
        s, c, on = self.scale_, self.colors, self.voice.phase == "recording"
        full = self.SIDE * s
        if on and self.voice.mic:
            wide = 3 * s + 5 * s * self.voice.mic.level
            self.create_oval(wide / 2, wide / 2, full - wide / 2, full - wide / 2, outline="#e9aaa6", width=wide)
        edge = 6 * s if on else 2 * s
        focus = self.focus_get() is self
        self.create_oval(edge, edge, full - edge, full - edge, fill=c["blood"] if on else c["card"], outline=c["blood"] if on or focus else c["line"], width=max(1, round(s * (2 if focus else 1))))
        ink = "white" if on else c["soft"] if self.voice.phase in ("looking", "reading", "getting") else c["blood"]
        x, thick = full / 2, 2 * s
        self.create_line(x, 17 * s, x, 21 * s, fill=ink, width=7 * s, capstyle="round")
        self.create_arc(x - 7 * s, 13 * s, x + 7 * s, 27 * s, start=180, extent=180, style="arc", outline=ink, width=thick)
        self.create_line(x, 27 * s, x, 31 * s, fill=ink, width=thick)
        self.create_line(x - 4 * s, 31 * s, x + 4 * s, 31 * s, fill=ink, width=thick, capstyle="round")

    def show(self) -> None:
        if not self.winfo_exists():
            return
        v = self.voice
        for old in self.line.winfo_children():
            old.destroy()
        self.line.configure(height=1)
        self.draw()
        if v.phase == "recording":
            self._say(t("Listening… Click the microphone when you are done. Esc cancels.", "Je t'écoute… Clique sur le micro quand tu as fini. Échap annule."))
            self._follow()
        elif v.phase == "reading":
            self._say(t("Writing what you said…", "J'écris ce que tu as dit…"))
        elif v.phase == "offer":
            size = round(v.model["bytes"] / 1e6, -1)
            self._say(t(f"To understand your voice, the app needs a download of {size:.0f} MB, once. After that, your voice stays on this computer: only the text goes to the AI you chose.",
                        f"Pour comprendre ta voix, l'app doit télécharger {size:.0f} Mo, une seule fois. Ensuite, ta voix reste sur cet ordinateur : seul le texte va à l'IA que tu as choisie."))
            self._buttons((t("Download", "Télécharger"), v.get_model, True), (t("Not now", "Pas maintenant"), v.cancel, False))
        elif v.phase == "getting":
            done = v.progress >= 1
            self._say(t("Installing… about a minute.", "Installation… environ une minute.") if done else t(f"Downloading… {v.progress * 100:.0f}%", f"Téléchargement… {v.progress * 100:.0f} %"))
            ttk.Style(self).configure("TProgressbar", background=self.colors["blood"], troughcolor=self.colors["card"])
            ttk.Progressbar(self.line, value=v.progress * 100).pack(fill="x", pady=(6, 0))
            self._buttons((t("Cancel", "Annuler"), v.cancel, False))
        elif v.note:
            self._say(v.note)

    def _say(self, text: str) -> None:
        label = ttk.Label(self.line, text=text, justify="left")
        label.bind("<Configure>", lambda e: label.configure(wraplength=max(120, e.width - 4)))
        label.pack(fill="x", pady=(8, 0))

    def _buttons(self, *buttons) -> None:
        row = ttk.Frame(self.line)
        row.pack(anchor="w", pady=(8, 0))
        for text, action, main in buttons:
            ttk.Button(row, text=text, command=action, style="Main.TButton" if main else "TButton").pack(side="left", padx=(0, 10))

    def _follow(self) -> None:
        if self.winfo_exists() and self.voice.phase == "recording":
            self.draw()
            self.after(80, self._follow)
