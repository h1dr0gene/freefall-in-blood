"""Posts events as if the user's own mouse and keyboard had made them, and knows what is down."""


class Refused(Exception):
    """The computer did not take an event."""


class Poster:
    """Used from one thread at a time. `device` does the work: see windows.py and linux.py."""

    def __init__(self, device):
        self.device = device
        # What is down now. A key keeps its stroke, in case the keyboard layout changes meanwhile.
        self.keys: list = []
        self.button = None

    def post(self, e: dict) -> None:
        kind = e["kind"]
        place = (e["x"], e["y"]) if "x" in e else None
        if kind in ("mouse_move", "mouse_drag"):
            self.device.move(place)
        elif kind == "mouse_down":
            if place:
                self.device.move(place)
            self.button = e.get("button", "left")
            self.device.press(self.button, True)
        elif kind == "mouse_up":
            if place:
                self.device.move(place)
            self.device.press(e.get("button", "left"), False)
            self.button = None
        elif kind == "scroll":
            if place:
                self.device.move(place)
            self.device.scroll(e.get("dx", 0), e.get("dy", 0))
        elif kind == "key_down":
            stroke = self.device.stroke(e["key"])
            self.keys.append((e["key"], stroke))
            self.device.key(stroke, True)
        elif kind == "key_up":
            stroke = next((s for name, s in reversed(self.keys) if name == e["key"]), None) or self.device.stroke(e["key"])
            self.device.key(stroke, False)
            self.keys = [k for k in self.keys if k[0] != e["key"]]
        elif kind == "unicode":
            self.device.type(e["text"])
        else:
            raise Refused(f"unknown event {kind}")

    def release_all(self) -> None:
        """Let go of everything that is still down, whatever the brain was doing."""
        button, keys = self.button, self.keys
        self.button, self.keys = None, []
        jobs = [lambda: self.device.press(button, False)] if button else []
        jobs += [lambda s=s: self.device.key(s, False) for _, s in reversed(keys)]
        for job in jobs:
            try:
                job()
            except Refused:
                pass
