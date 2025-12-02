
"""
MCP WebSocket server updated to support notifications.
Requires `websockets` package.
"""
import asyncio
import json
import logging
from MCP.mcp_core import MCPServer, make_jsonrpc_notification
import MCP.tools as tools

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("mcp.ws")

try:
    import websockets
except Exception as e:
    raise RuntimeError("websockets required, install with: pip install websockets") from e


async def run_ws(host="127.0.0.1", port=8765):
    sm = MCPServer(name="python-mcp-ws", version="0.2")

    # register tools
    sm.register_tool("echo", "Repeat the text", {"type": "object", "properties": {"text": {"type": "string"}}}, tools.echo_tool)
    sm.register_tool("list_files", "List directory contents", {"type": "object", "properties": {"path": {"type": "string"}, "max": {"type": "integer"}}}, tools.list_files_tool)
    sm.register_tool("search_in_files", "Search for a string inside files", {"type": "object", "properties": {"path": {"type": "string"}, "query": {"type": "string"}}}, tools.search_in_files_tool)
    sm.register_tool("long_running", "Long running demo that emits progress (streaming)", {"type": "object", "properties": {"count_to": {"type": "integer"}, "delay": {"type": "number"}}}, tools.long_running_tool)

    async def handler(ws, path):
        logger.info("Client connected")
        # notifier uses ws.send wrapped in json
        async def ws_notifier(payload: dict):
            if isinstance(payload, dict) and "jsonrpc" in payload and "method" in payload:
                await ws.send(json.dumps(payload))
            else:
                await ws.send(json.dumps(make_jsonrpc_notification("tool.progress", payload)))

        sm.set_notifier(ws_notifier)

        try:
            async for message in ws:
                try:
                    request = json.loads(message)
                except json.JSONDecodeError:
                    resp = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}
                    await ws.send(json.dumps(resp))
                    continue

                response = await sm.handle_request(request)
                await ws.send(json.dumps(response))

                if not sm.running:
                    logger.info("Server requested shutdown via MCP; closing connection.")
                    await ws.close()
                    break
        except websockets.exceptions.ConnectionClosed:
            logger.info("Connection closed by client")
        except Exception:
            logger.exception("Error in ws handler")

    logger.info("Starting MCP WebSocket server on %s:%s", host, port)
    async with websockets.serve(handler, host, port):
        while sm.running:
            await asyncio.sleep(0.5)
    logger.info("WebSocket server stopped")


if __name__ == "__main__":
    asyncio.run(run_ws())
