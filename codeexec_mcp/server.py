"""
CodeExec MCP Server v1.0.0

Exposes the CodeExec API as MCP tools — agents can run Python and JavaScript
in a sandboxed environment and get structured output back.

Usage:
    pip install codeexec-mcp
    # Configure in Claude Desktop:
    # {
    #   "mcpServers": {
    #     "codeexec": {
    #       "command": "uvx",
    #       "args": ["codeexec-mcp"],
    #       "env": {"CODEEXEC_API_KEY": "your-key-here"}
    #     }
    #   }
    # }
"""

from __future__ import annotations

import json
import os
from typing import Any, Optional

import httpx
from mcp.server.fastmcp import FastMCP

# ── Config ────────────────────────────────────────────────────────────────────
API_BASE = os.environ.get("CODEEXEC_API_URL", "https://code-exec-api.rebaselabs.online")
API_KEY = os.environ.get("CODEEXEC_API_KEY", "")
DEFAULT_TIMEOUT = 60.0

mcp = FastMCP(
    "codeexec",
    instructions=(
        "CodeExec lets you run Python and JavaScript code in a secure sandbox. "
        "Use it to perform calculations, transform data, test algorithms, run scripts, "
        "or execute any code that needs to produce a result. "
        "Python sessions allow stateful multi-step execution."
    ),
)

# ── Helpers ───────────────────────────────────────────────────────────────────

def _headers() -> dict[str, str]:
    if not API_KEY:
        raise ValueError(
            "CODEEXEC_API_KEY environment variable is not set. "
            "Get a key at https://code-exec-api.rebaselabs.online"
        )
    return {"X-API-Key": API_KEY, "Content-Type": "application/json"}


async def _post(path: str, body: dict) -> dict:
    async with httpx.AsyncClient(timeout=DEFAULT_TIMEOUT) as client:
        resp = await client.post(f"{API_BASE}{path}", json=body, headers=_headers())
        resp.raise_for_status()
        return resp.json()


async def _delete(path: str) -> dict:
    async with httpx.AsyncClient(timeout=DEFAULT_TIMEOUT) as client:
        resp = await client.delete(f"{API_BASE}{path}", headers=_headers())
        resp.raise_for_status()
        return resp.json()


def _fmt_exec(result: dict) -> str:
    """Format execution result as readable text."""
    lines = []
    if result.get("success") is False or result.get("error"):
        lines.append(f"ERROR: {result.get('error', 'Unknown error')}")
        if result.get("traceback"):
            lines.append(f"\nTraceback:\n{result['traceback']}")
    else:
        stdout = result.get("stdout", "")
        stderr = result.get("stderr", "")
        ret = result.get("return_value")
        if stdout:
            lines.append(f"Output:\n{stdout}")
        if stderr:
            lines.append(f"Stderr:\n{stderr}")
        if ret is not None:
            lines.append(f"Return value: {ret}")
        if not lines:
            lines.append("(no output)")
    if "execution_time_ms" in result:
        lines.append(f"\nExecuted in {result['execution_time_ms']}ms")
    return "\n".join(lines)


# ── Tools ─────────────────────────────────────────────────────────────────────

@mcp.tool()
async def run_python(code: str) -> str:
    """
    Execute Python code in a secure sandbox and return the output.

    Sandbox capabilities:
    - Full math, json, re, statistics, datetime, collections, itertools, decimal
    - No file system, network, or subprocess access (secure by design)
    - 30 second timeout, 50KB output limit
    - Variables from the last expression are automatically returned

    Examples:
    - "import math; print(math.factorial(10))"
    - "data = [1,2,3,4,5]; print(sum(data)/len(data))"
    - "import json; d = {'key': 'value'}; print(json.dumps(d, indent=2))"

    Args:
        code: Python code to execute
    """
    result = await _post("/api/execute/python", {"code": code})
    return _fmt_exec(result)


@mcp.tool()
async def run_javascript(code: str) -> str:
    """
    Execute JavaScript code in a Node.js sandbox and return the output.

    Sandbox capabilities:
    - Full Node.js built-ins: Math, JSON, Date, Buffer, crypto, etc.
    - No fs, http, child_process, or network access (secure by design)
    - 30 second timeout, 50KB output limit
    - console.log() output is captured and returned

    Examples:
    - "console.log(JSON.stringify({hello: 'world'}, null, 2))"
    - "const arr = [1,2,3]; console.log(arr.map(x => x*2))"
    - "const d = new Date(); console.log(d.toISOString())"

    Args:
        code: JavaScript code to execute
    """
    result = await _post("/api/execute/js", {"code": code})
    return _fmt_exec(result)


@mcp.tool()
async def run_batch(
    snippets: list[dict],
) -> str:
    """
    Execute multiple code snippets concurrently and return all results.
    Up to 10 snippets can run in parallel. Much faster than sequential execution.

    Each snippet must have:
    - "code": the code string
    - "language": "python" or "javascript"
    - "id": (optional) label for the result

    Example snippets:
    [
        {"id": "sum", "language": "python", "code": "print(sum(range(100)))"},
        {"id": "sort", "language": "javascript", "code": "console.log([3,1,2].sort())"},
        {"id": "hash", "language": "python", "code": "import hashlib; print(hashlib.md5(b'hello').hexdigest())"}
    ]

    Args:
        snippets: List of code snippets to execute
    """
    result = await _post("/api/execute/batch", {"snippets": snippets})
    if "results" in result:
        parts = []
        for r in result["results"]:
            label = r.get("id") or r.get("index", "?")
            parts.append(f"### [{label}]\n{_fmt_exec(r)}")
        return "\n\n".join(parts)
    return json.dumps(result, indent=2)


@mcp.tool()
async def create_python_session() -> str:
    """
    Create a stateful Python session for multi-step execution.
    Variables, imports, and functions defined in one call persist for subsequent calls.
    Sessions expire after 10 minutes of inactivity.

    Returns a session_id to use with run_in_session and close_session.

    Use this when you need to:
    - Build up data structures step by step
    - Define functions and then call them later
    - Keep intermediate results across multiple code executions
    """
    result = await _post("/api/session/create", {})
    session_id = result.get("session_id") or result.get("id", "")
    return f"Session created. session_id: {session_id}\nExpires after 10 minutes of inactivity."


@mcp.tool()
async def run_in_session(session_id: str, code: str) -> str:
    """
    Execute Python code within a stateful session.
    All variables and definitions from previous calls in this session are available.

    Args:
        session_id: Session ID returned by create_python_session
        code: Python code to execute in the session context
    """
    result = await _post("/api/session/execute", {
        "session_id": session_id,
        "code": code,
    })
    return _fmt_exec(result)


@mcp.tool()
async def close_session(session_id: str) -> str:
    """
    Destroy a Python session and free its resources.
    Always call this when done with a session to free server resources.

    Args:
        session_id: Session ID returned by create_python_session
    """
    result = await _delete(f"/api/session/{session_id}")
    return result.get("message") or "Session closed."


# ── Entry point ───────────────────────────────────────────────────────────────

def main():
    """Run the CodeExec MCP server via stdio transport."""
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
