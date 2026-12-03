"""HTTP API that solves uploaded benchmarks_v2 scenarios."""

from __future__ import annotations

import argparse
import json
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .model import parse_case
from .solver import solve
from .stress import stress_test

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

    def _read_json(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = 0
        if length <= 0:
            self._send(HTTPStatus.BAD_REQUEST, {"error": "Expected a JSON request body"})
            return None
        if length > MAX_BODY_BYTES:
            self._send(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {"error": "Request body is too large"})
            return None
        try:
            return json.loads(self.rfile.read(length).decode("utf-8-sig"))
        except json.JSONDecodeError as error:
            self._send(HTTPStatus.BAD_REQUEST, {"error": f"Invalid JSON: {error.msg}"})
            return None

    def do_GET(self):
        if self.path == "/api/health":
            self._send(HTTPStatus.OK, {"status": "ok"})
            return
        self._send(HTTPStatus.NOT_FOUND, {"error": "Not found"})

    def do_POST(self):
        if self.path == "/api/solve":
            data = self._read_json()
            if data is None:
                return
            try:
                solution, reroutes, report = solve(parse_case(data))
            except (ValueError, KeyError, TypeError, AttributeError, OSError) as error:
                self._send(HTTPStatus.UNPROCESSABLE_ENTITY, {"error": str(error)})
                return
            self._send(HTTPStatus.OK, {"solution": solution, "reroutes": reroutes, "report": report})
            return

        if self.path == "/api/stress":
            data = self._read_json()
            if data is None:
                return
            try:
                if not isinstance(data, dict):
                    raise ValueError("Expected a JSON object with case and at_minute")
                case_data = data.get("case")
                at_minute = data.get("at_minute")
                if not isinstance(case_data, dict):
                    raise ValueError("Expected a scenario object in 'case'")
                if type(at_minute) not in (int, float):
                    raise ValueError("Expected a numeric 'at_minute'")
                report = stress_test(parse_case(case_data), float(at_minute))
            except (ValueError, KeyError, TypeError, AttributeError, OSError) as error:
                self._send(HTTPStatus.UNPROCESSABLE_ENTITY, {"error": str(error)})
                return
            self._send(HTTPStatus.OK, report)
            return

        self._send(HTTPStatus.NOT_FOUND, {"error": "Not found"})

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
