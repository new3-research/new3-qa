import argparse
import json
import sqlite3
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from indexer import DB, ROOT, build, revision
from qa import ask


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlsplit(self.path)
        if url.path == "/api/search":
            args = parse_qs(url.query)
            q = args.get('q',[''])[0].strip()
            mode = args.get('mode',['全部'])[0]
            if not q or len(q)>150 or mode not in ('全部','理论','人物','梗','折棒','原片'):
                return self.send_error(400)
            data = ask(q, mode)
        elif url.path == "/api/stats":
            data = self.server.stats
        elif url.path in ("/","/app.js","/style.css"):
            file = "index.html" if url.path=="/" else url.path[1:]
            mime = {"index.html":"text/html","style.css":"text/css","app.js":"text/javascript"}
            return self.respond((ROOT/"web"/file).read_bytes(),mime[file])
        else:
            return self.send_error(404)
        self.respond(json.dumps(data,ensure_ascii=False).encode(),"application/json")

    def respond(self, content, mime):
        self.send_response(200)
        self.send_header("Content-Type",mime+"; charset=utf-8")
        self.send_header("Content-Length",str(len(content)))
        self.send_header("Content-Security-Policy","default-src 'self'; base-uri 'none'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(content)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument('--port',type=int,default=8765)
    args = parser.parse_args()
    stats = {}
    if DB.exists():
        with closing(sqlite3.connect(DB)) as c:
            stats = json.loads(c.execute("select value from meta").fetchone()[0])
    if stats.get("rev")!=revision() or DB.stat().st_mtime < (ROOT/"indexer.py").stat().st_mtime:
        stats = build()
    with ThreadingHTTPServer(("127.0.0.1",args.port),Handler) as app:
        app.stats = stats
        print(f"新三问道 http://127.0.0.1:{app.server_port}",flush=True)
        app.serve_forever()
