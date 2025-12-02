
"""
Tools v2: echo, list_files, search_in_files, and long_running (streaming)
The long_running tool demonstrates emitting intermediate progress notifications.
"""
import os
import asyncio
from typing import Dict, Any

async def echo_tool(arguments: Dict[str, Any]) -> Dict[str, Any]:
    text = arguments.get("text", "")
    return {"type": "text", "text": text}


async def list_files_tool(arguments: Dict[str, Any]) -> Dict[str, Any]:
    path = arguments.get("path", ".")
    max_files = int(arguments.get("max", 100))
    try:
        entries = os.listdir(path)
        entries = entries[:max_files]
        files = []
        for e in entries:
            full = os.path.join(path, e)
            files.append({"name": e, "is_dir": os.path.isdir(full), "size": os.path.getsize(full) if os.path.isfile(full) else None})
        return {"type": "list", "path": path, "files": files}
    except Exception as exc:
        return {"type": "error", "message": str(exc)}


async def search_in_files_tool(arguments: Dict[str, Any]) -> Dict[str, Any]:
    path = arguments.get("path", ".")
    query = arguments.get("query", "")
    max_files = int(arguments.get("max_files", 20))
    max_matches = int(arguments.get("max_matches", 50))

    matches = []
    files_checked = 0
    for root, _, files in os.walk(path):
        for fname in files:
            if files_checked >= max_files:
                break
            full = os.path.join(root, fname)
            try:
                with open(full, "r", errors="ignore") as fh:
                    for i, line in enumerate(fh, start=1):
                        if query in line:
                            matches.append({"file": full, "line_number": i, "line": line.strip()})
                            if len(matches) >= max_matches:
                                return {"type": "matches", "matches": matches}
            except Exception:
                pass
            files_checked += 1
        if files_checked >= max_files:
            break

    return {"type": "matches", "matches": matches}


# Demonstration of streaming: async generator that yields progress updates,
# and at the end returns final summary.
async def long_running_tool(arguments: Dict[str, Any], notifier=None):
    """
    Example: counts up to `count_to` sleeping `delay` seconds between steps.
    Yields progress dicts (these are treated as notifications by server).
    Returns final dict as last yielded value too.
    """
    count_to = int(arguments.get("count_to", 5))
    delay = float(arguments.get("delay", 0.5))
    for i in range(1, count_to + 1):
        progress = {"step": i, "total": count_to, "message": f"Progress {i}/{count_to}"}
        # yield progress (server will forward these as tool.progress notifications)
        yield progress
        # also optionally use notifier to send richer notifications (depends on server)
        if notifier:
            # notifier expects a JSON-RPC notification format; but server provides wrapper
            await notifier({"method": "tool.custom_progress", "params": {"step": i, "total": count_to}})
        await asyncio.sleep(delay)
    # final result
    final = {"status": "done", "counted": count_to}
    yield final
