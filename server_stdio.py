
"""
Run MCP server over stdio (line-delimited JSON-RPC).
This server now:
 - sets a notifier that writes notifications (JSON lines) to stdout
 - registers tools and validates inputs with jsonschema
 - handles streaming tools and forwards their yields as notifications
"""
import sys
import asyncio
import json
from MCP.mcp_core import MCPServer, make_jsonrpc_notification
import MCP.tools as tools

async def write_stdout(obj: dict):
    # Write JSON as single line to stdout and flush.
    sys.stdout.write(json.dumps(obj) + "\n")
    sys.stdout.flush()

def stdio_notifier(payload: dict):
    """
    Called by core to emit outbound notifications.
    payload is expected to be either:
   - a full JSON-RPC notification dict, or
   - a dict payload that we wrap in 'tool.progress' notification.
    """
    # make sure payload is a JSON-RPC notification envelope
    if isinstance(payload, dict) and "jsonrpc" in payload and "method" in payload:
        # directly send
        asyncio.create_task(write_stdout(payload))
    else:
        # wrap into notification
        notification = make_jsonrpc_notification("tool.progress", payload)
        asyncio.create_task(write_stdout(notification))

async def run_stdio():
    server = MCPServer(name="python-mcp-stdio", version="0.2")
    server.set_notifier(stdio_notifier)

    # register tools
    server.register_tool(
        "echo",
        "Repeat the text",
        {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]},
        tools.echo_tool,
    )
    server.register_tool(
        "list_files",
        "List directory contents",
        {"type": "object", "properties": {"path": {"type": "string"}, "max": {"type": "integer"}}},
        tools.list_files_tool,
    )
    server.register_tool(
        "search_in_files",
        "Search for a string inside files",
        {"type": "object", "properties": {"path": {"type": "string"}, "query": {"type": "string"}}},
        tools.search_in_files_tool,
    )
    server.register_tool(
        "long_running",
        "Long running demo that emits progress (streaming)",
        {"type": "object", "properties": {"count_to": {"type": "integer"}, "delay": {"type": "number"}}},
        tools.long_running_tool,
    )

    loop = asyncio.get_running_loop()

    # read line-by-line from stdin, each line a JSON-RPC message
    while server.running:
        line = sys.stdin.readline()
        if not line:
            break
        line = line.strip()
        if not line:
            continue
        try:
            request = json.loads(line)
        except json.JSONDecodeError:
            resp = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}
            await write_stdout(resp)
            continue

        response = await server.handle_request(request)
        await write_stdout(response)

    # cleanup
    sys.exit(0)

if __name__ == "__main__":
    try:
        asyncio.run(run_stdio())
    except KeyboardInterrupt:
        pass
