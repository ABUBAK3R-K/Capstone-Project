import { useEffect, useRef, useState } from 'react';
import { Text, View } from 'react-native';
import { WebView } from 'react-native-webview';
import { env } from '@/lib/env';
import type { LatLng } from '@/lib/geo';

const literal = (value: unknown) => JSON.stringify(value).replace(/</g, '\\u003c');
const leaflet: {css:string;js:string} = require('./leaflet.json');
const html = `<!doctype html><html><head>
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>${leaflet.css}</style>
<style>body,#map{margin:0;height:100vh}.stop{display:grid;place-items:center;background:#006D68;
color:white;border:2px solid white;border-radius:26px;font:bold 16px sans-serif;box-shadow:0 2px 6px #102B3555}
.start{background:#FFB547;color:#102B35}.active{outline:3px solid #102B35}.leaflet-touch .leaflet-bar a{width:46px;height:46px;line-height:46px;color:#006D68}.leaflet-tooltip.place{font:600 14px sans-serif;color:#102B35;border:0;border-radius:8px;padding:7px 10px;max-width:165px;overflow:hidden;text-overflow:ellipsis}.cluster{background:#102B35}.leaflet-touch .leaflet-bar{border:0;box-shadow:0 2px 8px #102b3526}</style></head>
<body><div id="map"></div><script>
function post(data){window.ReactNativeWebView.postMessage(JSON.stringify(data))}
window.onerror=()=>post({error:true})
</script><script>${leaflet.js}</script><script>
const map=L.map('map',{zoomControl:false,attributionControl:false,zoomAnimation:false}).setView([13.99,74.55],14)
L.control.scale({imperial:false,position:'bottomleft',maxWidth:84}).addTo(map)
L.control.zoom({position:'bottomright'}).addTo(map)
const layer=L.layerGroup().addTo(map)
L.tileLayer(${literal(env.mapTileUrl || 'https://tile.openstreetmap.de/{z}/{x}/{y}.png')},
 {tileSize:${env.mapTileUrl ? env.mapTileSize : 256},zoomOffset:${env.mapTileUrl && env.mapTileSize === 512 ? -1 : 0},maxZoom:19})
 .on('tileerror',()=>post({tileError:true})).addTo(map)
let key='',state
function draw(){
 if(!state)return
 layer.clearLayers()
 if(state.phone)L.circleMarker(state.phone,{radius:8,color:'white',fillColor:'#1477E1',fillOpacity:1}).addTo(layer)
 const cells=new Map()
 for(const p of state.pins){
   const pt=map.latLngToContainerPoint(p)
   if(!p.label && p.id!==state.active && !map.getBounds().pad(.15).contains(p))continue
   const grid=p.label || p.id===state.active || map.getZoom()>=18?p.id:Math.floor(pt.x/44)+':'+Math.floor(pt.y/44)
   if(!cells.has(grid))cells.set(grid,[])
   cells.get(grid).push(p)
 }
 for(const group of cells.values()){
   const p=group[0], start=p.label==='Start', selected=p.id===state.active
   const icon=L.divIcon({className:'stop'+(group.length>1?' cluster':'')+(start?' start':'')+(selected?' active':''),iconSize:[start?64:32,32],
     html:group.length>1?'+'+group.length:p.label||'•'})
   const marker=L.marker(p,{icon,title:p.name||p.label||'Place',zIndexOffset:selected?900:start?500:0}).addTo(layer).on('click',()=>{
     if(group.length>1)map.setView(p,map.getZoom()+2)
     else post({id:p.id})
   })
   if(selected && p.name){
     const text=document.createElement('span')
     text.textContent=p.name
     const pt=map.latLngToContainerPoint(p)
     marker.bindTooltip(text,{className:'place',direction:pt.y<60?'bottom':'top',permanent:true,offset:[0,pt.y<60?16:-16]})
   }
 }
}
map.on('moveend',draw)
map.on('contextmenu',e=>post({center:e.latlng}))
window.update=s=>{
 state=s
 if(key!==s.key){
  key=s.key
  const focus=s.pins.find(p=>p.id===s.active && !p.label)
  if(focus)map.setView(focus,16,{animate:false})
  else if(s.fit && s.pins.length)map.fitBounds(s.pins.map(p=>[p.lat,p.lng]),{paddingTopLeft:[38,28],paddingBottomRight:[68,36],maxZoom:16,animate:false})
  else map.setView(s.center,14,{animate:false})
 }
 draw()
}
</script></body></html>`;

interface Props {
  pins: (LatLng & { id: string; label: string; name?:string })[];
  phone: LatLng | null;
  center: LatLng;
  active?: string;
  fit: boolean;
  select: (id: string) => void;
  move: (point: LatLng) => void;
  fail: () => void;
}

export function StopMap({ select, move, fail, ...state }: Props) {
  const [missingTiles,setMissingTiles]=useState(false);
  const ref = useRef<WebView<object>>(null);
  const key = literal(state.fit ? [state.pins.map((p) => p.id),state.pins[0]?.label ? null : state.active] : state.center);
  const payload = literal({ ...state, key });
  const sync = () => ref.current?.injectJavaScript(`window.update && window.update(${payload});true;`);
  useEffect(() => {
    sync();
  }, [payload]);
  return (
    <View style={{flex:1}}>
    <WebView<object>
      ref={ref}
      source={{ html }}
      onLoadEnd={sync}
      onError={fail}
      onRenderProcessGone={fail}
      onMessage={(e) => {
        try {
          const data = JSON.parse(e.nativeEvent.data);
          if (data.tileError) setMissingTiles(true);
          else if (data.error) fail();
          else if (data.id) select(data.id);
          else if (Number.isFinite(data.center?.lat) && Number.isFinite(data.center?.lng)) move(data.center);
        } catch {
          fail();
        }
      }}
    />
    {missingTiles && <Text style={{paddingHorizontal:12,paddingVertical:4,color:'#073f40'}}>Some tiles are offline. Pins and list still work.</Text>}
    </View>
  );
}
