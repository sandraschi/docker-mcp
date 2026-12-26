"""MCP tool annotations shared by all docker-mcp tools.

Hosts use these hints to decide when to ask the user, and the web dashboard asks for an
explicit confirmation before it runs a tool marked DESTRUCTIVE.
"""

from __future__ import annotations

READ_ONLY = {"readOnlyHint": True, "destructiveHint": False}
WRITE = {"readOnlyHint": False, "destructiveHint": False}
DESTRUCTIVE = {"readOnlyHint": False, "destructiveHint": True}
