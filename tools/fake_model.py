#!/usr/bin/env python3
"""A pretend model server, to try `deskmarshal run` without a key, a model or the internet.

    python3 tools/fake_model.py [PORT]

It listens on this computer only, answers /v1/chat/completions and /v1/responses as OpenAI's
servers do, a few characters at a time, and always says the same thing: one turn of clicks and
typing, with one dangerous line, then `done`. A model named "missing" answers 404, "broken" fails in
the middle of its reply, "long" is cut at its length limit, and "friendly" leaves out the dangerous
line.
"""

import json
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

FIRST = 'click 100 200\ntype "bonjour"\ntype "sudo reboot"\npress return\n'
LAST = 'done "all set"'
SKILL = "## Steps\n\n1. Click the text field.\n\n## How to know it worked\n\nThe text is there.\n\n## If something goes wrong\n\nStop and say so.\n"


def reply_to(body: dict) -> str:
    if "You write a skill" in json.dumps(body):
        return SKILL
    if body["model"] == "friendly" and "Confirmed commands: click" in json.dumps(body):
        return LAST if 'type \\"bonjour' in json.dumps(body) else 'type "bonjour"'
    return LAST if "Confirmed commands: click" in json.dumps(body) else FIRST


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def event(self, data) -> None:
        text = data if isinstance(data, str) else json.dumps(data)
        self.wfile.write(f"data: {text}\n\n".encode())
        self.wfile.flush()

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["content-length"])))
        model = body["model"]
        responses = self.path == "/v1/responses"
        if model == "missing" or (not responses and self.path != "/v1/chat/completions"):
            error = json.dumps({"error": {"message": f"model '{model}' not found, key {self.headers.get('authorization')}"}})
            self.send_response(404)
            self.send_header("content-type", "application/json")
            self.send_header("content-length", str(len(error)))
            self.end_headers()
            self.wfile.write(error.encode())
            return
        self.send_response(200)
        self.send_header("content-type", "text/event-stream")
        self.end_headers()
        text = reply_to(body)
        if model == "long":
            text = "click 100 200\npress cmd+shi"
        for i in range(0, len(text), 5):
            piece = text[i : i + 5]
            if responses:
                self.event({"type": "response.output_text.delta", "delta": piece})
            else:
                self.event({"choices": [{"delta": {"content": piece}, "finish_reason": None}]})
            if model == "broken" and i >= 20:
                self.event({"error": {"message": "the model crashed"}})
                return
            time.sleep(0.02)
        if responses:
            self.event({"type": "response.incomplete" if model == "long" else "response.completed", "response": {}})
        else:
            self.event({"choices": [{"delta": {}, "finish_reason": "length" if model == "long" else "stop"}]})
            self.event("[DONE]")


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    print(f"pretend model on http://127.0.0.1:{port}/v1", flush=True)
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
