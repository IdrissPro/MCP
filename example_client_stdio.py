
"""
Client that launches server_stdio.py as a subprocess and communicates via STDIN/STDOUT.
It handles:
 - sending JSON-RPC requests (line-delimited)
 - reading responses (line-delimited)
 - handling notifications (lines without "id")
"""
import asyncio
import json
import uuid
import sys
import os

PY = sys.executable
SERVER_SCRIPT = os.path.join(os.path.dirname(__file__), "server_stdio.py")

async def read_stdout(reader: asyncio.StreamReader):
    while True:
        line = await reader.readline()
        if not line:
            break
        try:
            obj = json.loads(line.decode().strip())
        except Exception:
            print("Non-json line:", line)
            continue

        if "id" not in obj:
            # notification
            print("[NOTIFICATION]", json.dumps(obj, indent=2))
        else:
            print("[RESPONSE]", json.dumps(obj, indent=2))

async def send_request(writer: asyncio.StreamWriter, method: str, params=None):
    req = {"jsonrpc": "2.0", "id": str(uuid.uuid4()), "method": method}
    if params is not None:
        req["params"] = params
    data = (json.dumps(req) + "\n").encode()
    writer.write(data)
    await writer.drain()

async def main():
    proc = await asyncio.create_subprocess_exec(PY, SERVER_SCRIPT,
                                                stdin=asyncio.subprocess.PIPE,
                                                stdout=asyncio.subprocess.PIPE,
                                                stderr=asyncio.subprocess.PIPE)

    # tasks to read stdout and stderr
    reader_task = asyncio.create_task(read_stdout(proc.stdout))

    # send initialize
    await send_request(proc.stdin, "initialize")
    await asyncio.sleep(0.1)

    # list tools
    await send_request(proc.stdin, "list_tools")
    await asyncio.sleep(0.1)

    # call long_running tool (this will produce notifications)
    await send_request(proc.stdin, "call_tool", {"name": "long_running", "arguments": {"count_to": 5, "delay": 0.2}})

    # give it time to run and deliver notifications (in real clients you'd wait for response id)
    await asyncio.sleep(2.0)

    # call shutdown
    await send_request(proc.stdin, "shutdown")

    # wait for process to exit
    try:
        await asyncio.wait_for(proc.wait(), timeout=3.0)
    except asyncio.TimeoutError:
        proc.kill()
    await reader_task

if __name__ == "__main__":
    asyncio.run(main())
