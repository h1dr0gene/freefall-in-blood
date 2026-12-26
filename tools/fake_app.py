#!/usr/bin/env python3
"""A pretend app, to try `deskmarshal session` in a terminal without moving the real mouse.

    python3 tools/fake_app.py ./deskmarshal --image screenshot.png --provider vllm:test --text "say hello"

It prints every step. `--answer no` declines what needs the user, and `--answer ask` asks you.
"""

import argparse
import base64
import json
import struct
import subprocess


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("deskmarshal")
    p.add_argument("--image", required=True)
    p.add_argument("--provider", default="vllm:test")
    p.add_argument("--base-url", default="")
    p.add_argument("--text", default="say hello")
    p.add_argument("--max-turns", type=int, default=6)
    p.add_argument("--answer", choices=["yes", "no", "ask"], default="yes")
    p.add_argument("--automation", default="", help="launch this automation instead of a task")
    p.add_argument("--save", choices=["agent", "code"], help="keep the session as an automation")
    p.add_argument("--name", default="My automation")
    a = p.parse_args()
    picture = open(a.image, "rb").read()
    # A PNG says its size at bytes 16 to 24. Pretend that the display has two pixels per point.
    width, height = struct.unpack(">II", picture[16:24]) if picture[:4] == b"\x89PNG" else (1440, 900)
    brain = subprocess.Popen([a.deskmarshal, "session"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)

    def send(**message) -> None:
        if message["type"] == "did":
            print(json.dumps({"type": "answer", "how": message["how"]}))
        brain.stdin.write(json.dumps(message) + "\n")
        brain.stdin.flush()

    send(type="start", text=a.text, provider=a.provider, base_url=a.base_url, max_turns=a.max_turns, automation=a.automation)
    for line in brain.stdout:
        m = json.loads(line)
        kind = m["type"]
        print(json.dumps(m, ensure_ascii=False))
        if kind == "look":
            image = base64.b64encode(picture).decode()
            send(type="frame", image=image, x=0, y=0, width=width / 2, height=height / 2)
        elif kind == "act":
            if m["outcome"] == "run":
                send(type="did", how="ran")
                continue
            yes = a.answer == "yes" or (a.answer == "ask" and input("allow it? [y/N] ").lower() == "y")
            send(type="did", how="late" if yes else "declined")
        elif kind == "end" and a.save and m.get("can_save"):
            send(type="save", kind=a.save, name=a.name)
        elif kind in ("end", "saved", "not_saved"):
            break
    brain.stdin.close()
    brain.wait()


if __name__ == "__main__":
    main()
