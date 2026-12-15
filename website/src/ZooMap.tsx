import {useEffect,useRef,useState} from 'react';
import L from 'leaflet';
import './leaflet-global';
import 'leaflet-rotate';
import {Layers,LocateFixed,Map as MapIcon,Plus,Minus,Navigation,MapPin,RotateCw,RotateCcw,Compass} from 'lucide-react';
import parkData from './data/park.json';
import {inside} from '../shared/navigation.mjs';
import {zoneGuide} from '../shared/zone-guide.mjs';
import {wording, zoneLabel, type Language} from './visitor-text';
const park=parkData as any;

const guideForSelected=(a:any)=>zoneGuide.find(g=>g.animal_ids.includes(a?.animal_id))?.id||a?.zone;

export default function ZooMap({selected,onZone,activeZone,origin,walk,trail,gps,picking,onPick,onGps,onZoomChange,focus,bottomInset,navigating,lang}:{selected:any;onZone:(id:string)=>void;activeZone:string|null;origin:any;walk:any;trail:[number,number][];gps:any;picking:boolean;onPick:(p:[number,number])=>void;onGps:()=>void;onZoomChange:(zoomedIn:boolean)=>void;focus:number;bottomInset:number;navigating:boolean;lang:Language}){
 const t=wording[lang];
 const host=useRef<HTMLDivElement>(null),map=useRef<L.Map|null>(null),markers=useRef<L.LayerGroup|null>(null),routes=useRef<L.LayerGroup|null>(null),sections=useRef<L.LayerGroup|null>(null);
 const callback=useRef(onPick),pickRef=useRef(picking),zoneCallback=useRef(onZone);callback.current=onPick;pickRef.current=picking;zoneCallback.current=onZone;
 const zoomCallback=useRef(onZoomChange);
 zoomCallback.current=onZoomChange;
 const [showSections,setShowSections]=useState(true),[bearing,setBearing]=useState(0);
 const turn=(delta:number)=>{const m=map.current as any;if(m?.setBearing)m.setBearing((m.getBearing()+delta+360)%360);};
 const fitZoo=()=>{const m=map.current;if(!m)return;m.stop();
  m.fitBounds(L.latLngBounds(park.zones.map((z:any)=>z.position)),{paddingTopLeft:[34,78],paddingBottomRight:[66,Math.min(m.getSize().y*.42,bottomInset+22)],maxZoom:18.2,animate:false});
 };
 useEffect(()=>{
  if(!host.current)return;
  const bounds=L.latLngBounds(park.boundary),m=L.map(host.current,{rotate:true,bearing:0,rotateControl:false,touchRotate:true,shiftKeyRotate:true,pitchDrag:false,touchPitch:false,zoomControl:false,attributionControl:true,maxBoundsViscosity:1,minZoom:15,maxZoom:20,zoomSnap:.1,scrollWheelZoom:true,touchZoom:true,doubleClickZoom:true,inertia:true} as any);map.current=m;
  m.on('rotate',()=>setBearing(Math.round(((m as any).getBearing()+360)%360)));
  const width=m.getSize().x;
  const overviewZoom=width<380?17.4:width<420?17.7:18;
  m.setView([37.54885,127.08204],overviewZoom);
  m.on('zoomend',()=>zoomCallback.current(m.getZoom()>=overviewZoom+.5));
  m.setMaxBounds(bounds.pad(.01));
  m.setMinZoom(m.getBoundsZoom(bounds));
  m.attributionControl.setPrefix(false);m.attributionControl.addAttribution('© <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">OpenStreetMap</a>');
  // A light park base leaves plazas and connected walking spaces readable.
  L.polygon(park.boundary,{color:'#c4cdbb',weight:1,fillColor:'#f7f7ed',fillOpacity:1,interactive:false}).addTo(m);
  for(const area of park.areas){if(['629126179','976858879'].includes(area.id))continue;const fill=area.kind==='water'?'#b9dede':area.kind==='building'?'#c8d0c7':area.kind==='animal'?'#e4edd4':'#d3e1b5';L.polygon(area.points,{color:area.kind==='building'?'#fafbf4':area.kind==='water'?'#99c5c9':'#b7c5a7',weight:area.kind==='building'?1.5:1,fillColor:fill,fillOpacity:1,interactive:false}).addTo(m);}
  sections.current=L.layerGroup().addTo(m);
  for(const guide of zoneGuide){for(const id of guide.area_ids){const area=park.areas.find((a:any)=>a.id===id);if(area)L.polygon(area.points,{color:'#fffdf4',weight:2,fillColor:guide.color,fillOpacity:.9,dashArray:guide.position_unverified?'5 4':undefined,interactive:false}).addTo(sections.current);}}
  // Draw all road edges before their interiors so junctions stay continuous.
  const roadWidths=(kind:string)=>kind==='service'||kind==='pedestrian'?[20,17]:kind==='steps'?[6,4]:[11,8];
  const roadEdges=park.paths.map((path:any)=>L.polyline(path.points,{color:'#d0d3c7',weight:roadWidths(path.kind)[0],lineCap:'round',lineJoin:'round',interactive:false}).addTo(m));
  const roadFills=park.paths.map((path:any)=>L.polyline(path.points,{color:'#fffef7',weight:roadWidths(path.kind)[1],lineCap:'round',lineJoin:'round',dashArray:path.kind==='steps'?'1 4':undefined,interactive:false}).addTo(m));
  const resizeRoads=()=>{const scale=Math.pow(2,m.getZoom()-18);park.paths.forEach((path:any,i:number)=>{const widths=roadWidths(path.kind);roadEdges[i].setStyle({weight:Math.max(1,widths[0]*scale)});roadFills[i].setStyle({weight:Math.max(.6,widths[1]*scale)});});};
  m.on('zoomend',resizeRoads);resizeRoads();
  // Mask all map geometry outside the park. No city tiles or external place labels.
  const outer=bounds.pad(4);L.polygon([[outer.getSouthWest(),outer.getNorthWest(),outer.getNorthEast(),outer.getSouthEast()],park.boundary],{stroke:false,fillColor:'#edf1e7',fillOpacity:1,fillRule:'evenodd',interactive:false}).addTo(m);
  markers.current=L.layerGroup().addTo(m);routes.current=L.layerGroup().addTo(m);
  m.on('click',(e:L.LeafletMouseEvent)=>{if(pickRef.current)callback.current([e.latlng.lat,e.latlng.lng]);});
  let rotating=false,lastX=0;
  const down=(e:PointerEvent)=>{if(e.button!==2)return;rotating=true;lastX=e.clientX;m.dragging.disable();host.current?.setPointerCapture(e.pointerId);e.preventDefault();};
  const move=(e:PointerEvent)=>{if(!rotating)return;(m as any).setBearing((m as any).getBearing()+(e.clientX-lastX)*.55);lastX=e.clientX;};
  const up=()=>{if(rotating){rotating=false;m.dragging.enable();}};
  host.current.addEventListener('pointerdown',down);host.current.addEventListener('pointermove',move);host.current.addEventListener('pointerup',up);host.current.addEventListener('pointercancel',up);
  const suppress=(e:Event)=>e.preventDefault();host.current.addEventListener('contextmenu',suppress);
  const observer=new ResizeObserver(()=>{m.invalidateSize();m.setMinZoom(m.getBoundsZoom(bounds));});observer.observe(host.current);
  const element=host.current;return()=>{observer.disconnect();element.removeEventListener('pointerdown',down);element.removeEventListener('pointermove',move);element.removeEventListener('pointerup',up);element.removeEventListener('pointercancel',up);element.removeEventListener('contextmenu',suppress);m.remove();};
 },[]);
 useEffect(()=>{const m=map.current,s=sections.current;if(!m||!s)return;if(showSections)s.addTo(m);else m.removeLayer(s);},[showSections]);
 useEffect(()=>{
  const group=markers.current;if(!group)return;group.clearLayers();
  for(const guide of zoneGuide){
   const zone=park.zones.find((z:any)=>z.id===guide.id);if(!zone)continue;
   const chosen=activeZone===guide.id||guide.animal_ids.includes(selected?.animal_id);
   if(navigating&&chosen)continue;
   const name=zoneLabel(guide.id,guide.name,lang);
   const title=guide.position_unverified ? name+' · '+t.approximate : name;
   const label=document.createElement('span');
   label.className='spot-zone-name'+(chosen?' selected':'')+(guide.position_unverified?' approximate':'');
   label.textContent=name;
   const icon=L.divIcon({className:'spot-zone-marker',html:label,iconSize:[24,24],iconAnchor:[12,12]});
   const marker=L.marker(zone.position,{icon,title,zIndexOffset:chosen?300:150,keyboard:!picking,interactive:!picking}).addTo(group);
   if(!picking)marker.getElement()?.setAttribute('aria-label',title);
   marker.on('click',()=>zoneCallback.current(guide.id));
  }
 },[activeZone,selected?.animal_id,lang,picking,navigating,t.approximate]);
 useEffect(()=>{
  const group=routes.current;if(!group)return;group.clearLayers();
  if(walk?.points.length){
   const target=park.zones.find((z:any)=>z.id===guideForSelected(selected));
   const point=document.createElement('span');point.className='destination-pin';
   const icon=document.createElement('i'),label=document.createElement('b');
   label.textContent=target?zoneLabel(target.id,target.name,lang):t.arrive;
   point.append(icon,label);
   L.marker(walk.points[walk.points.length-1],{icon:L.divIcon({className:'destination-marker-root',html:point,iconSize:[170,36],iconAnchor:[10,28]}),
    title:label.textContent,zIndexOffset:800}).addTo(group);
  }
  if(walk&&walk.points.length>1){L.polyline(walk.points,{color:'#fff',weight:9}).addTo(group);L.polyline(walk.points,{color:'#167467',weight:5,dashArray:'1 8',lineCap:'round'}).addTo(group);L.circleMarker(walk.points[walk.points.length-1],{color:'#fff',weight:3,fillColor:'#d39145',fillOpacity:1,radius:7}).addTo(group);}
  if(trail.length>1)L.polyline(trail,{color:'#7caaa0',weight:5}).addTo(group);
  L.marker(origin.position,{icon:L.divIcon({className:'origin-marker',html:'<span></span>',iconSize:[18,18],iconAnchor:[9,9]}),title:origin.mode==='GPS'?t.gpsLocation:t.start,interactive:!picking,keyboard:!picking}).addTo(group);
  if(gps&&inside(gps.point,park.boundary)){L.circle(gps.point,{radius:Math.min(gps.accuracy,150),weight:1,color:'#4c85bc',fillOpacity:.07}).addTo(group);L.circleMarker(gps.point,{radius:6,fillColor:'#4786c0',fillOpacity:1,color:'white',weight:2}).addTo(group);}
 },[walk,origin,trail,gps,selected?.animal_id,lang,picking]);
 useEffect(()=>{
  if(!focus||!map.current)return;
  if(walk?.points.length===1){map.current.panTo(walk.points[0],{animate:false});return;}
  if(walk&&walk.points.length>1){
   const m=map.current;m.stop();(m as any).setBearing(0);
   const size=m.getSize(),top=navigating?Math.min(116,size.y*.22):Math.min(235,size.y*.22),bottom=Math.min(size.y-top-100,bottomInset+35);
   const projected=walk.points.map((p:[number,number])=>m.project(p,18)),bounds=L.bounds(projected),extent=bounds.getSize();
   // Compute a positive visible rectangle even with an expanded sheet on a short phone.
   const scale=Math.min((size.x-84)/Math.max(1,extent.x),(size.y-top-bottom)/Math.max(1,extent.y));
   const zoom=Math.max(m.getMinZoom(),Math.min(19,Math.floor((18+Math.log2(scale))*10)/10));
   const center=bounds.getCenter().multiplyBy(m.getZoomScale(zoom,18)).add([0,(bottom-top)/2]);
   m.setView(m.unproject(center,zoom),zoom,{animate:false});
  }
 },[focus]);
 return <section className={'map-area '+(picking?'picking':'')} aria-label={t.mapLabel}><div className="leaflet-map" ref={host}/>
  <div className="map-controls"><button aria-label={t.zoomIn} onClick={()=>map.current?.zoomIn()}><Plus size={18}/></button><button aria-label={t.zoomOut} onClick={()=>map.current?.zoomOut()}><Minus size={18}/></button><button aria-label={t.overview} onClick={fitZoo}><MapIcon size={18}/></button><button aria-label={t.parkView} onClick={()=>map.current?.fitBounds(park.boundary,{padding:[35,35]})}><Navigation size={17}/></button><button aria-label={t.mapGps} onClick={onGps}><LocateFixed size={18}/></button><button aria-label={t.layers} className={showSections?'active':''} onClick={()=>setShowSections(v=>!v)}><Layers size={18}/></button></div>
  {picking&&<div className="pick-hint"><MapPin size={17}/>{t.pickHint}</div>}
  <div className="rotation-dock"><button aria-label={t.rotateLeft} onClick={()=>turn(-30)}><RotateCcw size={16}/></button><button aria-label={t.north} onClick={()=>{(map.current as any)?.setBearing(0);}}><Compass size={17} style={{transform:`rotate(${-bearing}deg)`}}/><b>{bearing===0?'N':bearing+'°'}</b></button><button aria-label={t.rotateRight} onClick={()=>turn(30)}><RotateCw size={16}/></button></div>
 </section>;
}
