"""Trellis — the home and memory for everything your agents build.

Memory/source layer: publish rich HTML artifacts, auto-ingest + search them,
serve them back to any agent over MCP, and keep them fresh via a refresh hook.
"""
from .core import Trellis

__all__ = ["Trellis"]
__version__ = "0.1.0"
