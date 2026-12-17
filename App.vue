<script setup lang="ts">
import {ref,computed,onMounted} from 'vue'
import L from 'leaflet'
import {Navigation,Play,Pause,RotateCcw,PanelLeft,LocateFixed,Plus,Minus,Sun,Moon,Radio,Settings,Search,Trash2,Save,FolderOpen,Download,Upload,X,FastForward,Route,MapPin,Power,Maximize,Footprints,Bike,Car} from 'lucide-vue-next'
import {places,convert,schematic,encode,decode,type Scene,type Point} from './geo'
import sample from './examples/chengdu.json'
const storage=localStorage,hostName=location.host
const s=ref<Scene>(JSON.parse(JSON.stringify(sample))),d=ref<any>({}),cfg=ref<any>({}),left=ref(innerWidth>760),panel=ref(''),dark=ref(localStorage.theme==='dark'),follow=ref(false),tool=ref('浏览'),search=ref(''),hits=ref<Point[]>([]),ip=ref(''),qr=ref(''),error=ref(''),format=ref('json'),skip=ref(10),speedList=['静止','慢走','步行','快走','骑行','公交','汽车','地铁'],saved=ref<Record<string,Scene>>(JSON.parse(localStorage.scenes||'{}')),file=ref<HTMLInputElement>(),offset=ref([0,0]),router=ref('walking')
const source=ref('osm'),mapStatus=ref('')
const pts=computed(()=>s.value.points)
const base=computed(()=>source.value==='offline'?'GCJ-02':source.value==='custom'?(cfg.value.tileCrs||'WGS-84'):'WGS-84')
let tiles:L.TileLayer|undefined, sketch:L.LayerGroup, slow:number
function refreshSketch(){
 if(source.value!=='offline')return
 const visible=map.getZoom()>=15&&map.getBounds().intersects([[30.651,104.041],[30.671,104.069]])
 if(visible)sketch.addTo(map)
 else sketch.remove()
 mapStatus.value=visible?'成都局部示意，非实测道路':'离线坐标网格 · 可切换在线地图'
}
function basemap(next:string){
 const center=map.getCenter(),old=base.value
 clearTimeout(slow)
 tiles?.remove()
 tiles?.off()
 tiles=undefined
 sketch.remove()
 source.value=next
 storage.basemap=next
 const q=convert({x:center.lng,y:center.lat},old,base.value)
 map.setView([q.y,q.x],map.getZoom(),{animate:false})
 draw()
 void poll()
 if(next==='offline'){refreshSketch();return}
 const osm=next==='osm'
 const layer=L.tileLayer(osm?'https://tile.openstreetmap.org/{z}/{x}/{y}.png':cfg.value.tiles,{
  maxZoom:21,maxNativeZoom:osm?19:21,keepBuffer:1,updateWhenIdle:true,
  attribution:osm?'&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap contributors</a>':cfg.value.attribution
 })
 tiles=layer
 layer.on('loading',()=>{
  mapStatus.value='底图加载中…'
  clearTimeout(slow)
  slow=window.setTimeout(()=>mapStatus.value='底图响应较慢，请检查网络',9000)
 })
 layer.on('load',()=>{
  clearTimeout(slow)
  const imgs=Array.from(layer.getContainer()!.querySelectorAll('img'))
  mapStatus.value=imgs.some(i=>i.complete&&!i.naturalWidth)?'部分底图加载失败':''
  if(!imgs.some(i=>i.naturalWidth))mapStatus.value='底图不可用，请检查网络或切换离线'
 })
 layer.addTo(map)
}
let map:L.Map,marker:L.Marker,route:L.Polyline,trail:L.Polyline,pins:L.LayerGroup
const ll=(p:Point)=>{const q=convert(p,s.value.crs,base.value);return L.latLng(q.y,q.x)}
const fmt=(n:number)=>n>=1000?(n/1000).toFixed(2)+' km':Math.round(n||0)+' m'
const label=computed(()=>d.value.done?'已到达':!d.value.running?'已暂停':d.value.wait?'停留 '+Math.ceil(d.value.wait)+' s':d.value.manual?'手动控制':'模拟中')
async function api(url:string,data?:any){
 const res=await fetch('/'+url,data?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)}:{})
 const j=await res.json()
 if(!res.ok)throw Error(j.detail||'请求失败')
 return j
}
let queue=Promise.resolve(),polling=false
function cmd(op:string,data:any={}){
 const body=JSON.parse(JSON.stringify({op,...data}))
 queue=queue.then(async()=>{
 const r=await api('command',body)
 if(op==='pair')qr.value=r.qr
 if(op==='lan')qr.value=''
 if(op==='quit'){document.body.innerText='TravelSim 已退出，可以关闭窗口。';return}
 if(op==='load')draw()
 await poll()
 }).catch(async e=>{error.value=e.message;if(op==='load'){s.value=(await api('init')).scene;draw()}})
 return queue
}
function fit(){follow.value=false;map.fitBounds(L.latLngBounds(pts.value.map(ll)),{padding:[65,65],maxZoom:17,animate:false})}
function draw(){
 pins.clearLayers()
 pts.value.forEach((p,i)=>{
 if(i&&i<pts.value.length-1&&!p.wait&&!p.name&&pts.value.length>40)return
 const end=i===pts.value.length-1
 const icon=L.divIcon({className:'pin '+(end?'end':''),html:!i?'起':end?'终':String(i),iconSize:[24,24]})
 L.marker(ll(p),{icon,draggable:true}).addTo(pins).on('dragend',e=>{
 const v=e.target.getLatLng();Object.assign(p,convert({x:v.lng,y:v.lat},base.value,s.value.crs));load()
 })
 })
}
async function poll(){
 if(polling)return
 polling=true
 try{
 const a=await api('api');d.value=a
 const pos=ll({x:a.longitude,y:a.latitude})
 marker.setLatLng(pos)
 marker.getElement()!.firstElementChild!.setAttribute('style','transform:rotate('+a.heading+'deg)')
 if(follow.value)map.panTo(pos,{animate:false})
 const path=pts.value.slice()
 if(s.value.repeat==='loop')path.push(path[0])
 if(a.reverse)path.reverse()
 route.setLatLngs(a.manual?path.map(ll):[pos,...path.slice(a.index+1).map(ll)])
 trail.setLatLngs(a.trail.map(([y,x]:number[])=>ll({x,y})))
 }catch{error.value='无法读取模拟状态，请检查服务'}finally{polling=false}
}
async function load(play=false,center=false){
 await cmd('load',{scene:s.value,play})
 if(center)fit()
}
function edit(p:Point,add=false){
 if(add)pts.value.push(p)
 else pts.value[0]=p
 hits.value=[]
 load(false,true)
}
async function find(){
 try{
 const [x,y]=search.value.trim().split(/[,，\s]+/).map(Number)
 if(Number.isFinite(x)&&Number.isFinite(y)){edit({x,y},tool.value==='加点');return}
 const list:Point[]=cfg.value.amap?await api('map',{keyword:search.value}):places.filter(p=>p.name!.includes(search.value))
 hits.value=list.map(p=>convert(p,'GCJ-02',s.value.crs))
 if(!hits.value.length)error.value='无匹配地点，离线可输入经度,纬度'
 }catch(e:any){error.value=e.message}
}
async function plan(){
 try{
 const path=[pts.value[0]],coord=(p:Point)=>{const q=convert(p,s.value.crs,'GCJ-02');return q.x.toFixed(6)+','+q.y.toFixed(6)}
 if(pts.value.length>20)throw Error('道路规划最多使用 20 个选点')
 for(let i=1;i<pts.value.length;i++){
 const list:Point[]=await api('map',{mode:router.value,a:coord(pts.value[i-1]),b:coord(pts.value[i])})
 path.push(...list.map(p=>convert(p,'GCJ-02',s.value.crs)),pts.value[i])
 }
 s.value.points=path;load(false,true)
 }catch(e:any){error.value=e.message}
}
function changeCrs(to:string){
 s.value.points=pts.value.map(p=>convert(p,s.value.crs,to));s.value.crs=to;load()
}
function settings(){
 if(typeof s.value.speed!=='number'||s.value.speed<0||s.value.speed>600){
  error.value='速度范围为 0–600 km/h';api('init').then(v=>s.value=v.scene);return
 }
 cmd('settings',{...s.value,points:undefined,hz:d.value.hz})}
function toggle(){release();cmd(d.value.running?'pause':'play')}
function save(){
 const name=prompt('场景名称',new Date().toLocaleString())
 if(!name||name==="__proto__")return
 try{saved.value[name]=JSON.parse(encode(s.value,'json'));localStorage.scenes=JSON.stringify(saved.value);panel.value='场景库'}catch{error.value='存储空间不足，请导出文件'}
}
function download(){
 const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([encode(s.value,format.value)]));a.download='TravelSim.'+format.value;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5000)
}
async function upload(){
 try{
 const f=file.value!.files![0];if(!f)return
 const next=decode(s.value,await f.text(),f.name.split('.').pop()!.toLowerCase())
 if(!next.points?.length)throw Error()
 await api('command',{op:'load',scene:next})
 s.value=(await api('init')).scene;draw();fit()
 }catch{error.value='导入失败，请检查文件格式、时区与坐标'}finally{file.value!.value=''}
}
const keys=new Set<string>()
let vector=[0,0],boost=false,stick=false
function steer(x=0,y=0,b=false){
 vector=[x,y];boost=b
 const n=Math.max(1,Math.hypot(x,y))
 offset.value=[x/n*39,-y/n*39]
 cmd('steer',{x,y,boost:b})
}
function joy(e:PointerEvent){
 if(!stick)return
 const r=(e.currentTarget as HTMLElement).getBoundingClientRect()
 steer((e.clientX-r.left-r.width/2)/39,(r.top+r.height/2-e.clientY)/39)
}
function release(){keys.clear();stick=false;if(vector.some(Boolean))steer()}
function key(e:KeyboardEvent){
 if(e.type==='keydown'&&(e.repeat||/INPUT|SELECT|TEXTAREA/.test((e.target as HTMLElement).tagName)||e.ctrlKey||e.metaKey))return
 if(e.code==='Space'){e.preventDefault();if(e.type==='keydown')toggle();return}
 if(!['KeyW','KeyA','KeyS','KeyD','ShiftLeft','ShiftRight'].includes(e.code))return
 if(e.type==='keydown')keys.add(e.code);else if(!keys.delete(e.code))return
 const v=(c:string)=>Number(keys.has('Key'+c))
 steer(v('D')-v('A'),v('W')-v('S'),e.shiftKey)
}
function setStart(date:string){
 const t=new Date(date);if(!isFinite(+t))return
 s.value.start=new Date(+t-t.getTimezoneOffset()*60000).toISOString().slice(0,19)+(t.getTimezoneOffset()<=0?'+':'-')+new Date(Math.abs(t.getTimezoneOffset())*60000).toISOString().slice(11,16);load()
}
onMounted(async()=>{
 cfg.value=await api('init');s.value=cfg.value.scene;ip.value=cfg.value.ips[0]||''
 map=L.map('map',{zoomControl:false,keyboard:false,minZoom:2,maxZoom:21,doubleClickZoom:false})
 fit()
 sketch=schematic(map)
 map.on('moveend',refreshSketch)
 route=L.polyline([],{weight:5,color:'#2872ff',dashArray:'9 9',interactive:false}).addTo(map)
 trail=L.polyline([],{weight:6,color:'#079885',interactive:false}).addTo(map)
 pins=L.layerGroup().addTo(map)
 fit()
 marker=L.marker(ll(pts.value[0]),{interactive:false,zIndexOffset:900,icon:L.divIcon({className:'dot',html:'<i></i>',iconSize:[34,34]})}).addTo(map)
 map.on('dragstart',()=>follow.value=false)
 map.on('click',e=>{if(tool.value!=='浏览'){
 const p=convert({x:e.latlng.lng,y:e.latlng.lat},base.value,s.value.crs)
 if(tool.value==='加点')pts.value.push(p);else pts.value[0]=p
 load()
 }})
 new ResizeObserver(()=>map.invalidateSize()).observe(document.getElementById('map')!)
 basemap(storage.basemap==='offline'?'offline':cfg.value.tiles&&storage.basemap!=='osm'?'custom':'osm')
 await poll()
 setInterval(poll,150)
 window.onkeydown=window.onkeyup=key;window.onblur=release
 setInterval(()=>{if(vector.some(Boolean)&&d.value.running)steer(vector[0],vector[1],boost)},300)
})
</script>
<template>
<div class="shell" :class="{dark}">
<header>
<strong><Navigation fill="currentColor"/> TravelSim</strong>
<button title="路线面板" @click="left=!left"><PanelLeft/></button>
<b :class="{live:d.running}">{{label}}</b>
<time>{{d.simulatedTime?.slice(0,19).replace('T',' ')}}</time>
<div class="space"/>
<button @click="panel=panel==='连接设备'?'':'连接设备'"><Radio/>设备 {{Object.keys(d.clients||{}).length}}</button>
<button title="主题" @click="dark=!dark;storage.theme=dark?'dark':'light'"><Sun v-if="dark"/><Moon v-else/></button>
<button title="设置" @click="panel='模拟设置'"><Settings/></button>
</header>
<main>
<aside v-show="left">
<div class="row"><input class="space" v-model="search" placeholder="搜索地点或输入经度,纬度" @keydown.enter="find"><button title="搜索" @click="find"><Search/></button></div>
<button v-for="p in hits" @click="edit(p,tool==='加点')">{{p.name}}</button>
<h3>移动方式</h3>
<div class="row"><select v-model="s.mode" @change="s.speed=[0,3,4.5,6,15,25,40,60][speedList.indexOf(s.mode)];settings()"><option v-for="v in speedList">{{v}}</option></select>
<input type="number" min="0" max="600" step=".5" v-model.number="s.speed" @change="settings"> km/h</div>
<h3>路线编辑 <small>{{pts.length}} 个点 · 停留秒数</small></h3>
<div class="waypoints">
<div class="row" v-for="(p,i) in pts.slice(0,100)" :key="i">
<em>{{i===0?'起':i===pts.length-1?'终':i}}</em>
<button class="name" :title="p.x+', '+p.y" @click="follow=false;map.panTo(ll(p))">{{p.name||p.x.toFixed(4)+', '+p.y.toFixed(4)}}</button>
<input type="number" min="0" v-model.number="p.wait" placeholder="0" @change="load()">
<button :disabled="pts.length===1" @click="pts.splice(i,1);load()"><X/></button>
</div>
<small v-if="pts.length>100">仅列出前 100 点</small>
</div>
<div class="row"><button @click="s.points=[pts[0]];load()">清空路线</button>
<select v-model="s.repeat" @change="load()"><option value="once">单程</option><option value="loop">循环</option><option value="return">往返</option></select></div>
<div v-if="cfg.amap" class="row"><select v-model="router"><option value="walking">步行</option><option value="bicycling">骑行</option><option value="driving">驾车</option></select><button @click="plan"><Route/>高德规划</button></div>
<p v-else>直线连接 · 拖动标记调整路线，编辑后重置进度。配置高德后可规划道路。</p>
<button class="primary wide" @click="load(true,true)"><Play/>从起点模拟</button>
<h3>旅行脚本</h3>
<div class="row"><button @click="save"><Save/>保存</button><button @click="panel='场景库'"><FolderOpen/>场景库</button></div>
<div class="row"><select v-model="format"><option v-for="v in ['json','gpx','csv']">{{v}}</option></select><button @click="download"><Download/>导出</button><button @click="file?.click()"><Upload/>导入</button></div>
<input hidden type="file" ref="file" accept=".csv,.json,.gpx" @change="upload">
</aside>
<section>
<div id="map"></div>
<div class="float tools"><button v-for="v in ['浏览','瞬移','加点']" :class="{active:tool===v}" @click="tool=v">{{v}}</button></div>
<div class="float zoom"><button title="放大" @click="map.zoomIn()"><Plus/></button><button title="缩小" @click="map.zoomOut()"><Minus/></button><button title="全览" @click="fit"><Maximize/></button><button title="跟随" :class="{active:follow}" @click="follow=!follow"><LocateFixed/></button></div>
<div class="float caption"><select aria-label="底图" :value="source" @change="basemap(($event.target as HTMLSelectElement).value)">
<option value="osm">OpenStreetMap</option><option v-if="cfg.tiles" value="custom">自定义地图</option><option value="offline">离线示意</option></select> · {{s.crs}}</div>
<div v-if="mapStatus" class="float map-status">{{mapStatus}}<button v-if="source!=='offline'&&!mapStatus.includes('中…')" @click="basemap(source)">重试</button></div>
<div class="joy" @pointerdown="($event.currentTarget as HTMLElement).setPointerCapture($event.pointerId);stick=true;joy($event)" @pointermove="joy" @lostpointercapture="release" @pointercancel="release" @pointerup="release">
<span :style="{transform:'translate('+offset[0]+'px,'+offset[1]+'px)'}"></span></div>
<div class="float stats">{{(d.speed*3.6||0).toFixed(1)}} km/h　{{Math.round(d.heading||0)}}°<br>{{d.longitude?.toFixed(6)}}, {{d.latitude?.toFixed(6)}}</div>
</section>
<aside class="right" v-if="panel">
<div class="row"><h2 class="space">{{panel}}</h2><button @click="panel=''"><X/></button></div>
<template v-if="panel==='连接设备'">
<code>ws://{{d.lan||hostName}}/ws</code>
<p>仅在可信网络开启局域网，数据以明文传输。</p>
<div class="row"><select v-model="ip" :disabled="!!d.lan"><option v-for="v in cfg.ips">{{v}}</option></select><button :disabled="!ip" @click="cmd('lan',{ip})">{{d.lan?'关闭':'开启'}}局域网</button></div>
<button class="primary wide" @click="cmd('pair')">生成配对码</button>
<div v-if="d.code"><img v-if="qr" :src="'data:image/svg+xml;base64,'+qr"><h2>{{d.code}} · {{d.ttl}} s</h2></div>
<a href="/receiver.html" target="_blank">打开独立接收端 ↗</a>
<div class="row" v-for="(host,id) in d.clients">{{host}} · {{id}}<button @click="cmd('kick',{id})">断开</button></div>
<h3>GPS 实时数据</h3><pre>{{JSON.stringify({...d,trail:undefined,clients:undefined,events:undefined,code:undefined},null,2)}}</pre>
<h3>运行日志</h3><p v-for="v in d.events">{{v}}</p>
</template>
<template v-else-if="panel==='模拟设置'">
<h3>起始时间 · 按本机时区设置</h3>
<input type="datetime-local" step="1" :value="s.start.slice(0,19)" @change="setStart(($event.target as HTMLInputElement).value)">
<button @click="s.scale=1;setStart(new Date().toISOString())">同步系统时间 ×1</button>
<h3>坐标系 · 转换整条路线</h3>
<select :value="s.crs" @change="changeCrs(($event.target as HTMLSelectElement).value)"><option>GCJ-02</option><option>WGS-84</option></select>
<h3>发送频率（1–20 Hz）</h3><input type="number" min="1" max="20" :value="d.hz" @change="d.hz=Number(($event.target as HTMLInputElement).value);settings()">
<h3>快进虚拟分钟</h3><div class="row"><input type="number" min="0" max="1440" v-model="skip"><button @click="cmd('skip',{seconds:skip*60})"><FastForward/>快进</button></div>
<p>WASD 移动 · Shift 加速 · 空格暂停<br>手动接管后可从起点重新模拟。</p>
<button @click="cmd('quit')"><Power/>退出服务</button>
</template>
<template v-else>
<button @click="s=JSON.parse(JSON.stringify(sample));load(false,true)">载入成都示例</button>
<div class="row" v-for="(scene,name) in saved"><button @click="s=JSON.parse(JSON.stringify(scene));load(true,true)"><Play/>{{name}}</button><button @click="delete saved[name];storage.scenes=JSON.stringify(saved)"><Trash2/></button></div>
</template>
</aside>
</main>
<footer>
<button title="重置" @click="load()"><RotateCcw/></button><button class="primary round" title="播放或暂停" @click="toggle"><Pause v-if="d.running"/><Play v-else/></button>
<select v-model="s.scale" @change="settings"><option v-for="n in [.5,1,2,5,10,30,60,120]" :value="n">{{n}}×</option></select>
<div class="space"><div class="row">已走 {{fmt(d.distance)}} <div class="space"/>{{d.manual?'自由移动':'剩余 '+fmt(d.remaining)}}　{{(d.progress*100||0).toFixed(1)}}%</div><progress :value="d.progress" max="1"></progress></div>
<span v-if="d.eta">预计到达 {{d.eta.slice(11,19)}}</span>
</footer>
<button v-if="error" class="toast" @click="error=''">{{error}} <X/></button>
</div>
</template>



