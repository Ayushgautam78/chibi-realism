"""Local server for the web studio.

    python <skill>/web/serve.py [project_dir] [--port 8765]

Serves the studio at http://localhost:8765/ and the project folder at /project/, so open
    http://localhost:8765/?film=/project/film.js
Stills and exports the studio saves land in <project_dir>/out/.  Only files under out/ can be written.
Needs only Python 3 (no packages)."""
import http.server, os, socketserver, sys, urllib.parse

WEB = os.path.dirname(os.path.abspath(__file__))
args = [a for a in sys.argv[1:] if not a.startswith("--")]
PROJECT = os.path.abspath(args[0] if args else os.getcwd())
PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 8765


class Handler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map,
                      ".js": "text/javascript", ".mjs": "text/javascript", ".json": "application/json",
                      ".mp3": "audio/mpeg", ".wav": "audio/wav", ".png": "image/png", ".mp4": "video/mp4"}

    def translate_path(self, path):
        p = urllib.parse.unquote(urllib.parse.urlparse(path).path)
        root, rel = (PROJECT, p[len("/project/"):]) if p.startswith("/project/") else (WEB, p.lstrip("/"))
        full = os.path.abspath(os.path.join(root, rel))
        return full if full.startswith(root) else root

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def do_POST(self):
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        rel = (q.get("path") or [""])[0].replace("\\", "/")
        out_dir = os.path.join(PROJECT, "out")
        full = os.path.abspath(os.path.join(PROJECT, rel))
        if not self.path.startswith("/__save") or not full.startswith(out_dir + os.sep):
            self.send_error(403, "can only write inside the project's out/ folder"); return
        n = int(self.headers.get("Content-Length", 0))
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "wb") as f:
            f.write(self.rfile.read(n))
        self.send_response(200); self.end_headers(); self.wfile.write(b"saved")
        print("saved", full)

    def log_message(self, fmt, *a):
        if "POST" in fmt % a or " 404 " in fmt % a:
            sys.stderr.write(fmt % a + "\n")


if __name__ == "__main__":
    socketserver.ThreadingTCPServer.allow_reuse_address = True
    with socketserver.ThreadingTCPServer(("127.0.0.1", PORT), Handler) as s:
        print(f"studio:  http://localhost:{PORT}/?film=/project/film.js")
        print(f"project: {PROJECT}")
        s.serve_forever()
