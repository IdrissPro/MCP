
import asyncio
import json
import uuid

try:
    import websockets
except Exception:
    raise RuntimeError("Install websockets: pip install websockets")

async def call(ws, method, params=None):
    msg = {"jsonrpc": "2.0", "id": str(uuid.uuid4()), "method": method}
    if params is not None:
        msg["params"] = params
    await ws.send(json.dumps(msg))
    while True:
        resp_raw = await ws.recv()
        resp = json.loads(resp_raw)
        # if notification (no id)
        if "id" not in resp:
            print("NOTIFICATION:", json.dumps(resp, indent=2))
            continue
        return resp

async def main():
    uri = "ws://127.0.0.1:8765"
    async with websockets.connect(uri) as ws:
        r = await call(ws, "initialize")
        print("initialize ->", r)
        r = await call(ws, "list_tools")
        print("list_tools ->", json.dumps(r, indent=2))
        r = await call(ws, "call_tool", {"name": "detect_fraud_for_client", "arguments": {"client_id": "C100011"}})
        print("detect_fraud_for_client ->", json.dumps(r, indent=2))
        r = await call(ws, "shutdown")
        print("shutdown ->", r)

if __name__ == "__main__":
    asyncio.run(main())
