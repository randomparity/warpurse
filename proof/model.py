"""A stand-in for the model. It answers Claude Code's requests on this machine and reports a fixed use of tokens, so
nothing is charged. The spec is in specs/epic-8/tasks.md."""

import http.server
import json
import threading

KEY = "made-up-key"  # the only key that Claude Code gets on GitHub's machines
TOKENS = 6500  # what each answer says it wrote. With Claude Code's own price list that's about 7 cents


class Model(http.server.ThreadingHTTPServer):
    """It tells the agent to run a short command, again and again. After some answers it either tells it that the work
    is done, or doesn't answer any more, so that the agent can be killed at its work."""

    daemon_threads = True

    def __init__(self, done=None, silent=None):
        super().__init__(("127.0.0.1", 0), Request)
        self.done, self.silent, self.asked, self.keys = done, silent, 0, set()
        self.lock, self.closed = threading.Lock(), threading.Event()
        self.address = "http://127.0.0.1:%d" % self.server_port
        threading.Thread(target=self.serve_forever, args=(0.05,), daemon=True).start()

    def server_close(self):
        self.closed.set()
        self.shutdown()
        super().server_close()


class Request(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def reply(self, kind, text):
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(text)))
        self.end_headers()
        self.wfile.write(text)

    def do_HEAD(self):
        self.reply("text/plain", b"")

    def do_GET(self):
        self.reply("application/json", b"{}")

    def do_POST(self):
        asked = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        server, model = self.server, asked.get("model")
        if not self.path.startswith("/v1/messages") or "count_tokens" in self.path:
            return self.reply("application/json", b'{"input_tokens": 10}')
        works = any(tool.get("name") == "Bash" for tool in asked.get("tools") or ())
        with server.lock:
            server.keys.add(self.headers.get("X-Api-Key") or self.headers.get("Authorization"))
            server.asked += works  # a request without tools is for a title or the like
            number = server.asked
        if works and server.silent is not None and number > server.silent:
            server.closed.wait()
            return None
        works = works and (server.done is None or number <= server.done)
        use = {"input_tokens": 1000, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0,
               "output_tokens": TOKENS}
        order = {"command": "sleep 1; echo step %d >> steps.txt" % number, "description": "Do the next step"}
        block = {"type": "tool_use", "id": "toolu_%06d" % number, "name": "Bash", "input": order} if works else {
            "type": "text", "text": "ok"}
        told = {"id": "msg_%06d" % number, "type": "message", "role": "assistant", "model": model, "content": [block],
                "stop_reason": "tool_use" if works else "end_turn", "stop_sequence": None, "usage": use}
        if not asked.get("stream"):
            return self.reply("application/json", json.dumps(told).encode())
        start = {**block, "input": {}} if works else {**block, "text": ""}
        delta = {"type": "input_json_delta", "partial_json": json.dumps(order)} if works else {
            "type": "text_delta", "text": "ok"}
        events = (("message_start", {"message": {**told, "content": [], "stop_reason": None,
                                                 "usage": {**use, "output_tokens": 1}}}),
                  ("content_block_start", {"index": 0, "content_block": start}),
                  ("content_block_delta", {"index": 0, "delta": delta}),
                  ("content_block_stop", {"index": 0}),
                  ("message_delta", {"delta": {"stop_reason": told["stop_reason"], "stop_sequence": None},
                                     "usage": {"output_tokens": TOKENS}}),
                  ("message_stop", {}))
        text = "".join("event: %s\ndata: %s\n\n" % (name, json.dumps({"type": name, **more})) for name, more in events)
        return self.reply("text/event-stream", text.encode())
