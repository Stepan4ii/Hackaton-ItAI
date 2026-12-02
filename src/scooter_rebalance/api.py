"""HTTP API that solves uploaded benchmarks_v2 scenarios."""

from __future__ import annotations

import argparse
import json
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .model import parse_case
from .solver import solve

MAX_BODY_BYTES = 2 * 1024 * 1024


class SolverHandler(BaseHTTPRequestHandler):
    server_version = "ScooterSolver/1.0"

    def _send(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/api/health":
            self._send(HTTPStatus.OK, {"status": "ok"})
            return
        self._send(HTTPStatus.NOT_FOUND, {"error": "Not found"})

    def do_POST(self):
        if self.path != "/api/solve":
            self._send(HTTPStatus.NOT_FOUND, {"error": "Not found"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = 0
        if length <= 0:
            self._send(HTTPStatus.BAD_REQUEST, {"error": "Expected a JSON request body"})
            return
        if length > MAX_BODY_BYTES:
            self._send(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {"error": "Request body is too large"})
            return
        try:
            data = json.loads(self.rfile.read(length).decode("utf-8-sig"))
            solution, reroutes, report = solve(parse_case(data))
        except json.JSONDecodeError as error:
            self._send(HTTPStatus.BAD_REQUEST, {"error": f"Invalid JSON: {error.msg}"})
            return
        except (ValueError, KeyError, TypeError, AttributeError, OSError) as error:
            self._send(HTTPStatus.UNPROCESSABLE_ENTITY, {"error": str(error)})
            return
        self._send(HTTPStatus.OK, {"solution": solution, "reroutes": reroutes, "report": report})

    def log_message(self, format, *args):
        print(f"{self.address_string()} - {format % args}")


def create_server(host="127.0.0.1", port=8000):
    return ThreadingHTTPServer((host, port), SolverHandler)


def main(argv=None):
    parser = argparse.ArgumentParser(description="HTTP API for the scooter rebalancing solver.")
    parser.add_argument("--host", default="127.0.0.1", help="bind address (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8000, help="port (default: 8000)")
    args = parser.parse_args(argv)
    server = create_server(args.host, args.port)
    print(f"Solver API listening on http://{args.host}:{server.server_port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
