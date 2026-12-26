"""`actwell voice hear` with a pretend speech program, which is slow: what happens to the sound and to
that program when the user cancels, when the app dies, and when two apps read at once (Linux and Mac).

    python3 tests/hear.py evidence/actwell"""

import json
import os
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path

# As voice/hear.blood says. Empty files of the right size are enough for the pretend program.
MODEL = {"encoder.int8.onnx": 42_455_691, "encoder.int8.weights": 610_897_920, "decoder.int8.onnx": 11_845_274, "joiner.int8.onnx": 6_355_277, "tokens.txt": 93_939}
# It says that it started and which file it was given, then waits for the file `go`.
SLOW = """#!/bin/sh
for last in "$@"; do :; done
ls -l "$last" | cut -c1-10 > "../../../mode"
echo "$$ $last" >> ../../../started
if [ -e ../../../mute ]; then
  echo '{"text": " Bonjour."}'
  exec > /dev/null
  touch ../../../closed
fi
while [ ! -e ../../../go ]; do sleep 0.05; done
[ ! -e ../../../mute ] || exit 0
echo '{"text": " Bonjour."}'
"""
SOUND = struct.pack("<4sI8sIHHIIHH4sI", b"RIFF", 36 + 32000, b"WAVEfmt ", 16, 1, 1, 16000, 32000, 2, 16, b"data", 32000) + struct.pack("<2h", 3000, -3000) * 8000

home = Path(tempfile.mkdtemp())
top = home / ".actwell/voice"
(top / "parakeet-v3").mkdir(parents=True)
for name, size in MODEL.items():
    with open(top / "parakeet-v3" / name, "wb") as f:
        f.truncate(size)
brain = home / "app/brain"
(home / "app/voice").mkdir(parents=True)
shutil.copy(sys.argv[1], brain)
engine = home / "app/voice/sherpa-onnx-offline"
engine.write_text(SLOW)
engine.chmod(0o755)


def voice(*more):
    return json.loads(subprocess.run([brain, "voice", *more], env={"HOME": str(home)}, capture_output=True, timeout=20).stdout)


def hear(sound=SOUND):
    p = subprocess.Popen([brain, "voice", "hear"], env={"HOME": str(home)}, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    p.stdin.write(b"%d\n" % len(sound) + sound)
    p.stdin.flush()
    return p


def started(count):
    """The speech programs that said they started: process and file."""
    file = home / "started"
    until(lambda: file.exists() and len(file.read_text().splitlines()) == count)
    return [(int(a), b) for a, b in (line.split() for line in file.read_text().splitlines())]


def until(ready):
    end = time.monotonic() + 10
    while not ready():
        assert time.monotonic() < end, "it took too long"
        time.sleep(0.01)


def recordings():
    return sorted(f.name for f in top.glob("*.wav"))


def runs(pid):
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False


def again():
    for name in ("started", "go", "mute", "closed"):
        (home / name).unlink(missing_ok=True)


def ok(what):
    print("ok:", what, flush=True)


try:
    # Cancelled while the speech program reads.
    p = hear()
    [(pid, name)] = started(1)
    assert runs(pid) and len(recordings()) == 1 and (home / "mode").read_text().strip() == "-rw-------"
    began = time.monotonic()
    p.stdin.close()
    assert json.loads(p.stdout.read()) == {"why": "cancelled", "detail": ""}
    p.wait(5)
    assert not runs(pid) and not recordings()
    ok(f"a cancelled reading stops the speech program and removes the sound ({time.monotonic() - began:.2f} s)")

    # Cancelled once the speech program closed its output, but did not end.
    again()
    (home / "mute").touch()
    p = hear()
    [(pid, name)] = started(1)
    until((home / "closed").exists)
    time.sleep(0.3)
    assert runs(pid) and len(recordings()) == 1 and p.poll() is None
    began = time.monotonic()
    p.stdin.close()
    assert json.loads(p.stdout.read()) == {"why": "cancelled", "detail": ""}
    p.wait(5)
    assert not runs(pid) and not recordings()
    ok(f"the same when it had already answered, but not ended ({time.monotonic() - began:.2f} s)")
    again()
    (home / "mute").touch()
    p = hear()
    started(1)
    until((home / "closed").exists)
    (home / "go").touch()
    assert json.loads(p.stdout.readline()) == {"text": "Bonjour."}
    p.wait(5)
    assert not recordings()
    ok("an answer counts once the speech program has ended")

    # A fresh one works, although the app keeps the input open.
    again()
    (home / "go").touch()
    p = hear()
    assert json.loads(p.stdout.readline()) == {"text": "Bonjour."}
    p.wait(5)
    assert not recordings()
    ok("the next reading works, and its sound is removed")

    # The app is killed: the system closes its end.
    again()
    app = subprocess.Popen([sys.executable, "-c", "import subprocess, sys, time\nb = sys.stdin.buffer.read()\np = subprocess.Popen(sys.argv[1:], stdin=subprocess.PIPE)\np.stdin.write(b)\np.stdin.flush()\ntime.sleep(60)", brain, "voice", "hear"],
                           env={"HOME": str(home)}, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL)
    app.stdin.write(b"%d\n" % len(SOUND) + SOUND)
    app.stdin.close()
    [(pid, name)] = started(1)
    app.send_signal(signal.SIGKILL)
    app.wait()
    until(lambda: not runs(pid) and not recordings())
    ok("when the app is killed, the speech program stops and the sound is removed")

    # Two apps at once, and a third that starts.
    again()
    one, two = hear(), hear()
    both = started(2)
    assert both[0][1] != both[1][1] and len(recordings()) == 2
    assert voice("forget") == {"forgot": "nothing"} and len(recordings()) == 2
    ok("two readings have a file each, and an app that starts removes neither")
    one.stdin.close()
    one.wait(5)
    assert len(recordings()) == 1
    (home / "go").touch()
    assert json.loads(two.stdout.readline()) == {"text": "Bonjour."}
    two.wait(5)
    assert not recordings()
    ok("cancelling one leaves the other alone")

    # What a crash of this program itself leaves.
    again()
    p = hear()
    [(pid, name)] = started(1)
    p.kill()
    p.wait()
    assert len(recordings()) == 1
    os.kill(pid, signal.SIGKILL)
    assert voice("forget") == {"forgot": "yes"} and not recordings()
    ok("what a crash left is removed at the next start")

    # Not whole, or not a sound: nothing is written, nothing runs.
    again()
    p = subprocess.Popen([brain, "voice", "hear"], env={"HOME": str(home)}, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    out, _ = p.communicate(b"%d\n" % len(SOUND) + SOUND[:1000])
    assert out == b"" and not recordings()
    for size, why in ((b"0", "bad_sound"), (b"x", "bad_sound"), (b"99999999", "long")):
        p = subprocess.Popen([brain, "voice", "hear"], env={"HOME": str(home)}, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        out, _ = p.communicate(size + b"\n")
        assert json.loads(out)["why"] == why
    assert not (home / "started").exists() and not recordings()
    ok("a sound that is not whole is not read")

    # Nobody cancels, and the speech program never ends, with its output open or closed.
    again()
    open_, began = hear(), time.monotonic()
    started(1)
    (home / "mute").touch()
    closed = hear()
    both = started(2)
    until((home / "closed").exists)
    for p in (open_, closed):
        assert json.loads(p.stdout.readline())["why"] == "failed"
        p.wait(5)
    assert not recordings() and not any(runs(pid) for pid, _ in both) and 85 < time.monotonic() - began < 100
    ok(f"a speech program that hangs is stopped, and the sound removed ({time.monotonic() - began:.0f} s)")
finally:
    shutil.rmtree(home, ignore_errors=True)
