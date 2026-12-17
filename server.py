import asyncio, base64, json, os, secrets, socket, sys, time, webbrowser
from pathlib import Path
from urllib.request import urlopen
from urllib.parse import urlencode
from datetime import datetime, timezone
import uvicorn, qrcode
from qrcode.image.svg import SvgPathImage
from fastapi import FastAPI, Request, WebSocket, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from engine import Engine, Scene

root=Path(__file__).resolve().parent
home=Path(sys.executable).parent if getattr(sys,"frozen",False) else root
cfg=home/"config.json"
config=json.loads(cfg.read_text("utf-8-sig")) if cfg.exists() else {}
engine=Engine(Scene.model_validate_json((root/"examples/chengdu.json").read_text("utf-8-sig")))
app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
remote=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
clients={}
events=[]
lan=None
hz=5
seq=0
session=secrets.token_hex(8)
clock=time.monotonic
last=lease=expiry=0
code=""
frame={}

def log(msg):
    events.insert(0,time.strftime("%H:%M:%S ")+msg)
    del events[30:]

def tick():
    global last
    now=clock()
    if engine.running:
        dt=(now-last)*engine.scene.scale
        if engine.manual and engine.power and now>lease:
            active=max(0,lease-last)*engine.scene.scale
            engine.advance(active)
            dt-=active
            engine.power=0
        engine.advance(dt)
    last=now

async def feed():
    global seq,frame
    while True:
        tick()
        seq+=1
        frame=dict(version="1.0",type="location",sessionId=session,sequence=seq,isSimulated=True,
            sentAt=datetime.now(timezone.utc).isoformat(),**engine.state())
        for ws,q in list(clients.values()):
            if q.full(): q.get_nowait()
            q.put_nowait(frame)
        await asyncio.sleep(1/hz)

@app.websocket("/ws")
@remote.websocket("/ws")
async def receive(ws:WebSocket):
    await ws.accept()
    key=secrets.token_hex(5)
    try:
        auth=await asyncio.wait_for(ws.receive_json(),5)
        if not isinstance(auth,dict) or clock()>=expiry or auth.get("code")!=code:
            return await ws.close(4001)
        q=asyncio.Queue(1)
        clients[key]=(ws,q)
        log("设备接入 "+key)
        while True:
            await asyncio.wait_for(ws.send_json(await q.get()),3)
    except Exception:
        pass
    finally:
        if clients.pop(key,None): log("设备离开 "+key)

@remote.get("/receiver.html")
async def receiver():
    return FileResponse(root/"web/receiver.html")
@remote.get("/sdk.js")
async def sdk():
    return FileResponse(root/"web/sdk.js")

def bind(ip,port):
    sock=socket.socket()
    try: sock.bind((ip,port))
    except OSError: sock.bind((ip,0))
    return sock

def serve(api,sock):
    server=uvicorn.Server(uvicorn.Config(api,log_level="warning",ws="websockets-sansio",
        ws_ping_interval=5,ws_ping_timeout=5,ws_max_size=4096,timeout_graceful_shutdown=1))
    return server,asyncio.create_task(server.serve(sockets=[sock]))

def ips():
    import ipaddress
    return [a for a in socket.gethostbyname_ex(socket.gethostname())[2]
        if ipaddress.ip_address(a).is_private and not a.startswith(("127.","169.254."))]

@app.middleware("http")
async def local(req:Request,call_next):
    from fastapi.responses import Response
    if req.headers.get("host")!=address or req.headers.get("origin","http://"+address)!="http://"+address:
        return Response(status_code=403)
    res=await call_next(req)
    res.headers["Cache-Control"]="no-store"
    res.headers["X-Frame-Options"]="DENY"
    return res

@app.get("/api")
async def status():
    return dict(**engine.state(),trail=engine.trail,clients={k:w.client.host for k,(w,_) in clients.items()},
        events=events,lan=lanAddress,code=code if expiry>clock() else "",ttl=max(0,int(expiry-clock())),hz=hz,
        index=engine.i,reverse=engine.path[0] is not engine.scene.points[0])

@app.get("/init")
async def init():
    return dict(scene=engine.scene,ips=ips(),amap=bool(config.get("amapKey")),
        tiles=config.get("tiles"),attribution=config.get("attribution"),tileCrs=config.get("tileCrs"))

@app.post("/command")
async def command(data:dict,request:Request):
    global engine,lease,code,expiry,hz,lan,lanAddress,session
    if request.headers.get("origin")!="http://"+address: raise HTTPException(403)
    op=data["op"]
    tick()
    try:
        if op=="load":
            candidate=Engine(Scene.model_validate(data["scene"]))
            engine=candidate
            session=secrets.token_hex(8)
            engine.running=data.get("play",False)
        elif op=="play":
            if engine.done: engine=Engine(engine.scene)
            engine.running=True
        elif op=="pause":
            engine.running=False
            engine.power=0
        elif op=="steer":
            engine.steer(data["x"],data["y"],data["boost"])
            lease=clock()+0.8
            return
        elif op=="skip":
            seconds=min(86400,max(0,float(data["seconds"])))
            if engine.scene.repeat!="once" and engine.length and seconds*engine.scene.speed/3.6>engine.length*10000:
                raise ValueError()
            engine.advance(seconds)
        elif op=="settings":
            s=engine.scene
            engine.scene=Scene.model_validate({**s.model_dump(),**{k:data[k] for k in ("scale","speed","mode")}})
            hz=max(1,min(20,int(data["hz"])))
        elif op=="pair":
            code=secrets.token_hex(5)
            expiry=clock()+120
            url="http://"+(lanAddress or address)+"/receiver.html#"+code
            return dict(qr=base64.b64encode(qrcode.make(url,image_factory=SvgPathImage).to_string()).decode())
        elif op=="kick":
            if data["id"] in clients: await clients[data["id"]][0].close(4003)
        elif op=="lan":
            expiry=0
            if lan:
                lan.should_exit=True
                lan=None
                lanAddress=""
                expiry=0
            else:
                ip=data["ip"]
                if ip not in ips(): raise ValueError()
                sock=bind(ip,8766)
                lanAddress=f"{ip}:{sock.getsockname()[1]}"
                lan,_=serve(remote,sock)
        elif op=="quit":
            main.should_exit=True
        else: raise ValueError()
        log(op)
    except (ValueError,KeyError,TypeError,OSError):
        raise HTTPException(400,"参数错误，请检查坐标、时间或网络")

@app.post("/map")
def amap(data:dict,request:Request):
    if request.headers.get("origin")!="http://"+address: raise HTTPException(403)
    def query(path,**args):
        url="https://restapi.amap.com/"+path+"?"+urlencode(dict(key=config["amapKey"],**args))
        with urlopen(url,timeout=8) as res: return json.load(res)
    try:
        if "keyword" in data:
            return [dict(name=p["name"],x=float(p["location"].split(",")[0]),y=float(p["location"].split(",")[1]))
                for p in query("v3/place/text",keywords=data["keyword"])["pois"] if p.get("location")]
        mode=data["mode"]
        if mode not in ("walking","driving","bicycling"): raise ValueError()
        route=query("v5/direction/"+mode,origin=data["a"],destination=data["b"],show_fields="polyline")
        return [dict(x=float(x),y=float(y)) for step in route["route"]["paths"][0]["steps"]
            for x,y in (p.split(",") for p in step["polyline"].split(";"))]
    except Exception:
        raise HTTPException(400,"高德请求失败，请检查网络、配额及 Web 服务 Key")

app.mount("/",StaticFiles(directory=root/"web",html=True))
async def run():
    global address,main,lanAddress
    sock=bind("127.0.0.1",8765)
    address="127.0.0.1:"+str(sock.getsockname()[1])
    lanAddress=""
    main,task=serve(app,sock)
    producer=asyncio.create_task(feed())
    while not main.started and not task.done(): await asyncio.sleep(.05)
    print("http://"+address,flush=True)
    if "--test" not in sys.argv: webbrowser.open("http://"+address)
    await task
    if lan:
        lan.should_exit=True
        await asyncio.sleep(.3)
    producer.cancel()

if __name__=="__main__":
    asyncio.run(run())


