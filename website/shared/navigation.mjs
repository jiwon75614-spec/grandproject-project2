export function distance(a,b){
 const r=Math.PI/180,dl=(b[0]-a[0])*r,dn=(b[1]-a[1])*r;
 return 6371000*2*Math.asin(Math.min(1,Math.sqrt(Math.sin(dl/2)**2+Math.cos(a[0]*r)*Math.cos(b[0]*r)*Math.sin(dn/2)**2)));
}
export function inside(p,polygon){
 let c=false; const [y,x]=p;
 for(let i=0,j=polygon.length-1;i<polygon.length;j=i++){
  const a=polygon[i],b=polygon[j];
  if((a[0]>y)!=(b[0]>y)&&x<(b[1]-a[1])*(y-a[0])/(b[0]-a[0])+a[1])c=!c;
 }return c;
}
export function snap(p,nodes){
 let best=null,min=Infinity;
 for(const [id,q] of Object.entries(nodes)){const d=distance(p,q);if(d<min){best=id;min=d;}}
 return {node:best,distance:min,position:nodes[best]};
}
export function route(graph,start,end){
 if(!graph.nodes[start]||!graph.nodes[end])return null;
 const adj={};for(const [a,b,w] of graph.edges){(adj[a]??=[]).push([b,w]);(adj[b]??=[]).push([a,w]);}
 const d={[start]:0},prev={},todo=new Set(Object.keys(graph.nodes));
 while(todo.size){
  let u=null,best=Infinity;for(const k of todo)if((d[k]??Infinity)<best){best=d[k];u=k;}
  if(u===null)break;todo.delete(u);if(u===end)break;
  for(const [v,w] of adj[u]||[])if(todo.has(v)&&d[u]+w<(d[v]??Infinity)){d[v]=d[u]+w;prev[v]=u;}
 }
 if(d[end]===undefined)return null;
 const ids=[end];while(ids[0]!==start)ids.unshift(prev[ids[0]]);
 return {ids,points:ids.map(id=>graph.nodes[id]),distance:d[end],eta_minutes:d[end]/70};
}
export function gpsDecision(point,accuracy,boundary){
 if(!Number.isFinite(accuracy)||accuracy>40)return 'LOW_ACCURACY';
 if(inside(point,boundary))return 'INSIDE';
 // A point whose error circle intersects a boundary is uncertain, never definitely outside.
 let min=Infinity;
 const lat=point[0]*Math.PI/180,scale=[111195,111195*Math.cos(lat)];
 for(let i=0;i<boundary.length;i++){
  const a=boundary[i],b=boundary[(i+1)%boundary.length];
  const ax=(a[0]-point[0])*scale[0],ay=(a[1]-point[1])*scale[1],bx=(b[0]-point[0])*scale[0],by=(b[1]-point[1])*scale[1];
  const dx=bx-ax,dy=by-ay,t=Math.max(0,Math.min(1,-(ax*dx+ay*dy)/(dx*dx+dy*dy||1)));
  min=Math.min(min,Math.hypot(ax+t*dx,ay+t*dy));
 }
 return min<=accuracy?'BOUNDARY_UNCERTAIN':'OUTSIDE';
}
export function arrivalProgress(previous,point,target,accuracy,time){
 if(accuracy>25||distance(point,target)>20)return {since:null,count:0,arrived:false};
 const since=previous.since??time,count=previous.count+1;
 return {since,count,arrived:count>=3&&time-since>=10_000};
}
