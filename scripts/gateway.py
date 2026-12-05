import json
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Lock, Thread
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


@contextmanager
def model_gateway(config, upstream, key, mock):
    evidence = {"requests": [], "budget_exhausted": False}
    lock = Lock()
    opener = build_opener(NoRedirect())

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def send_error_body(self, status, message):
            data = json.dumps({"error": {"message": message}}).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_POST(self):
            if self.path != "/v1/chat/completions" or self.headers.get("Authorization") != "Bearer local-pi":
                return self.send_error_body(403, "Unexpected local gateway route or caller")
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= 4 * 1024 * 1024:
                    raise ValueError
                payload = json.loads(self.rfile.read(length))
                if (payload["model"] != config["model"] or payload["stream"] is not True
                        or not isinstance(payload["messages"], list)):
                    raise ValueError
            except (ValueError, TypeError, KeyError):
                return self.send_error_body(400, "Expected streaming chat request for the pinned model")

            with lock:
                if len(evidence["requests"]) >= config["max_requests"]:
                    evidence["budget_exhausted"] = True
                    return self.send_error_body(429, "Benchmark request budget exhausted")
                entry = {"number": len(evidence["requests"]) + 1, "status": "in_progress"}
                evidence["requests"].append(entry)

            payload.pop("store", None)
            limits = [payload.pop(field, None) for field in ("max_tokens", "max_completion_tokens")]
            payload["max_completion_tokens"] = min(
                [config["max_completion_tokens"]] + [n for n in limits if type(n) is int and n > 0]
            )
            payload["stream_options"] = {"include_usage": True}
            payload.update(config["request_overrides"])
            entry["max_completion_tokens"] = payload["max_completion_tokens"]
            if mock is not None:
                try:
                    chunks = mock(payload, entry["number"])
                    self.stream(chunks, entry)
                except (AssertionError, KeyError, ValueError) as error:
                    entry["status"] = "mock_contract_error"
                    entry["mock_check"] = str(error)
                    self.send_error_body(500, "Mock request contract did not match")
                return

            request = Request(upstream, json.dumps(payload).encode(), headers={
                "Authorization": f"Bearer {key}", "Content-Type": "application/json",
                "Accept": "text/event-stream", "Accept-Encoding": "identity",
            })
            try:
                response = opener.open(request, timeout=min(90, config["timeout_seconds"]))
            except HTTPError as error:
                entry["status"] = error.code
                error.close()
                return self.send_error_body(502, f"Provider returned HTTP {error.code}")
            except (URLError, OSError):
                entry["status"] = "connection_error"
                return self.send_error_body(502, "Could not connect to the configured provider")
            with response:
                if response.headers.get_content_type() != "text/event-stream":
                    entry["status"] = "unexpected_content_type"
                    return self.send_error_body(502, "Provider did not return a streaming response")
                self.stream(response, entry, status=response.status)

        def stream(self, chunks, entry, status=200):
            entry["status"] = status
            try:
                self.send_response(status)
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()
                for line in chunks:
                    self.wfile.write(line)
            except OSError:
                entry["status"] = "stream_interrupted"

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}/v1", evidence
        finally:
            server.shutdown()
            thread.join()
