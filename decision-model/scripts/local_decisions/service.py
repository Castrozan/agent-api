import json
import queue
import socket
import threading
from collections.abc import Callable
from concurrent.futures import Future
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from local_decisions.questions import DecisionRequest, InvalidRequest, read_request

MAXIMUM_BODY_BYTES = 1024 * 1024
DECISIONS_PATH = "/v1/decisions"

Work = queue.Queue[tuple[DecisionRequest, Future]]


class DecisionsServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, listener: socket.socket, work: Work):
        super().__init__(listener.getsockname(), DecisionsHandler, bind_and_activate=False)
        self.socket.close()
        self.socket = listener
        self.work = work


class DecisionsHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    disable_nagle_algorithm = True
    server: DecisionsServer

    def do_HEAD(self):
        self.send_response(200)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_POST(self):
        try:
            request = read_request(self.body())
        except (InvalidRequest, ValueError) as error:
            return self.reply(400, {"error": {"message": str(error)}})
        decided = Future()
        self.server.work.put((request, decided))
        try:
            self.reply(200, decided.result())
        except Exception as error:
            self.reply(500, {"error": {"message": f"{type(error).__name__}: {error}"}})

    def body(self) -> object:
        length = int(self.headers.get("Content-Length") or 0)
        if length > MAXIMUM_BODY_BYTES:
            self.close_connection = True
            raise InvalidRequest(f"the body must be at most {MAXIMUM_BODY_BYTES} bytes")
        content = self.rfile.read(length)
        if self.path != DECISIONS_PATH:
            raise InvalidRequest(f"the only address is {DECISIONS_PATH}")
        return json.loads(content)

    def reply(self, status: int, payload: dict):
        content = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def log_message(self, format, *arguments):
        pass


def serve(
    listener: socket.socket,
    load_decide: Callable[[], Callable[[DecisionRequest], dict]],
    idle_seconds: float,
):
    work: Work = queue.Queue()
    server = DecisionsServer(listener, work)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    decide = load_decide()
    while True:
        try:
            request, decided = work.get(timeout=idle_seconds)
        except queue.Empty:
            return
        try:
            decided.set_result(decide(request))
        except Exception as error:
            decided.set_exception(error)
