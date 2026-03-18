# CodeExec MCP Server

**Sandboxed code execution for AI agents — via MCP.**

AI agents can't run code themselves. [CodeExec API](https://code-exec-api.rebaselabs.online) gives them a secure Python and JavaScript sandbox. This MCP server makes those tools available to any Claude, ChatGPT, or MCP-compatible agent.

## Tools

| Tool | Description |
|------|-------------|
| `run_python` | Execute Python in a secure sandbox |
| `run_javascript` | Execute JavaScript/Node.js in a sandbox |
| `run_batch` | Run multiple snippets concurrently (up to 10) |
| `create_python_session` | Create a stateful session for multi-step Python |
| `run_in_session` | Run code in an existing session (variables persist) |
| `close_session` | Destroy a session and free resources |

## Installation

```bash
pip install codeexec-mcp
# or with uv:
uv tool install codeexec-mcp
```

## Claude Desktop Configuration

```json
{
  "mcpServers": {
    "codeexec": {
      "command": "uvx",
      "args": ["codeexec-mcp"],
      "env": {
        "CODEEXEC_API_KEY": "your-api-key-here"
      }
    }
  }
}
```

## Usage Examples

```
"Calculate the SHA-256 hash of the string 'hello world'"
→ run_python("import hashlib; print(hashlib.sha256(b'hello world').hexdigest())")

"Run this data analysis: compute mean, std, and quartiles of [12,45,3,89,23,67,34,55]"
→ run_python("import statistics; data=[...]; print(statistics.mean(data), ...)")

"Test if this regex pattern matches these 10 strings"
→ run_batch([{"language": "python", "code": "..."}, ...])

"Build a function, test it with several inputs, then benchmark it"
→ create_python_session() → run_in_session(fn def) → run_in_session(tests) → close_session()
```

## Environment Variables

| Variable | Required | Description |
|----------|----------|-------------|
| `CODEEXEC_API_KEY` | Yes | Your CodeExec API key |
| `CODEEXEC_API_URL` | No | Override API URL (default: https://code-exec-api.rebaselabs.online) |

## License

MIT
