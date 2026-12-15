// Exact fitted-tree evaluation. Feature order and categorical encoding come from sklearn.
import compressed from './provided-hgb-model.mjs';
let modelPromise;
export function loadProvidedModel(){
 if(!modelPromise)modelPromise=(async()=>{const bytes=Uint8Array.from(atob(compressed),c=>c.charCodeAt(0)),stream=new Response(bytes).body.pipeThrough(new DecompressionStream('gzip'));return JSON.parse(await new Response(stream).text());})().catch(e=>{modelPromise=null;throw e;});return modelPromise;
}
export function predictRaw(model,values){
 const x=model.order.map((original,i)=>{const v=values[original];return i<model.categories.length?model.categories[i].indexOf(v):v;});
 let score=model.baseline;
 for(const tree of model.trees){let i=0;for(;;){const node=tree[i];if(typeof node==='number'){score+=node;break;}const [f,threshold,left,right,missingLeft,bitset]=node,v=x[f],missing=!Number.isFinite(v)||bitset&&v<0;const goesLeft=missing?!!missingLeft:bitset?!!((bitset[Math.floor(v/32)]>>> (v%32))&1):v<=threshold;i=goesLeft?left:right;}}
 return 1/(1+Math.exp(-score));
}
export const ZONES=['굴입구','벽쪽모래','덤불더미','타이어은신처','관람창앞'],WEATHERS=['맑음','흐림','비'],HORIZONS=[5,10,15,20,30];
export function modelFeatures(state,now,forecast,walk){
 const mins=s=>{const [h,m]=s.split(':').map(Number);return h*60+m;},t=mins(state.time),n=HORIZONS.reduce((best,x)=>Math.abs(x-walk)<Math.abs(best-walk)?x:best,HORIZONS[0]);
 return [ZONES.indexOf(state.zone_A),state.dwell_A,t/60,n,WEATHERS.indexOf(now.weather),now.temp,now.humidity,now.light,WEATHERS.indexOf(forecast.weather),forecast.temp,mins(state.sunset)-t,14*60-t,ZONES.indexOf(state.zone_B),ZONES.indexOf(state.prev_zone_A),state.recent_visible_ratio,Number(state.weekend),state.crowd];
}
export function predictForWeb(model,state,now,forecast,walk){const p=predictRaw(model,modelFeatures(state,now,forecast,walk));return Math.round(p*100)/100;}

// Path contributions using training-node counts. This explains the fitted model's
// score relative to its count-weighted reference, not causes of animal behaviour.
const expectationCache=new WeakMap();
function expectations(model){
 if(!expectationCache.has(model))expectationCache.set(model,model.trees.map((tree,t)=>{
  const expected=new Array(tree.length),cover=model.covers[t];
  const mean=i=>{if(expected[i]!==undefined)return expected[i];const node=tree[i];if(typeof node==='number')return expected[i]=node;const left=node[2],right=node[3],total=cover[left]+cover[right];return expected[i]=(mean(left)*cover[left]+mean(right)*cover[right])/total;};mean(0);return expected;
 }));return expectationCache.get(model);
}
export function explainRaw(model,values){
 const means=expectations(model),contributions=new Array(model.feature_names.length).fill(0),x=model.order.map((original,i)=>i<model.categories.length?model.categories[i].indexOf(values[original]):values[original]);let reference=model.baseline,score=model.baseline;
 for(let t=0;t<model.trees.length;t++){
  const tree=model.trees[t],expected=means[t];reference+=expected[0];let i=0;
  while(typeof tree[i]!=='number'){
   const [f,threshold,left,right,missingLeft,bitset]=tree[i],v=x[f],missing=!Number.isFinite(v)||bitset&&v<0,goesLeft=missing?!!missingLeft:bitset?!!((bitset[Math.floor(v/32)]>>>(v%32))&1):v<=threshold,next=goesLeft?left:right;
   contributions[model.order[f]]+=expected[next]-expected[i];i=next;
  }score+=tree[i];
 }return {reference,contributions,score};
}
