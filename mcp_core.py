
"""
MCP core server primitives v2:
- JSON-RPC 2.0 helpers
- MCPServer: register tools with optional JSON Schema input validation
- Supports tools that are:
    * sync function -> returns dict
    * async function -> returns dict
    * async generator -> yields intermediate notifications (dict), final yielded value considered last result
- Tools may optionally accept a `notifier` keyword argument (callable) to push notifications
"""
import asyncio
import json
import logging
import inspect
from typing import Any, Callable, Dict, Optional
from jsonschema import validate as jsonschema_validate, ValidationError

logger = logging.getLogger("mcp")
logging.basicConfig(level=logging.INFO)


def make_jsonrpc_response(id_, result=None):
    return {"jsonrpc": "2.0", "id": id_, "result": result}


def make_jsonrpc_error(id_, code, message, data=None):
    err = {"jsonrpc": "2.0", "id": id_, "error": {"code": code, "message": message}}
    if data is not None:
        err["error"]["data"] = data
    return err


def make_jsonrpc_notification(method, params=None):
    msg = {"jsonrpc": "2.0", "method": method}
    if params is not None:
        msg["params"] = params
    return msg


class MCPServer:
    """
    MCPServer holds registered tools and dispatch logic.
    register_tool(name, description, input_schema, fn)
    - input_schema: JSON Schema (dict) or None
    - fn: callable that receives arguments dict. If it accepts 'notifier' kwarg, server will pass a notifier callable.
          If fn is an async generator, it can yield dicts as streaming updates.
    """

    def __init__(self, name: str = "python-mcp-server", version: str = "0.2"):
        self.name = name
        self.version = version
        self.tools: Dict[str, Dict[str, Any]] = {}
        self.running = True

        # notifier callback: must be set by transport layer (stdio/ws) so core can send notifications
        # Format: notifier(message_dict) -> None/awaitable
        self._notifier: Optional[Callable[[Dict[str, Any]], Any]] = None

    def set_notifier(self, notifier: Callable[[Dict[str, Any]], Any]):
        """Transport layer should set a notifier to deliver outbound notifications."""
        self._notifier = notifier

    def register_tool(self, name: str, description: str, input_schema: Optional[dict], fn: Callable):
        self.tools[name] = {
            "name": name,
            "description": description,
            "input_schema": input_schema or {},
            "callable": fn,
        }
        logger.info("Registered tool: %s", name)

    async def _maybe_call_tool(self, tool_fn, arguments: dict):
        """
        Handles calling the tool. Supports:
         - sync function -> run_in_executor
         - async function -> await
         - async generator -> iterate and send notifications for yielded items (if notifier set)
        If the tool accepts a 'notifier' kwarg, pass a function that wraps self._notifier.
        """
        # prepare a notifier wrapper
        async def async_notify(payload: dict):
            if self._notifier is None:
                logger.debug("No notifier set; skipping notify payload=%s", payload)
                return
            try:
                maybe_await = self._notifier(payload)
                if asyncio.iscoroutine(maybe_await):
                    await maybe_await
            except Exception:
                logger.exception("Notifier threw an exception")
            
        def sync_notify(payload: dict):
            # provide a synchronous notifier fallback for sync tools
            if self._notifier is None:
                return
            try:
                res = self._notifier(payload)
                if asyncio.iscoroutine(res):
                    # schedule in event loop
                    asyncio.create_task(res)
            except Exception:
                logger.exception("Notifier (sync) threw an exception")

        # detect whether tool_fn expects 'notifier' kwarg via introspection? Simpler: always pass notifier kwargs;
        # python will error for unexpected kwarg in sync functions that don't accept it. To avoid that, attempt call with
        # notifier in kwargs for coroutine/generator; for sync call run in executor without notifier.

        if inspect.isasyncgenfunction(tool_fn):
            # async generator: iterate and treat yields as notifications or interim results.
            gen = tool_fn(arguments, notifier=async_notify) if _accepts_param(tool_fn, "notifier") else tool_fn(arguments)
            last_result = None
            async for item in gen:
                # each yielded item is considered a notification (or interim), we forward with appropriate method
                # We'll send a "tool.progress" notification with the content
                notif = make_jsonrpc_notification("tool.progress", item)
                await async_notify(notif)  # notify transport
                last_result = item
            return last_result
        
        elif inspect.iscoroutinefunction(tool_fn):
            # async function
            if _accepts_param(tool_fn, "notifier"):
                return await tool_fn(arguments, notifier=async_notify)
            else:
                return await tool_fn(arguments)
        else:
            # sync function -> run in executor
            loop = asyncio.get_running_loop()
            if _accepts_param(tool_fn, "notifier"):
                # wrap notifier to sync
                return await loop.run_in_executor(None, lambda: tool_fn(arguments, notifier=sync_notify))
            else:
                return await loop.run_in_executor(None, lambda: tool_fn(arguments))


    async def handle_request(self, request: dict) -> dict:
        """
        Handle JSON-RPC request and return response.
        Enhanced:
         - validate params against input_schema via jsonschema
         - support call_tool streaming and notifier passing
        """
        try:
            # envelope validation
            if "jsonrpc" not in request or request.get("jsonrpc") != "2.0":
                return make_jsonrpc_error(request.get("id"), -32600, "Invalid JSON-RPC envelope")

            method = request.get("method")
            id_ = request.get("id")
            params = request.get("params", {})

            logger.debug("Received method=%s id=%s params=%s", method, id_, params)

            if method == "initialize":
                result = {
                    "name": self.name,
                    "version": self.version,
                    "capabilities": {
                        "tools": True,
                        "streaming": True,
                    },
                }
                return make_jsonrpc_response(id_, result)

            elif method == "list_tools":
                tools_desc = []
                for t in self.tools.values():
                    tools_desc.append(
                        {
                            "name": t["name"],
                            "description": t["description"],
                            "input_schema": t["input_schema"],
                        }
                    )
                return make_jsonrpc_response(id_, {"tools": tools_desc})

            elif method == "call_tool":
                name = params.get("name")
                arguments = params.get("arguments", {})

                if name not in self.tools:
                    return make_jsonrpc_error(id_, -32001, f"Tool not found: {name}")

                tool = self.tools[name]

                # validate arguments against schema if provided
                schema = tool.get("input_schema") or {}
                if schema:
                    try:
                        jsonschema_validate(instance=arguments, schema=schema)
                    except ValidationError as ve:
                        return make_jsonrpc_error(id_, -32602, "Invalid params", {"validation_error": str(ve)})

                # call tool and capture result; tool can emit notifications via notifier
                try:
                    tool_result = await self._maybe_call_tool(tool["callable"], arguments)
                except Exception as e:
                    logger.exception("Tool execution error")
                    return make_jsonrpc_error(id_, -32002, "Tool execution error", {"exception": str(e)})

                # Wrap the result in MCP-friendly wrapper
                return make_jsonrpc_response(id_, {"content": tool_result})

            elif method == "shutdown":
                self.running = False
                return make_jsonrpc_response(id_, {"status": "shutting_down"})

            else:
                return make_jsonrpc_error(id_, -32601, "Method not found")

        except Exception as e:
            logger.exception("Error handling request")
            return make_jsonrpc_error(request.get("id"), -32000, "Server error", {"exception": str(e)})


def _accepts_param(fn, param_name: str) -> bool:
    """Helper: detect if callable accepts param_name (positional/keyword)."""
    import inspect

    try:
        sig = inspect.signature(fn)
        for p in sig.parameters.values():
            if p.name == param_name:
                return True
        return False
    except Exception:
        return False

