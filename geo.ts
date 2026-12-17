import L from 'leaflet'
export type Point={x:number,y:number,name?:string,wait?:number}
export type Scene={points:Point[],crs:string,start:string,speed:number,mode:string,scale:number,repeat:string}
export const places:Point[]=[
{x:104.0533,y:30.6639,name:'成都 · 宽窄巷子'},{x:104.058741,y:30.657665,name:'成都 · 人民公园'},
{x:104.06583,y:30.6574,name:'成都 · 天府广场'},{x:116.3974,y:39.9092,name:'北京 · 天安门'},
{x:121.49,y:31.24,name:'上海 · 外滩'},{x:113.2644,y:23.1291,name:'广州'}]
const {sqrt,abs,sin,cos,PI}=Math
// Approximate mainland offset. Outside the bounding box use identity.
function forward(p:Point){
 const {x:a,y:b}=p
 if(a<72.004||a>137.8347||b<0.8293||b>55.8271)return p
 const x=a-105,y=b-35,r=b*PI/180,k=1-.006693421622965943*sin(r)**2
 const wave=(t:number,u:number,v:number,i:number,j:number)=>
  (u*sin(t*PI/i)+v*sin(t*PI/j))*2/3
 const common=wave(x,20,20,1/6,1/2)+.1*x*y
 const lat=-100+2*x+3*y+.2*y*y+.2*sqrt(abs(x))+common+wave(y,20,40,1,3)+wave(y,160,320,12,30)
 const lng=300+x+2*y+.1*x*x+.1*sqrt(abs(x))+common+wave(x,20,40,1,3)+wave(x,150,300,12,30)
 return {...p,x:a+lng*180*sqrt(k)/(6378245*cos(r)*PI),y:b+lat*180*k**1.5/(6335552.717*PI)}
}
export function convert(p:Point,from:string,to:string){
 if(from===to)return p
 if(from==='WGS-84')return forward(p)
 const q={...p}
 for(let i=0;i<5;i++){const f=forward(q);q.x+=p.x-f.x;q.y+=p.y-f.y}
 return q
}
export function encode(s:Scene,format:string){
 if(format==='json')return JSON.stringify(s,null,2)
 if(format==='csv')return 'longitude,latitude,wait,crs\n'+s.points.map(p=>[p.x,p.y,p.wait||0,s.crs].join(',')).join('\n')
 return '<?xml version="1.0"?><gpx version="1.1" creator="TravelSim" xmlns="http://www.topografix.com/GPX/1/1"><trk><trkseg>'+s.points.map(p=>{
  const q=convert(p,s.crs,'WGS-84')
  return '<trkpt lat="'+q.y+'" lon="'+q.x+'"/>'
 }).join('')+'</trkseg></trk></gpx>'
}
export function decode(s:Scene,text:string,ext:string):Scene{
 if(ext==='json')return JSON.parse(text)
 if(ext==='gpx'){
 const doc=new DOMParser().parseFromString(text,'application/xml')
 if(doc.querySelector('parsererror'))throw Error('GPX 格式错误')
 return {...s,crs:'WGS-84',points:Array.from(doc.querySelectorAll('trkpt,rtept')).map(p=>({x:parseFloat(p.getAttribute('lon')!),y:parseFloat(p.getAttribute('lat')!)}))}
 }
 const rows=text.trim().split(/\r?\n/).map(l=>l.split(','))
 if(isNaN(+rows[0][0]))rows.shift()
 const crs=rows[0][3]||s.crs
 return {...s,crs,points:rows.map(([x,y,w,c])=>{
 if(c&&c!==crs)throw Error('坐标系不一致')
 return {x:parseFloat(x),y:parseFloat(y),wait:Number(w||0)}
 })}
}
export function schematic(map:L.Map){
 const group=L.layerGroup()
 const xy=([x,y]:number[])=>L.latLng(30.661+y*.001,104.055+x*.001)
 function area(pts:number[][],color:string){L.polygon(pts.map(xy),{weight:0,fillOpacity:1,fillColor:color,interactive:false}).addTo(group)}
 area([[-3,-1.55],[1,-1.35],[2,-1.9],[1,-5],[-3,-4.4],[-4,-3]],'#c5e6cf')
 area([[-2,-2],[0,-2.1],[.5,-3],[-.3,-3.6],[-1,-3],[-2.6,-3]],'#9cd9ec')
 area([[-4,4],[-.3,3.4],[0,2.8],[-4,3.3]],'#cde7cf')
 function road(points:number[][],weight:number,color='white'){
 for(const [w,c] of [[weight+2,'#d7dfe4'],[weight,color]] as const)
 L.polyline(points.map(xy),{weight:w,color:c,interactive:false}).addTo(group)
 }
 for(let i=-18;i<=18;i++){
 if(i< -4||i>1)road([[i-2,10],[i+2,-10]],6)
 else road([[i-2,10],[i+.2,-1.4]],5)
 if(i>=0||i< -5)road([[-14,i+2.4],[14,i-2.4]],i%4?6:12)
 }
 road([[-12,.65],[1,-1.35],[13,-3]],17,'#fff6d9')
 road([[-.4,10],[1.15,2.14],[1.52,.42],[3,-10]],14)
 road([[-10,4],[1.15,2.14],[12,.3]],10)
 for(const [x,y,name] of [[-2,2.65,'宽窄巷子'],[-1.55,-3.8,'人民公园'],[3.1,1.55,'少城街道'],[-2.3,.4,'祠堂街'],[3,-1.25,'少城路'],[.15,4,'长顺上街'],[-4,-.6,'金河路']] as const)
 L.marker(xy([x,y]),{interactive:false,icon:L.divIcon({className:'place',html:name,iconSize:[86,22]})}).addTo(group)
 return group
}

