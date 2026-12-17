import {TravelSim} from './sdk.js'
export function source(realPosition,render,clearSimulation){
  let sim=null
  function stop(){
    const old=sim
    sim=null
    old?.disconnect()
    clearSimulation()
  }
  return {
    simulate(url,code){
      stop()
      const client=sim=new TravelSim(url,code)
      client.addEventListener('disconnect',()=>{if(sim===client)stop()})
      client.watchPosition(p=>{
        if(p.coordinateSystem!=='GCJ-02'){ stop(); return }
        render({lng:p.longitude,lat:p.latitude,at:Date.now()},'模拟定位',p.sessionId)
      })
      client.connect()
    },
    stop,
    position(){
      if(!sim)return realPosition()
      const p=sim.getCurrentPosition()
      return p?{lng:p.longitude,lat:p.latitude,at:Date.parse(p.sentAt)}:null
    },
    now(){return sim?Date.parse(sim.getSimulatedTime()):Date.now()},
    allowProductionWrite(){return !sim}
  }
}
