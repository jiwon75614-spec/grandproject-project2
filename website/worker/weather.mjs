// Official KMA JSON endpoints. Service keys are server-only and never returned in source_url/errors.
export const KMA_URL='https://apis.data.go.kr/1360000/VilageFcstInfoService_2.0';
export const KMA_SOURCE_URL='https://www.data.go.kr/data/15084084/openapi.do';
const HOUR=3600000,MINUTE=60000,KST=9*HOUR;
const common={provider:'KMA',source_name:'기상청 · 광진구 능동',source_url:KMA_SOURCE_URL,location:'서울 광진구 능동',grid:{nx:62,ny:126},measurement_scope:'지역 관측 정보 (동물사 내부 센서값 아님)'};
const valid=(v,min,max)=>typeof v==='number'&&Number.isFinite(v)&&v>=min&&v<=max;
const numeric=v=>v===null||v===undefined||String(v).trim()===''?NaN:Number(v);
const fail=(code,details={})=>Object.assign(new Error(code),{code,...details});
// Only bounded, non-sensitive diagnostics. Never include upstream URLs or bodies.
const diagnostic=reason=>({code:reason?.code||'KMA_INVALID_RESPONSE',...(Number.isInteger(reason?.http_status)?{http_status:reason.http_status}:{}),...(/^\d{2}$/.test(reason?.result_code||'')?{result_code:reason.result_code}:{}),...(reason?.network_error?{network_error:reason.network_error}:{})});
function timestamp(date,time){
 const d=String(date),t=String(time).padStart(4,'0');
 if(!/^\d{8}$/.test(d)||!/^([01]\d|2[0-3])[0-5]\d$/.test(t))throw fail('INVALID_KMA_TIME');
 const at=Date.parse(`${d.slice(0,4)}-${d.slice(4,6)}-${d.slice(6,8)}T${t.slice(0,2)}:${t.slice(2)}:00+09:00`);
 if(!Number.isFinite(at)||new Date(at+KST).toISOString().slice(0,10).replaceAll('-','')!==d)throw fail('INVALID_KMA_TIME');
 return at;
}
export function weatherName(pty,sky){
 if(!Number.isInteger(pty)||pty<0||pty>7)return null;
 if(pty>0)return '비';
 return sky===1?'맑음':[3,4].includes(sky)?'흐림':null;
}
// ncst is published on the hour, fcst at :30. Allow publication time and retry
// the preceding cycle once when KMA says that the newest cycle is not ready.
export function kmaBase(kind,now=Date.now(),previous=0){
 const lag=kind==='getUltraSrtNcst'?10:45;
 const date=new Date(now+KST-lag*MINUTE-previous*HOUR);
 return {base_date:date.toISOString().slice(0,10).replaceAll('-',''),base_time:String(date.getUTCHours()).padStart(2,'0')+(kind==='getUltraSrtNcst'?'00':'30')};
}
export function parseObservations(items,now=Date.now()){
 const values=Object.fromEntries(items.map(i=>[i.category,numeric(i.obsrValue)]));
 if(!valid(values.T1H,-60,65)||!valid(values.REH,0,100)||!Number.isInteger(values.PTY)||!valid(values.PTY,0,7))throw fail('INVALID_KMA_OBSERVATION');
 const times=items.filter(i=>['T1H','REH','PTY'].includes(i.category)).map(i=>timestamp(i.baseDate,i.baseTime));
 if(new Set(times).size!==1||times[0]>now+10*MINUTE)throw fail('INVALID_KMA_TIME');
 return {temperature_c:values.T1H,humidity_pct:values.REH,precipitation_type:values.PTY,observed_at:new Date(times[0]).toISOString(),status:now-times[0]>90*MINUTE?'STALE':'OK'};
}
export function parseForecasts(items,now=Date.now()){
 const groups=new Map();
 for(const item of items){
  if(!['SKY','PTY','T1H'].includes(item.category))continue;
  const at=timestamp(item.fcstDate,item.fcstTime);
  if(at<now-HOUR||at>now+6*HOUR)continue;
  const group=groups.get(at)||{};group[item.category]=numeric(item.fcstValue);groups.set(at,group);
 }
 return [...groups].sort(([a],[b])=>a-b).flatMap(([at,g])=>{
  const weather=weatherName(g.PTY,g.SKY);
  return weather&&valid(g.T1H,-60,65)?[{at:new Date(at).toISOString(),weather,temperature_c:g.T1H,sky:g.SKY??null,precipitation_type:g.PTY}]:[];
 }).slice(0,6);
}
function serviceKey(value){
 const key=String(value||'').trim();
 // Portal users can copy either the decoded or URL-encoded key. Encode exactly once.
 try{return /%[0-9a-f]{2}/i.test(key)?decodeURIComponent(key):key;}catch{return key;}
}
async function series(kind,key,fetcher,now){
 for(let previous=0;previous<2;previous++){
  const base=kmaBase(kind,now,previous),url=new URL(KMA_URL+'/'+kind);
  url.search=new URLSearchParams({serviceKey:key,pageNo:'1',numOfRows:'1000',dataType:'JSON',...base,nx:'62',ny:'126'}).toString();
  let response;
  try{response=await fetcher(url.toString(),{headers:{Accept:'application/json'},redirect:'manual',signal:AbortSignal.timeout(7000)});}catch(error){throw fail('KMA_NETWORK_ERROR',{network_error:['AbortError','TimeoutError','TypeError'].includes(error?.name)?error.name:'Error'});}
  // Workers supports manual/follow only. Reject redirects without forwarding the key.
  if(!response.ok)throw fail('KMA_HTTP_ERROR',{http_status:response.status});
  let data;try{data=await response.json();}catch{throw fail('KMA_INVALID_RESPONSE');}
  const code=String(data?.response?.header?.resultCode??'');
  const items=data?.response?.body?.items?.item;
  if((code==='03'||code==='00'&&(!Array.isArray(items)||!items.length))&&previous===0)continue;
  if(code!=='00')throw fail(code==='03'?'KMA_NO_DATA':'KMA_API_ERROR',{result_code:code});
  if(!Array.isArray(items)||!items.length)throw fail('KMA_NO_DATA');
  return {items,base};
 }
 throw fail('KMA_NO_DATA');
}
function unavailable(now,reason){return {...common,temperature_c:null,humidity_pct:null,weather:null,observed_at:null,fetched_at:new Date(now).toISOString(),forecasts:[],forecast_status:'UNAVAILABLE',status:'UNAVAILABLE',fallback_reason:reason};}
export function createWeatherClient(){
 let cache=null,inflight=null,activeKey=null;
 return async function weather(env={},fetcher=fetch,now=Date.now()){
  const key=serviceKey(env.KMA_SERVICE_KEY);
  if(!key)return unavailable(now,'KEY_NOT_CONFIGURED');
  if(activeKey!==key){activeKey=key;cache=null;inflight=null;}
  if(cache&&now-cache.fetched<cache.ttl)return cache.data;
  if(inflight)return inflight;
  const task=(async()=>{
   const [observation,forecast]=await Promise.allSettled([
    series('getUltraSrtNcst',key,fetcher,now).then(d=>parseObservations(d.items,now)),
    series('getUltraSrtFcst',key,fetcher,now).then(d=>{
     const forecasts=parseForecasts(d.items,now);if(!forecasts.length)throw fail('KMA_NO_DATA');
     return {forecasts,issued_at:new Date(timestamp(d.base.base_date,d.base.base_time)).toISOString()};
    })
   ]);
   const obs=observation.status==='fulfilled'?observation.value:null,fc=forecast.status==='fulfilled'?forecast.value:null;
   let data;
   if(!obs&&!fc){
    data=cache?.lastGood?{...cache.lastGood,status:'STALE',weather:null,forecasts:[],forecast_status:'UNAVAILABLE',fetch_error:true,fallback_reason:'API_FAILED'}:unavailable(now,'API_FAILED');
   }else{
    // SKY is not in the observation service. Use the closest hourly forecast for
    // sky only; current observed PTY always takes precedence over forecast PTY.
    const closest=fc?.forecasts.filter(f=>Math.abs(Date.parse(f.at)-now)<=HOUR).sort((a,b)=>Math.abs(Date.parse(a.at)-now)-Math.abs(Date.parse(b.at)-now))[0];
    const weather=obs?.status==='OK'?weatherName(obs.precipitation_type,closest?.sky):null;
    data={...unavailable(now,'PARTIAL_API_FAILURE'),...obs,weather,forecasts:fc?.forecasts||[],forecast_status:fc?'OK':'UNAVAILABLE',forecast_issued_at:fc?.issued_at||null,sky_forecast_at:closest?.at||null,weather_basis:weather?(obs.precipitation_type>0?'OBSERVED_PRECIPITATION':'OBSERVED_PTY_FORECAST_SKY'):null};
    if(obs?.status==='OK'&&weather&&fc)delete data.fallback_reason;
    else if(obs?.status==='STALE')data.fallback_reason='STALE_OBSERVATION';
   }
   const errors={};if(observation.status==='rejected')errors.observation=diagnostic(observation.reason);if(forecast.status==='rejected')errors.forecast=diagnostic(forecast.reason);
   if(Object.keys(errors).length)data.upstream_errors=errors;
   if(activeKey===key){const good=data.status==='OK'&&data.forecast_status==='OK'&&data.weather;cache={data,fetched:now,ttl:good?5*MINUTE:MINUTE,lastGood:good?data:cache?.lastGood};}
   return data;
  })();
  inflight=task;
  try{return await task;}finally{if(inflight===task)inflight=null;}
 };
}
export const getWeather=createWeatherClient();
