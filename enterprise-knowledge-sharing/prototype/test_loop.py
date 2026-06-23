#!/usr/bin/env python3
"""Runnable tests for the Trellis loop. Stdlib unittest, no external deps.

Covers:
  - publish → ingest → FTS search
  - versioning (same id, new version, stable URL)
  - refresh hook: source.type=query (deterministic, no model)
  - refresh hook: source.type=http (server-side fetch from a local server)
  - the MCP server over stdio (real JSON-RPC handshake via subprocess)

Run: python3 test_loop.py
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from trellis import Trellis  # noqa: E402
import sample_agent as agent  # noqa: E402


class TestCore(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp(prefix="trellis_t_")
        self.T = Trellis(self.home)

    def tearDown(self):
        self.T.close()

    def test_publish_and_search(self):
        r = self.T.publish_artifact(**agent.make_task_board(
            "Acme launch", [{"text": "Draft pricing page", "done": False}]))
        self.assertEqual(r["version"], 1)
        hits = self.T.search_memory("pricing")
        self.assertTrue(any(h["id"] == r["id"] for h in hits),
                        "published artifact must be findable by its content")

    def test_versioning_stable_url(self):
        r1 = self.T.publish_artifact(**agent.make_task_board("P", [{"text": "a"}]))
        r2 = self.T.publish_artifact(
            **{**agent.make_task_board("P", [{"text": "a"}, {"text": "b"}]),
               "artifact_id": r1["id"]})
        self.assertEqual(r1["id"], r2["id"])
        self.assertEqual(r2["version"], 2)
        self.assertEqual(r1["url"], r2["url"])  # stable URL across versions
        # old version still retrievable (nothing silently deleted)
        self.assertIsNotNone(self.T.get_artifact(r1["id"], version=1))

    def test_refresh_query_source_is_living(self):
        self.T.publish_artifact(**agent.make_task_board("T1", [{"text": "task one"}]))
        d = self.T.publish_artifact(**agent.make_memory_dashboard("Live", query="task"))
        self.T.refresh_artifact(d["id"])
        cards_before = self.T.get_artifact(d["id"])["data"]["items"]
        # grow the library, refresh again -> more items
        self.T.publish_artifact(**agent.make_task_board("T2", [{"text": "task two"}]))
        out = self.T.refresh_artifact(d["id"])
        cards_after = self.T.get_artifact(d["id"])["data"]["items"]
        self.assertGreater(len(cards_after), len(cards_before),
                           "living dashboard must reflect new memory after refresh")
        self.assertEqual(out["url"], d["url"])  # same URL

    def test_refresh_http_source_serverside(self):
        # a local server stands in for an external data source
        payload = {"title": "From HTTP", "tasks": [
            {"text": "fetched server-side", "done": True}]}

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps(payload).encode())

        srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{srv.server_address[1]}/data"

        manifest = {
            "kind": "republish", "title": "HTTP artifact",
            "source": {"type": "http", "url": url},
            "render": {"template_id": "task_board_v1"},
        }
        r = self.T.publish_artifact(html="<html>seed</html>", title="HTTP artifact",
                                    manifest=manifest)
        self.T.refresh_artifact(r["id"])
        srv.shutdown()
        html = self.T.get_artifact(r["id"])["html"]
        self.assertIn("fetched server-side", html,
                      "http refresh must fetch data server-side and re-render")


class TestMCPServer(unittest.TestCase):
    """Drive the real MCP server over stdio with JSON-RPC."""

    def setUp(self):
        self.home = tempfile.mkdtemp(prefix="trellis_mcp_")
        env = dict(os.environ, TRELLIS_HOME=self.home)
        self.p = subprocess.Popen(
            [sys.executable, os.path.join(HERE, "mcp_server.py")],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, env=env, text=True, bufsize=1)

    def tearDown(self):
        try:
            self.p.stdin.close()
        except Exception:
            pass
        self.p.terminate()
        try:
            self.p.wait(timeout=5)
        except Exception:
            self.p.kill()
        if self.p.stdout:
            self.p.stdout.close()

    def _rpc(self, method, params=None, mid=1, notify=False):
        msg = {"jsonrpc": "2.0", "method": method}
        if not notify:
            msg["id"] = mid
        if params is not None:
            msg["params"] = params
        self.p.stdin.write(json.dumps(msg) + "\n")
        self.p.stdin.flush()
        if notify:
            return None
        return json.loads(self.p.stdout.readline())

    def test_handshake_and_tool_roundtrip(self):
        init = self._rpc("initialize", {"protocolVersion": "2025-06-18",
                                        "capabilities": {}}, mid=1)
        self.assertEqual(init["result"]["serverInfo"]["name"], "trellis")
        self._rpc("notifications/initialized", notify=True)

        tools = self._rpc("tools/list", mid=2)
        names = {t["name"] for t in tools["result"]["tools"]}
        self.assertEqual(names, {"search_memory", "get_artifact",
                                 "publish_artifact", "refresh_artifact"})

        # publish via MCP
        pub = self._rpc("tools/call", {
            "name": "publish_artifact",
            "arguments": {"html": "<h1>MCP made this</h1><p>quarterly revenue report</p>",
                          "title": "Q3 report", "tags": ["finance"]}}, mid=3)
        out = json.loads(pub["result"]["content"][0]["text"])
        self.assertEqual(out["version"], 1)

        # search via MCP finds it
        srch = self._rpc("tools/call", {
            "name": "search_memory", "arguments": {"query": "revenue"}}, mid=4)
        hits = json.loads(srch["result"]["content"][0]["text"])
        self.assertTrue(any(h["id"] == out["id"] for h in hits))

        # resources list + read
        res = self._rpc("resources/list", mid=5)
        uris = [r["uri"] for r in res["result"]["resources"]]
        self.assertIn(f"trellis://artifact/{out['id']}", uris)
        read = self._rpc("resources/read",
                         {"uri": f"trellis://artifact/{out['id']}"}, mid=6)
        self.assertIn("MCP made this", read["result"]["contents"][0]["text"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
