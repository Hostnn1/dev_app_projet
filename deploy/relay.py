"""Mode A sur Docker Desktop. Aucun choix de destination depuis le réseau."""

from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from http.client import HTTPConnection
import json


class Local(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.path != "/api/tags":
            return self.send_error(403)
        self.forward(None)

    def do_POST(self):
        try:
            n = int(self.headers.get("Content-Length", "0"))
            if not 1 <= n <= 262144 or "Transfer-Encoding" in self.headers:
                raise ValueError
            body = self.rfile.read(n)
            value = json.loads(body)
            allowed = {"/api/generate": "qwen2.5:3b", "/api/embed": "bge-m3:latest"}
            if self.path not in allowed or value["model"] != allowed[self.path]:
                raise ValueError
        except (KeyError, TypeError, ValueError):
            return self.send_error(403)
        self.forward(body)

    def forward(self, body):
        upstream = HTTPConnection("host.docker.internal", 11434, timeout=90)
        try:
            upstream.request(
                self.command,
                self.path,
                body,
                headers={"Host": "127.0.0.1:11434", "Content-Type": "application/json"},
            )
            reply = upstream.getresponse()
            data = reply.read(2097153)
            if len(data) > 2097152 or reply.status != 200:
                return self.send_error(502)
        except OSError:
            return self.send_error(503)
        finally:
            upstream.close()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", 11434), Local).serve_forever()
