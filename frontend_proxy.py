"""
Static file server with /api/* proxy to FastAPI backend (port 8000).
Replaces the plain http.server so frontend (8080) can reach the API.
"""
import os, re, argparse
import urllib.request, urllib.error
from http.server import HTTPServer, BaseHTTPRequestHandler
from socketserver import ThreadingMixIn

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
FRONTEND_DIR = SCRIPT_DIR + "/frontend"
BACKEND_HOST = "127.0.0.1"

ap = argparse.ArgumentParser()
ap.add_argument("--port", type=int, default=8080)
ap.add_argument("--backend-port", type=int, default=8000)
args = ap.parse_args()
BACKEND_PORT = args.backend_port
FRONTEND_PORT = args.port


class ProxyHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        print(f"[proxy] {args[0]}")

    def do_GET(self):
        if self.path.startswith("/api/"):
            self.proxy("GET")
        else:
            self.serve_static("GET")

    def do_POST(self):
        if self.path.startswith("/api/"):
            self.proxy("POST")
        else:
            self.serve_static("POST")

    def do_PUT(self):
        if self.path.startswith("/api/"):
            self.proxy("PUT")
        else:
            self.serve_static("PUT")

    def do_DELETE(self):
        if self.path.startswith("/api/"):
            self.proxy("DELETE")
        else:
            self.serve_static("DELETE")

    def proxy(self, method):
        # 去掉 /api 前缀，因为 FastAPI 路由不带 /api
        path = re.sub(r"^/api", "", self.path)
        url = f"http://{BACKEND_HOST}:{BACKEND_PORT}{path}"
        headers = {k: v for k, v in self.headers.items() if k.lower() not in ("host", "connection")}
        body = None
        if method in ("POST", "PUT", "DELETE"):
            content_length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(content_length) if content_length else None

        try:
            req = urllib.request.Request(url, method=method, data=body, headers=headers)
            with urllib.request.urlopen(req, timeout=30) as resp:
                self.send_response(resp.status)
                for k, v in resp.headers.items():
                    if k.lower() not in ("transfer-encoding", "connection"):
                        self.send_header(k, v)
                self.end_headers()
                self.wfile.write(resp.read())
        except urllib.error.HTTPError as e:
            self.send_response(e.code)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(e.read())
        except Exception as ex:
            self.send_response(502)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(f'{{"detail":"Proxy error: {ex}"}}'.encode())

    def serve_static(self, method):
        if method != "GET":
            self.send_response(405)
            self.end_headers()
            return

        path = self.path.split("?")[0]
        if path == "/":
            path = "/index.html"
        file_path = FRONTEND_DIR + path

        if os.path.isfile(file_path):
            ext = os.path.splitext(file_path)[1]
            mime_types = {
                ".html": "text/html",
                ".js": "application/javascript",
                ".css": "text/css",
                ".json": "application/json",
                ".png": "image/png",
                ".jpg": "image/jpeg",
                ".ico": "image/x-icon",
            }
            mime = mime_types.get(ext, "application/octet-stream")
            self.send_response(200)
            self.send_header("Content-Type", mime)
            self.end_headers()
            with open(file_path, "rb") as f:
                self.wfile.write(f.read())
        else:
            self.send_response(404)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(b"<h1>404 Not Found</h1>")


class ThreadedHTTPServer(ThreadingMixIn, HTTPServer):
    daemon_threads = True


if __name__ == "__main__":
    server = ThreadedHTTPServer(("0.0.0.0", FRONTEND_PORT), ProxyHandler)
    print(f"[proxy] Serving on http://0.0.0.0:{FRONTEND_PORT} — API forwarded to :{BACKEND_PORT}")
    server.serve_forever()