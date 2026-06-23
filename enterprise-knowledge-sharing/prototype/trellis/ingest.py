"""Ingestion: turn an artifact (or, later, any source) into searchable text.

Extracts the human-visible text from HTML (dropping script/style) plus title,
tags and a manifest summary. Stdlib only (html.parser, no bs4).
"""
from __future__ import annotations

from html.parser import HTMLParser

# Container tags whose text we drop. Only tags that always carry a closing tag —
# void elements like <meta>/<link> must NOT be here or depth tracking never resets.
_SKIP = {"script", "style", "noscript"}


class _TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self._skip_depth = 0
        self.parts: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag in _SKIP:
            self._skip_depth += 1
        # title attributes / alt text are useful signal
        for k, v in attrs:
            if k in ("alt", "title", "aria-label") and v:
                self.parts.append(v)

    def handle_endtag(self, tag):
        if tag in _SKIP and self._skip_depth:
            self._skip_depth -= 1

    def handle_data(self, data):
        if self._skip_depth == 0:
            s = data.strip()
            if s:
                self.parts.append(s)


def html_to_text(html: str) -> str:
    p = _TextExtractor()
    try:
        p.feed(html)
    except Exception:
        pass
    return " ".join(p.parts)


def manifest_summary(manifest: dict) -> str:
    """Flatten the data manifest into a few searchable words (kind, source, template)."""
    if not manifest:
        return ""
    bits = [manifest.get("kind", "")]
    src = manifest.get("source", {}) or {}
    bits += [src.get("type", ""), src.get("query", ""), src.get("url", "")]
    rnd = manifest.get("render", {}) or {}
    bits += [rnd.get("template_id", "")]
    return " ".join(b for b in bits if b)


def build_index_text(title: str, tags: list, folder: str, html: str, manifest: dict) -> str:
    """The single searchable text blob for a version."""
    return " \n ".join(filter(None, [
        title,
        " ".join(tags or []),
        folder,
        html_to_text(html),
        manifest_summary(manifest),
    ]))
