#!/usr/bin/env python3
"""A pretend model server, to try `deskmarshal run` without a key, a model or the internet.

    python3 tools/fake_model.py [PORT]

It listens on this computer only, answers as OpenAI's servers (/v1/chat/completions and /v1/responses),
Claude's (/v1/messages), Gemini's (/v1/models/NAME:streamGenerateContent) and Ollama's (/api/pull) do, a few characters at a time, and always says the same thing: one turn of clicks and
typing, with one dangerous line, then `done`. A model named "missing" answers 404, "broken" fails in
the middle of its reply, "long" is cut at its length limit, "friendly" leaves out the dangerous
line, and "thinker" refuses the setting that makes it think less. The key "wrong" is refused.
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

    def answer(self, status: int, data) -> None:
        text = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(text)))
        self.end_headers()
        self.wfile.write(text)

    def key(self) -> str:
        return self.headers.get("x-api-key") or self.headers.get("x-goog-api-key") or (self.headers.get("authorization") or "").removeprefix("Bearer ")

    def do_GET(self):
        if self.key() == "wrong":
            return self.answer(401, {"error": {"message": f"invalid key {self.key()}"}})
        if self.path.startswith("/v1/models?pageSize"):  # Gemini.
            does = {"supportedGenerationMethods": ["generateContent"]}
            return self.answer(200, {"models": [{"name": "models/gemini-other", **does}, {"name": "models/gemini-3.8-flash", **does}, {"name": "models/text-embedding-9"}]})
        names = ["text-embedding-9", "friendly", "gpt-6-luna", "claude-haiku-5-5", "qwen3-vl:8b"]
        self.answer(200, {"data": [{"id": n} for n in names]})

    def pull(self) -> None:
        self.send_response(200)
        self.send_header("content-type", "application/x-ndjson")
        self.end_headers()
        for i in range(0, 11):
            self.wfile.write(json.dumps({"status": "pulling", "total": 3_300_000_000, "completed": 330_000_000 * i}).encode() + b"\n")
            self.wfile.flush()
            time.sleep(0.05)
        self.wfile.write(b'{"status":"success"}\n')

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["content-length"])))
        if self.path == "/api/pull":
            return self.pull()
        kind = self.path.split("?")[0].rsplit("/", 1)[-1]
        claude, gemini, responses = kind == "messages", kind.endswith(":streamGenerateContent"), kind == "responses"
        model = kind.split(":")[0] if gemini else body["model"]
        body["model"] = model
        # What these two really refuse or need.
        if claude and (self.headers.get("anthropic-version") != "2023-06-01" or not self.headers.get("x-api-key") or "temperature" in body):
            return self.answer(400, {"type": "error", "error": {"type": "invalid_request_error", "message": "bad request for Claude"}})
        if gemini and not self.headers.get("x-goog-api-key"):
            return self.answer(403, {"error": {"code": 403, "message": "no key", "status": "PERMISSION_DENIED"}})
        if "thinker" in model and ("output_config" in body or "thinkingConfig" in body.get("generationConfig", {}) or body.get("reasoning") == {"enabled": False}):
            return self.answer(400, {"error": {"message": "Reasoning is mandatory for this endpoint and cannot be disabled."}})
        if model == "missing" or not (claude or gemini or responses or kind == "completions"):
            return self.answer(404, {"error": {"message": f"model '{model}' not found, key {self.headers.get('authorization')}"}})
        self.send_response(200)
        self.send_header("content-type", "text/event-stream")
        self.end_headers()
        text = reply_to(body)
        if claude:
            self.event({"type": "message_start", "message": {"usage": {"input_tokens": 1}}})
            self.event({"type": "content_block_delta", "delta": {"type": "thinking_delta", "thinking": "hm"}})
        if model == "long":
            text = "click 100 200\npress cmd+shi"
        for i in range(0, len(text), 5):
            piece = text[i : i + 5]
            if claude:
                self.event({"type": "content_block_delta", "delta": {"type": "text_delta", "text": piece}})
            elif gemini:
                self.event({"candidates": [{"content": {"parts": [{"text": "hm", "thought": True}, {"text": piece}]}}]})
            elif responses:
                self.event({"type": "response.output_text.delta", "delta": piece})
            else:
                self.event({"choices": [{"delta": {"content": piece}, "finish_reason": None}]})
            if model == "broken" and i >= 20:
                self.event({"error": {"message": "the model crashed"}})
                return
            time.sleep(0.02)
        if claude:
            self.event({"type": "message_delta", "delta": {"stop_reason": "max_tokens" if model == "long" else "end_turn"}})
            self.event({"type": "message_stop"})
        elif gemini:
            self.event({"candidates": [{"content": {"parts": []}, "finishReason": "MAX_TOKENS" if model == "long" else "STOP"}]})
        elif responses:
            self.event({"type": "response.incomplete" if model == "long" else "response.completed", "response": {}})
        else:
            self.event({"choices": [{"delta": {}, "finish_reason": "length" if model == "long" else "stop"}]})
            self.event("[DONE]")


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    print(f"pretend model on http://127.0.0.1:{port}/v1", flush=True)
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
