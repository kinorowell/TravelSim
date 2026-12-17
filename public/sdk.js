export class TravelSim extends EventTarget {
  constructor(url='ws://127.0.0.1:8765/ws',code=''){
    super()
    this.url=url
    this.code=code
    this.watchers=new Map()
    this.id=0
    this.status='offline'
  }
  emit(type,detail){this.dispatchEvent(new CustomEvent(type,{detail}))}
  connect(){
    this.disconnect()
    const socket=this.socket=new WebSocket(this.url)
    this.status='connecting'
    const arm=()=>{
      clearTimeout(this.timeout)
      this.timeout=setTimeout(()=>{if(socket===this.socket){this.clear();socket.close()}},5000)
    }
    arm()
    socket.onopen=()=>socket.send(JSON.stringify({code:this.code}))
    socket.onmessage=e=>{
      if(socket!==this.socket)return
      const p=JSON.parse(e.data)
      if(p.type!=='location'||p.version!=='1.0'||!p.isSimulated)return
      arm()
      const prev=this.position
      this.position=p
      this.status=p.running?'running':'paused'
      if(!prev)this.emit('connect',p)
      if(prev?.running!==p.running)this.emit(p.running?'resume':'pause',p)
      this.watchers.forEach(fn=>fn(p))
    }
    socket.onclose=e=>{
      if(socket!==this.socket)return
      this.clear(e.code)
      if(this.socket===socket&&![4001,4003,1000].includes(e.code))this.retry=setTimeout(()=>this.connect(),1500)
    }
  }
  clear(reason){
    clearTimeout(this.timeout)
    this.position=null
    if(this.status!=='offline'){
      this.status='offline'
      this.emit('disconnect',reason)
    }
  }
  disconnect(){
    clearTimeout(this.retry)
    const s=this.socket
    this.socket=null
    s?.close()
    this.clear(1000)
  }
  getCurrentPosition(){return this.position??null}
  getSimulatedTime(){return this.position?.simulatedTime??null}
  getStatus(){return this.status}
  watchPosition(fn){this.watchers.set(++this.id,fn);return this.id}
  clearWatch(id){this.watchers.delete(id)}
}

