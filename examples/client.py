from websockets.sync.client import connect
import json
with connect(input("ws 地址: ") or "ws://127.0.0.1:8765/ws") as ws:
    ws.send(json.dumps({"code":input("配对码: ")}))
    while True:
        print(json.loads(ws.recv(timeout=5)))
