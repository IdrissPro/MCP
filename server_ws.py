"""
server_ws.py

WebSocket MCP server for financial AI tools.
- Supports JSON-RPC 2.0
- Streams notifications (progress updates from tools)
- Registers all financial tools via tools_registry
- Handles multiple concurrent agent connections
"""

import asyncio
import websockets
import json
import logging

from mcp_core import MCPServer, make_jsonrpc_notification
from tools import register_finance_tools

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("server_ws")

# Server configuration
HOST = "localhost"
PORT = 8765


# -------------------------------------------------------------------------
# WebSocket handler
# -------------------------------------------------------------------------
async def handle_ws(websocket, path, server: MCPServer):
    """
    Handle a single WebSocket connection.
    Receive JSON-RPC messages, dispatch to MCPServer, and send back responses.
    """

    async def notifier(message: dict):
        """Send MCP notifications to the connected agent."""
        try:
            await websocket.send(json.dumps(message))
        except Exception as e:
            logger.exception(f"Notifier failed: {e}")

    server.set_notifier(notifier)

    logger.info(f"New connection: {websocket.remote_address}")

    try:
        async for message in websocket:
            try:
                request = json.loads(message)
            except json.JSONDecodeError:
                error_msg = make_jsonrpc_notification("error", {"message": "Invalid JSON"})
                await websocket.send(json.dumps(error_msg))
                continue

            response = await server.handle_request(request)
            await websocket.send(json.dumps(response))

            # if shutdown requested, break loop
            if not server.running:
                logger.info("Server shutdown requested.")
                break

    except websockets.ConnectionClosed:
        logger.info(f"Connection closed: {websocket.remote_address}")
    except Exception as e:
        logger.exception(f"WebSocket handler error: {e}")


# -------------------------------------------------------------------------
# Main entry point
# -------------------------------------------------------------------------
async def main():
    """
    Start the MCP WebSocket server and register tools.
    """
    server = MCPServer(name="finance-mcp-server", version="0.3")
    register_finance_tools(server)

    logger.info(f"Starting WebSocket MCP server on ws://{HOST}:{PORT}")
    async with websockets.serve(lambda ws, path: handle_ws(ws, path, server), HOST, PORT):
        await asyncio.Future()  # run forever


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Server stopped manually.")

