#!/usr/bin/env python3
"""Trellis web app (human read path) — stdlib http.server.

Routes:
  GET  /                  library (list + search box)
  GET  /search?q=         search results page
  GET  /a/<id>            artifact viewer (sandboxed iframe -> /raw)
  GET  /raw/<id>          the artifact HTML, served with sandboxing CSP headers
  GET  /snapshot/<id>     Tier-2 signed data snapshot (JSON) for live artifacts
  POST /publish           publish an artifact (JSON body)
  POST /refresh/<id>      run the refresh hook -> new version

Run: TRELLIS_HOME=/path python3 web.py [port]

Security note: /raw is the artifact render path. In production these are served
from a SEPARATE ORIGIN (*.usercontent.host); here we approximate isolation with a
strict CSP + sandboxed iframe so artifact JS can't touch the Trellis app or reach
the network.
"""
from __future__ import annotations

import html as H
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from trellis import Trellis

T = Trellis()

PAGE_CSS = """
<style>
 body{font:15px/1.5 -apple-system,Segoe UI,Roboto,sans-serif;margin:0;background:#0b0d12;color:#e6e8ee}
 .wrap{max-width:900px;margin:0 auto;padding:24px}
 a{color:#9fb4ff;text-decoration:none} a:hover{text-decoration:underline}
 .row{background:#141822;border:1px solid #222838;border-radius:10px;padding:12px 14px;margin:8px 0;display:flex;justify-content:space-between;align-items:center}
 .muted{color:#8b91a1;font-size:12px}
 input[type=text]{width:100%;padding:10px;border-radius:8px;border:1px solid #2a3146;background:#0f131b;color:#e6e8ee}
 .tag{background:#222a3a;color:#9fb4ff;border-radius:6px;padding:1px 8px;font-size:11px;margin-left:6px}
 .btn{background:#2747d0;color:#fff;border:0;border-radius:8px;padding:7px 12px;cursor:pointer;font-size:13px}
 iframe{width:100%;height:78vh;border:1px solid #222838;border-radius:10px;background:#fff}
 h1{font-size:20px}
</style>
"""


def page(title, body):
    return (f"<!doctype html><meta charset=utf-8><title>{H.escape(title)}</title>"
            f"{PAGE_CSS}<div class=wrap>{body}</div>").encode()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):  # quiet
        pass

    def _send(self, code, body, ctype="text/html; charset=utf-8", extra=None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if isinstance(body, str):
            body = body.encode()
        self.wfile.write(body)

    # ---- GET --------------------------------------------------------------
    def do_GET(self):
        u = urlparse(self.path)
        path = u.path
        if path == "/":
            return self._home()
        if path == "/search":
            q = parse_qs(u.query).get("q", [""])[0]
            return self._search(q)
        if path.startswith("/a/"):
            return self._view(path[3:])
        if path.startswith("/raw/"):
            return self._raw(path[5:])
        if path.startswith("/snapshot/"):
            return self._snapshot(path[10:])
        return self._send(404, page("404", "<h1>not found</h1>"))

    def _home(self):
        rows = "".join(
            f"<div class=row><div><a href='/a/{a['id']}'>{H.escape(a['title'])}</a>"
            f"<span class=muted> · {H.escape(a['folder'])} · v{a['version']}</span>"
            + "".join(f"<span class=tag>{H.escape(t)}</span>" for t in a['tags'])
            + f"</div><form method=post action='/refresh/{a['id']}'>"
              f"<button class=btn>refresh</button></form></div>"
            for a in T.list_artifacts()
        )
        body = (
            "<h1>Trellis — memory library</h1>"
            "<form action=/search><input type=text name=q placeholder='search your memory…'></form>"
            f"<p class=muted>{len(T.list_artifacts())} artifacts</p>{rows or '<p>empty</p>'}"
        )
        self._send(200, page("Trellis", body))

    def _search(self, q):
        results = T.search_memory(q, k=20)
        rows = "".join(
            f"<div class=row><div><a href='/a/{r['id']}'>{H.escape(r['title'])}</a>"
            f"<div class=muted>{H.escape(r['snippet'])}</div></div>"
            f"<span class=muted>bm25 {r['score']}</span></div>"
            for r in results
        )
        body = (f"<h1>search: {H.escape(q)}</h1><a href=/>← library</a>"
                f"<p class=muted>{len(results)} results</p>{rows or '<p>no matches</p>'}")
        self._send(200, page("search", body))

    def _view(self, aid):
        art = T.get_artifact(aid)
        if not art:
            return self._send(404, page("404", "<h1>not found</h1>"))
        body = (
            f"<a href=/>← library</a><h1>{H.escape(art['title'])}</h1>"
            f"<p class=muted>v{art['version']} · {H.escape(art['folder'])} · "
            f"manifest: {H.escape(json.dumps(art['manifest'].get('source',{})))}</p>"
            f"<form method=post action='/refresh/{aid}'><button class=btn>refresh</button></form>"
            f"<iframe sandbox='allow-scripts' src='/raw/{aid}'></iframe>"
        )
        self._send(200, page(art["title"], body))

    def _raw(self, aid):
        art = T.get_artifact(aid)
        if not art:
            return self._send(404, "not found", "text/plain")
        # strict-ish CSP: no external requests; isolate from the app.
        csp = "default-src 'none'; style-src 'unsafe-inline'; img-src data:; script-src 'unsafe-inline'"
        self._send(200, art["html"], "text/html; charset=utf-8",
                   {"Content-Security-Policy": csp, "X-Frame-Options": "SAMEORIGIN"})

    def _snapshot(self, aid):
        """Tier-2: serve the persisted data snapshot. In prod this is a signed,
        expiring URL to a static object — no DB reachable from the browser."""
        art = T.get_artifact(aid)
        if not art or art.get("data") is None:
            return self._send(404, json.dumps({"error": "no snapshot"}), "application/json")
        self._send(200, json.dumps(art["data"]), "application/json",
                   {"Cache-Control": "max-age=30"})

    # ---- POST -------------------------------------------------------------
    def do_POST(self):
        u = urlparse(self.path)
        if u.path == "/publish":
            return self._publish()
        if u.path.startswith("/refresh/"):
            return self._refresh(u.path[len("/refresh/"):])
        return self._send(404, page("404", "<h1>not found</h1>"))

    def _body_json(self):
        n = int(self.headers.get("Content-Length", 0) or 0)
        if not n:
            return {}
        return json.loads(self.rfile.read(n).decode())

    def _publish(self):
        d = self._body_json()
        out = T.publish_artifact(
            html=d["html"], title=d.get("title", "Untitled"),
            tags=d.get("tags"), folder=d.get("folder", ""),
            manifest=d.get("manifest"), artifact_id=d.get("id"))
        self._send(200, json.dumps(out), "application/json")

    def _refresh(self, aid):
        try:
            out = T.refresh_artifact(aid)
        except Exception as e:
            return self._send(303, "", extra={"Location": "/"})
        # redirect back to viewer
        self._send(303, "", extra={"Location": f"/a/{aid}"})


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"Trellis web on http://127.0.0.1:{port}  (TRELLIS_HOME={T.home})")
    srv.serve_forever()


if __name__ == "__main__":
    main()
