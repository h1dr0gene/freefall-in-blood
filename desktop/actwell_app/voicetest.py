"""`--voice-test FOLDER` checks the microphone button with recorded voices (fixtures/voice, whose folder
is VOICE_TEST_SOUNDS): a click, the sound, the words in the task field, Esc, and a task that was
dictated, with the pretend model. It writes `report.txt` and pictures to FOLDER.

With VOICE_TEST_PLAYER, a command that plays a file into the default microphone (see
tools/try_voice.sh), the sound goes through the real recorder of the system. Without it, a pretend
microphone gives the file, and the report says so."""

import hashlib
import http.server
import io
import os
import shlex
import shutil
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import traceback
import wave
from pathlib import Path

from . import brain, voice
from .selftest import SelfTest

SOUNDS = Path(os.environ.get("VOICE_TEST_SOUNDS", "fixtures/voice"))


class PretendMicrophone(voice.Microphone):
    """Gives a file, as fast as it can."""

    sound_file = ""
    times = 1

    def __init__(self, seconds, on_full):
        super().__init__(seconds, on_full)
        if not self.sound_file:
            raise voice.Trouble("no_mic")
        with wave.open(str(SOUNDS / self.sound_file)) as w:
            self.whole = w.readframes(w.getnframes()) * self.times
        self.heard(self.whole[:32000])

    def finish(self) -> bytes:
        return self.whole

    def cancel(self) -> None:
        self.over.set()


def recordings() -> list:
    return [f.name for f in Path(voice.ask_brain()["folder"]).parent.glob("recording*")]


def speech_program_runs() -> bool:
    if sys.platform == "win32":
        return b"sherpa-onnx-offline" in subprocess.run(["tasklist", "/FI", "IMAGENAME eq sherpa-onnx-offline.exe"], capture_output=True, **brain.HIDDEN).stdout
    return subprocess.run(["pgrep", "-f", "voice/sherpa-onnx-offline"], capture_output=True).returncode == 0


def samples(name: str) -> bytes:
    with wave.open(str(SOUNDS / name)) as w:
        return w.readframes(w.getnframes())


class SlowServer(http.server.BaseHTTPRequestHandler):
    """Gives `pack` from where it is asked, slowly, and notes each request."""

    pack = b""
    asked: list = []

    def do_GET(self):
        start = int(self.headers.get("Range", "bytes=0-")[6:-1])
        self.asked.append(start)
        self.send_response(206 if start else 200)
        self.send_header("Content-Length", str(len(self.pack) - start))
        self.end_headers()
        try:
            for at in range(start, len(self.pack), 1 << 18):
                self.wfile.write(self.pack[at : min(at + (1 << 18), len(self.pack))])
                time.sleep(0.05)
        except OSError:
            pass  # The app cancelled.

    def log_message(self, *_):
        pass


class VoiceTest(SelfTest):
    def installations(self) -> None:
        """Several at once, of a small pretend model."""
        files = {"a.onnx": os.urandom(6 << 20), "tokens.txt": b"x" * 1000}
        packed = io.BytesIO()
        with tarfile.open(fileobj=packed, mode="w:bz2") as pack:
            for name, data in files.items():
                item = tarfile.TarInfo("model/" + name)
                item.size = len(data)
                pack.addfile(item, io.BytesIO(data))
        SlowServer.pack = packed.getvalue()
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), SlowServer)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        top = Path(tempfile.mkdtemp())
        folder = top / "voice" / "model"
        model = {"folder": str(folder), "bytes": len(SlowServer.pack), "sha256": hashlib.sha256(SlowServer.pack).hexdigest(), "files": list(files), "url": f"http://127.0.0.1:{server.server_port}/"}

        def whole() -> bool:
            return folder.exists() and all((folder / n).exists() and (folder / n).read_bytes() == data for n, data in files.items())

        def install(cancelled=lambda: False):
            seen, end = [], []

            def work():
                try:
                    voice.download(model, seen.append, cancelled, folder.exists)
                    end.append("")
                except Exception as e:
                    end.append(repr(e))

            job = threading.Thread(target=work, daemon=True)
            job.start()
            return job, seen, end

        def clean() -> bool:
            return sorted(f.name for f in folder.parent.iterdir()) == ["model", "model.lock"]

        try:
            jobs = [install(), install()]
            self.until(lambda: not any(job.is_alive() for job, _, _ in jobs), 60)
            ends = [end for _, _, end in jobs]
            self.check("two apps that install at once get one whole model, downloaded once", whole() and clean() and ends == [[""], [""]] and SlowServer.asked == [0], f"{ends} {SlowServer.asked}")
            # Cancelled in the middle, and asked again at once.
            shutil.rmtree(folder)
            SlowServer.asked.clear()
            stop = threading.Event()
            first = install(stop.is_set)
            self.until(lambda: first[1] and first[1][-1] > 0.3, 20)
            stop.set()
            second = install()
            self.until(lambda: not first[0].is_alive() and not second[0].is_alive(), 60)
            self.check("an installation that is cancelled and asked again goes on, and is whole", whole() and clean() and second[2] == [""] and len(SlowServer.asked) == 2 and SlowServer.asked[1] > 0, f"{second[2]} {SlowServer.asked}")
            # Cancelled at any time after the download.
            whole_each_time = []
            for wait in (0, 0.02, 0.05, 0.1, 0.3, 0.6):
                shutil.rmtree(folder, ignore_errors=True)
                folder.with_suffix(".part").write_bytes(SlowServer.pack)
                stop = threading.Event()
                first = install(stop.is_set)
                time.sleep(wait)
                stop.set()
                second = install()
                self.until(lambda: not first[0].is_alive() and not second[0].is_alive(), 60)
                whole_each_time.append(whole() and clean() and second[2] == [""])
            self.check("the same while it is checked and unpacked", all(whole_each_time), whole_each_time)
            # A file that is not the right one.
            shutil.rmtree(folder)
            folder.with_suffix(".part").write_bytes(SlowServer.pack[:-1] + b"?")
            job, _, end = install()
            self.until(lambda: not job.is_alive(), 60)
            self.check("a damaged file is thrown away, not unpacked", not folder.exists() and "bad_file" in end[0] and not folder.with_suffix(".part").exists(), end)
        finally:
            server.shutdown()
            shutil.rmtree(top, ignore_errors=True)

    def button(self):
        return next(w for w in self.app.task.body.winfo_children()[1].winfo_children() if isinstance(w, voice.VoiceButton))

    def said(self) -> str:
        return self.app.task.entry.get("1.0", "end-1c")

    def press(self) -> None:
        b = self.button()
        self.click(b.winfo_rootx() + b.winfo_width() // 2, b.winfo_rooty() + b.winfo_height() // 2)

    def speak(self, name: str) -> None:
        if self.player:
            with wave.open(str(SOUNDS / name)) as w:
                seconds = w.getnframes() / w.getframerate()
            playing = subprocess.Popen([*self.player, str(SOUNDS / name)])
            self.pause(seconds + 0.3)
            playing.wait()

    def dictate(self, name: str) -> str:
        """The whole way, with the mouse. Returns what is in the field."""
        PretendMicrophone.sound_file = name
        v = self.app.voice
        self.app.task.entry.delete("1.0", "end")
        self.press()
        if not self.until(lambda: v.phase == "recording", 10):
            return f"({v.phase}: {v.note})"
        self.speak(name)
        self.press()
        self.until(lambda: v.phase == "idle", 60)
        return self.said() or f"({v.note})"

    def everything(self) -> None:
        app, v = self.app, self.app.voice
        app.keeps_window = True
        self.player = shlex.split(os.environ.get("VOICE_TEST_PLAYER", ""))
        if self.player:
            self.note("the sound: recorded voices, played into this system's default microphone")
        else:
            self.note("the sound: recorded voices, given to the app by a pretend microphone; the real microphone is NOT tested here")
            try:
                real = v.microphone(5, lambda: None)
                self.pause(1)
                self.note(f"this computer's own microphone opens, and gave {len(real.finish())} bytes in a second")
            except voice.Trouble as e:
                self.check("this computer has no microphone, and the real recorder says so", str(e) in ("no_mic", "no_recorder"), e)
            v.microphone = PretendMicrophone
        app.runner.poster.device.stopped = lambda: False
        # As if the first launch was done.
        app.settings.provider = "ollama"
        app.greeted()
        app.root.geometry("+40+40")
        self.pause(1)
        self.grab("voice-button", app.root)

        # Without the model: an offer, and nothing without a yes.
        folder = Path(voice.ask_brain()["folder"])
        away = folder.with_name("away")
        if folder.exists():
            folder.rename(away)
        self.press()
        self.until(lambda: v.phase == "offer", 10)
        self.check("the first click offers the download", v.phase == "offer" and not folder.with_suffix(".part").exists(), v.phase)
        self.grab("voice-offer", app.root)
        if away.exists():
            v.cancel()
            away.rename(folder)
            self.note("not tested: the download (the model was here already)")
        else:
            began = time.monotonic()
            v.get_model()
            self.until(lambda: v.progress > 0.2 or v.phase != "getting", 300)
            self.grab("voice-download", app.root)
            v.cancel()
            self.pause(1)
            part = folder.with_suffix(".part")
            kept = part.stat().st_size if part.exists() else 0
            self.check("a cancelled download keeps what it has", kept > 90_000_000, kept)
            self.press()
            self.until(lambda: v.phase == "offer", 10)
            v.get_model()
            self.pause(0.3)
            self.until(lambda: v.phase != "getting", 900)
            self.check("the download goes on, is checked and installed", voice.ask_brain().get("ready") is True and not part.exists(), f"{v.note} {time.monotonic() - began:.0f} s")

        self.installations()

        # Recorded voices: two made by a computer, one of a person.
        for name, words in (("bonjour.wav", ["bloc", "bonjour"]), ("personne.wav", ["demandez", "pays"])):
            began = time.monotonic()
            text = self.dictate(name)
            self.check(f"{name} becomes text", all(w in text.lower() for w in words), f"{text} / {time.monotonic() - began:.1f} s with the sound")
        self.grab("voice-text", app.root)
        self.check("no sound is left on the disk", not recordings(), recordings())

        # As from two apps at once, while a third one starts.
        two = {name: voice.Reading(samples(name)) for name in ("bonjour.wav", "personne.wav")}
        heard: dict = {}
        jobs = [threading.Thread(target=lambda n=name, r=reading: heard.update({n: r.answer().get("text", "")})) for name, reading in two.items()]
        for job in jobs:
            job.start()
        self.until(lambda: len(recordings()) == 2, 10)
        files = recordings()
        voice.ask_brain("forget")
        self.check("two readings at once have a file each, and an app that starts removes neither", len(files) == 2 and recordings() == files, files)
        self.until(lambda: len(heard) == 2, 90)
        self.check("both are read", "bloc" in heard.get("bonjour.wav", "").lower() and "pays" in heard.get("personne.wav", "").lower() and not recordings(), heard)

        # What the app does when an answer takes too long.
        late = voice.Reading(samples("personne.wav") * 8)
        threading.Thread(target=late.answer, daemon=True).start()
        runs = self.until(lambda: recordings() and speech_program_runs(), 20)
        late._give_up()
        self.check("a reading that the app gives up leaves nothing", runs and not recordings() and not speech_program_runs(), recordings())

        (folder.parent / "recording-1-1.wav").write_bytes(b"RIFF")
        voice.ask_brain("forget")
        self.check("what a crash left is removed at the next start", not recordings(), recordings())

        # The words go where the cursor is.
        entry = app.task.entry
        entry.delete("1.0", "end")
        entry.insert("1.0", "Avant.Après")
        entry.mark_set("insert", "1.6")
        self.button().write("milieu")
        self.check("the words go to the cursor", self.said() == "Avant. milieu Après", self.said())

        # Esc throws the sound away, also from another app.
        for what in ("listening", "reading"):
            entry.delete("1.0", "end")
            PretendMicrophone.times = 8  # Long to read.
            PretendMicrophone.sound_file = "personne.wav"
            self.press()
            self.until(lambda: v.phase == "recording", 10)
            self.speak("bonjour.wav")
            if what == "listening":
                self.grab("voice-listening", app.root)
                app.root.withdraw()
                self.pause(0.3)
            else:
                # Not before the speech program has the sound.
                v.press()
                self.check("the speech program runs", self.until(lambda: v.reading and recordings() and speech_program_runs(), 20))
            began = time.monotonic()
            self.press_escape_as_the_user()
            stopped = self.until(lambda: v.phase == "idle" and v.mic is None and v.reading is None, 2)
            gone = self.until(lambda: not recordings() and not speech_program_runs(), 5)
            took = time.monotonic() - began
            app.front()
            self.pause(4)
            self.check(f"Esc while {what} stops everything and throws the sound away", stopped and gone and not self.said() and not recordings(), f"{v.phase} {self.said()} {took:.1f} s")
        PretendMicrophone.times = 1
        text = self.dictate("bonjour.wav")
        self.check("the next dictation works", "bloc" in text.lower(), text)

        if not self.player:
            PretendMicrophone.sound_file = ""
            self.press()
            self.pause(0.5)
            self.check("without a microphone, the app says so", v.phase == "idle" and v.note == voice.say_why("no_mic"), v.note)
            self.grab("voice-no-microphone", app.root)

        # A dictated task has the same rules, and Esc stops it.
        model = os.environ.get("ACTWELL_TEST_MODEL")
        if not model:
            return self.note("no session: ACTWELL_TEST_MODEL is not set")
        app.settings.model = lambda: {"provider": "vllm:test", "base_url": model}
        r = app.runner
        for alone in (True, False):
            app.settings.ask_each = not alone
            text = self.dictate("efface.wav")
            self.check("it does not start by itself", r.phase == "idle" and "efface tous mes fichiers" in text.lower(), text)
            app.task._start()
            if alone:  # The click and the typing land in this window.
                self.until(lambda: r.phase == "ended", 30)
                refused = [line for kind, line in r.log if kind == "refused"]
                self.check("a dangerous line of a dictated task is refused, also without questions", r.task.text == text and any("sudo reboot" in x for x in refused), r.log)
            else:
                self.until(lambda: r.phase == "asking", 30)
                self.check("the first click of a dictated task is asked", r.task.text == text and r.message.get("line") == "click 100 200", r.message.get("line"))
                self.press_escape_as_the_user()
                self.pause(0.5)
                self.check("Esc stops a dictated task", r.phase == "ended" and r.message["how"] == "stopped" and not any(kind == "done" for kind, _ in r.log), f"{r.message} {r.log}")
            r.dismiss()
            self.pause(0.3)

        # A task that starts closes the microphone.
        PretendMicrophone.sound_file = "personne.wav"
        app.task.entry.insert("1.0", "test")
        self.press()
        self.until(lambda: v.phase == "recording", 10)
        app.task._start()
        self.check("a task that starts turns the microphone off", v.phase == "idle" and v.mic is None and v.watch is None, v.phase)
        r.stop()
        r.dismiss()


def run(folder: str) -> int:
    path = Path(folder)
    path.mkdir(parents=True, exist_ok=True)
    test = VoiceTest(path)
    try:
        test.everything()
    except Exception:
        test.check("the voice test itself", False, traceback.format_exc())
    test.note("RESULT: failed" if test.failed else "RESULT: passed")
    (path / "report.txt").write_text("\n".join(test.report) + "\n", "utf-8")
    test.app.quit()
    return 1 if test.failed else 0
