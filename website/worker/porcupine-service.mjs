import {presentationLocked} from './write-lock.mjs';
import {deviceUploadAuthorized} from './porcupine-device.mjs';
import {SCENARIO_STATES,demoPresentations,presentationRequest} from './porcupine-demo.mjs';
import {WAIT_POLICY} from '../shared/wait-guidance.mjs';
import {nativeEnabled,nativeStatus,readCamera,validateLiveState,cameraVisibility} from './porcupine-native.mjs';
import {getWeather} from './weather.mjs';
import {SPECIES,observationZoneVisibility} from '../shared/species-hgb.mjs';
const json=(value,status=200)=>Response.json(value,{status,headers:{'Cache-Control':'no-store'}});
const LEGACY_CROWD=.3;
export const SERVICE_SETTINGS={light:null,demo_temperature:9,demo_humidity:60,demo_weather:'흐림',nearby_minutes:WAIT_POLICY.nearby_minutes,heartbeat_seconds:20};
export const enabled=env=>env.PORCUPINE_SERVICE_ENABLED==='1';
export function normaliseWeather(value){if(!value)return null;if(/비|소나기|눈|진눈깨비/.test(value))return '비';if(/구름많|흐림/.test(value))return '흐림';if(/맑음|구름조금/.test(value))return '맑음';return null;}
export function sunsetForDate(now=Date.now()){
 const date=new Date(now+9*3600000),year=date.getUTCFullYear(),day=Math.floor((Date.UTC(year,date.getUTCMonth(),date.getUTCDate())-Date.UTC(year,0,0))/86400000),rad=Math.PI/180,lat=37.548,longitude=127.081;
 const t=day+(18-longitude/15)/24,M=.9856*t-3.289,L=((M+1.916*Math.sin(M*rad)+.020*Math.sin(2*M*rad)+282.634)%360+360)%360;
 let RA=Math.atan(.91764*Math.tan(L*rad))/rad;RA=(RA+360)%360;RA+=(Math.floor(L/90)*90-Math.floor(RA/90)*90);RA/=15;
 const sinDec=.39782*Math.sin(L*rad),cosDec=Math.cos(Math.asin(sinDec)),cosH=(Math.cos(90.833*rad)-sinDec*Math.sin(lat*rad))/(cosDec*Math.cos(lat*rad));
 const H=Math.acos(cosH)/rad/15,T=H+RA-.06571*t-6.622,local=((T-longitude/15+9)%24+24)%24,minutes=Math.round(local*60);
 return String(Math.floor(minutes/60)%24).padStart(2,'0')+':'+String(minutes%60).padStart(2,'0');
}
function finite(x,lo,hi){return typeof x==='number'&&Number.isFinite(x)&&x>=lo&&x<=hi;}
export function validateServiceResult(d){
 if(!d||typeof d.visible_now!=='boolean'||typeof d.camera_connected!=='boolean'||typeof d.feeding_soon!=='boolean'||typeof d.pilot!=='boolean'||!finite(d.arrive_in_min,0,120)||!['맑음','흐림','비'].includes(d.forecast_weather)||(d.visible_prob!==null&&!finite(d.visible_prob,0,1))||(d.message!==null&&typeof d.message!=='string'))throw Error('INVALID_PYTHON_RESULT');
 return {animal:'아프리카 포큐파인',visible_now:d.visible_now,camera_connected:d.camera_connected,feeding_soon:d.feeding_soon,pilot:d.pilot,arrive_in_min:d.arrive_in_min,forecast_weather:d.forecast_weather,visible_prob:d.visible_prob,message:d.message};
}
export function validatePayload(body){
 if(!body||!finite(body.walk_min,0,120)||!body.now_weather||!body.forecast)throw Error('INVALID_SERVICE_INPUT');
 const n=body.now_weather,f=body.forecast;
 if(!['맑음','흐림','비'].includes(n.weather)||!['맑음','흐림','비'].includes(f.weather)||!finite(n.temp,-60,65)||!finite(n.humidity,0,100)||(n.light!=null&&!finite(n.light,0,200000))||!finite(f.temp,-60,65)||(body.crowd!==undefined&&!finite(body.crowd,0,1))||!/^([01]\d|2[0-3]):[0-5]\d$/.test(body.sunset))throw Error('INVALID_SERVICE_INPUT');
 const result={walk_min:body.walk_min,now_weather:{weather:n.weather,temp:n.temp,humidity:n.humidity,light:n.light},forecast:{weather:f.weather,temp:f.temp},sunset:body.sunset};
 if(body.crowd!==undefined)result.crowd=body.crowd;
 if(body.scenario_state!=null){if(!body.scenario_now||!SCENARIO_STATES.some(s=>s.id===body.scenario_state))throw Error('INVALID_SCENARIO_STATE');result.scenario_state=body.scenario_state;}
 if(body.scenario_now!=null){const t=Date.parse(body.scenario_now);if(!Number.isFinite(t)||Math.abs(t-Date.now())>366*86400000)throw Error('INVALID_SCENARIO_TIME');result.scenario_now=new Date(t).toISOString();}
 return result;
}
export function contextFromWeather(weather,walk_min,now=Date.now()){
 const good=weather?.status==='OK',label=good?normaliseWeather(weather?.weather||weather?.condition):null;
 const tempOK=good&&finite(weather.temperature_c,-60,65),humidityOK=good&&finite(weather.humidity_pct,0,100);
 const temperature=tempOK?weather.temperature_c:SERVICE_SETTINGS.demo_temperature,humidity=humidityOK?weather.humidity_pct:SERVICE_SETTINGS.demo_humidity;
 const arrival=now+walk_min*60000,forecastGood=weather?.forecast_status==='OK'||weather?.forecast_status==null&&good;
 const forecasts=forecastGood&&Array.isArray(weather?.forecasts)?weather.forecasts.filter(f=>normaliseWeather(f.weather)&&finite(f.temperature_c,-60,65)&&Math.abs(Date.parse(f.at)-arrival)<=3600000):[];
 forecasts.sort((a,b)=>Math.abs(Date.parse(a.at)-arrival)-Math.abs(Date.parse(b.at)-arrival));const fc=forecasts[0];
 return {payload:{walk_min,now_weather:{weather:label||SERVICE_SETTINGS.demo_weather,temp:temperature,humidity,light:SERVICE_SETTINGS.light},forecast:{weather:fc?normaliseWeather(fc.weather):label||SERVICE_SETTINGS.demo_weather,temp:fc?fc.temperature_c:temperature},sunset:weather?.sunset||sunsetForDate(now)},meta:{weather_source:tempOK&&humidityOK?'EXISTING_KMA':'DEMO_FALLBACK',temperature_source:tempOK?'EXISTING_KMA':'DEMO_FALLBACK',humidity_source:humidityOK?'EXISTING_KMA':'DEMO_FALLBACK',weather_condition_source:label?'EXISTING_KMA':'DEMO_FALLBACK',forecast_source:fc?'EXISTING_FORECAST':label&&tempOK?'CURRENT_WEATHER_ASSUMPTION':'DEMO_FALLBACK',forecast_at:fc?.at||null,weather_observed_at:good?weather.observed_at||null:null,weather_condition_basis:label?weather.weather_basis||null:null,weather_fallback_reason:weather?.fallback_reason||null,light_source:'ESTIMATED',sunset_source:weather?.sunset?'EXISTING_WEATHER_API':'CALCULATED_DATE'}};
}
export function presentResult(raw,meta={},mode='LIVE',options={}){
 const d=validateServiceResult(raw),near=!options.modelOnly&&!d.message&&d.visible_now&&d.arrive_in_min<=SERVICE_SETTINGS.nearby_minutes;
 const p=d.visible_prob,level=d.message?'CLOSED':near?'HIGH':p===null?'UNKNOWN':p>=.6?'HIGH':p>=.3?'MEDIUM':'LOW';
 return {...d,animal_id:'african_porcupine',eta_minutes:d.arrive_in_min,probability:near||d.message?null:p,prediction_status:d.message?'OUTSIDE_VIEWING_HOURS':near?'NEARBY_VISIBLE_RULE':p===null?'DATA_UNAVAILABLE':'PROVIDED_PORCUPINE_SERVICE',label:d.message|| (near?'도착해도 보여요':p===null?'예측 연결 확인 중':Math.round(p*100)+'%'),level,model_version:'provided-hist-gradient-boosting',predicted_at:new Date().toISOString(),input_meta:meta,mode,reasons:[],warnings:[],source_function:'get_porcupine_status'};
}
async function snapshot(env){if(!env.DB)return null;const row=await env.DB.prepare("SELECT document, updated_at FROM porcupine_runtime WHERE slot='current'").first();return row?{...JSON.parse(row.document),updated_at:row.updated_at}:null;}
export async function serviceAnimal(env,animal,now=Date.now(),species=SPECIES.porcupine){
 if(nativeEnabled(env)||species===SPECIES.macaque){const camera=await readCamera(env,now,species),seen=cameraVisibility(camera);return {...animal,core:true,visibility:seen===null?'UNKNOWN':seen?'VISIBLE':'INVISIBLE',data_source:species===SPECIES.macaque?'MACAQUE_SERVICE':'PORCUPINE_SERVICE',stale:false,last_updated:camera.updated_at||camera.camera?.updated_at||null,camera_connected:camera.connected,camera:camera.camera,pilot:true};}
 let current=await snapshot(env);
 if(env.PORCUPINE_API_URL&&(!current||now-Date.parse(current.updated_at)>15000)){
  try{const context=contextFromWeather(await getWeather(env),5),result=await callDirect({...context.payload,crowd:LEGACY_CROWD},'LIVE',env);await saveSnapshot(env,result);current=await snapshot(env);}catch{current=null;}
 }
 if(!current||now-Date.parse(current.updated_at)>SERVICE_SETTINGS.heartbeat_seconds*1000)return {...animal,visibility:'UNKNOWN',data_source:'PORCUPINE_SERVICE',stale:true,camera_connected:false,pilot:true};
 return {...animal,visibility:current.result.visible_now?'VISIBLE':'INVISIBLE',data_source:'PORCUPINE_SERVICE',stale:false,last_updated:current.state_changed_at,camera_connected:current.result.camera_connected,pilot:current.result.pilot};
}
function bridgeAuth(request,env){const token=request.headers.get('authorization');return !!token&&(!!env.PORCUPINE_BRIDGE_TOKEN&&token===`Bearer ${env.PORCUPINE_BRIDGE_TOKEN}`||!!env.AI_WRITE_TOKEN&&token===`Bearer ${env.AI_WRITE_TOKEN}`);}
async function bodyJson(request,max=65536){if(Number(request.headers.get('content-length')||0)>max)throw Error('INVALID_BODY_SIZE');const text=await request.text();if(text.length>max)throw Error('INVALID_BODY_SIZE');return JSON.parse(text);}
async function saveSnapshot(env,raw){
 const result=validateServiceResult(raw),now=new Date().toISOString(),previous=await snapshot(env),same=previous&&['visible_now','camera_connected','pilot'].every(k=>previous.result[k]===result[k]);
 const document={result,state_changed_at:same?previous.state_changed_at:now};
 await env.DB.prepare("INSERT INTO porcupine_runtime(slot,document,updated_at) VALUES('current',?,?) ON CONFLICT(slot) DO UPDATE SET document=excluded.document,updated_at=excluded.updated_at").bind(JSON.stringify(document),now).run();
}
async function callDirect(payload,mode,env){
 const url=new URL(env.PORCUPINE_API_URL);if(url.protocol!=='https:')throw Error('INVALID_PYTHON_API_URL');
 const response=await fetch(url.origin+(mode==='SCENARIO'?'/api/porcupine/scenario':'/api/porcupine'),{method:'POST',headers:{'Content-Type':'application/json',...(env.PORCUPINE_API_TOKEN?{Authorization:'Bearer '+env.PORCUPINE_API_TOKEN}:{})},body:JSON.stringify(payload),redirect:'error',signal:AbortSignal.timeout(9000)});
 if(!response.ok)throw Error('PYTHON_API_UNAVAILABLE');return validateServiceResult(await response.json());
}
export async function liveRequest(env,services,eta,species=SPECIES.porcupine){
 const now=services.now?.()??Date.now();
 const camera=nativeEnabled(env)||species===SPECIES.macaque?await readCamera(env,now,species):undefined;
 const hold=camera?.live.forecast_hold;
 const weather=hold?hold.weather:await (services.getWeather||getWeather)(env);
 const {payload,meta}=contextFromWeather(weather,eta,hold?.at??now);
 return requestService(payload,meta,'LIVE',env,species,now,camera);
}
export async function requestService(payload,meta,mode,env,species=SPECIES.porcupine,at=Date.now(),camera){
 payload=validatePayload(payload);
 if(nativeEnabled(env)||species===SPECIES.macaque){
  const raw=await nativeStatus(payload,env,mode,at,species,camera);
  if(species===SPECIES.macaque)meta={...meta,crowd_source:'FIXED',crowd_value:species.crowd};
  const probability=raw.visible_prob;
  const status=raw.temperature_limited?'TEMPERATURE_LIMIT':raw.out_of_model_range?'OUT_OF_MODEL_RANGE':probability===null?'DATA_UNAVAILABLE':'PROVIDED_PORCUPINE_SERVICE';
  const level=raw.temperature_limited?'CLOSED':probability===null?'UNKNOWN':probability>=.6?'HIGH':probability>=.3?'MEDIUM':'LOW';
  return json({...raw,animal_id:species.id,eta_minutes:raw.arrive_in_min,probability,prediction_status:status,
   label:probability===null?(raw.message||'예측 연결 확인 중'):Math.round(probability*100)+'%',
   level,predicted_at:new Date(camera?.live.forecast_hold?.at??at).toISOString(),input_meta:meta,mode,warnings:[],source_function:'get_porcupine_status',
   presentation:meta.presentation||null,scenario_state:mode==='SCENARIO'?(payload.scenario_state||'resting'):null,implementation:'PROVIDED_HGB_WORKER'});
 }
 // The legacy Python model still expects light and crowd inputs.
 payload.now_weather.light??=15000;
 payload.crowd??=LEGACY_CROWD;
 if(env.PORCUPINE_API_URL){
  const result=await callDirect(payload,mode,env);if(mode==='LIVE'&&env.DB)await saveSnapshot(env,result);return json(presentResult(result,meta,mode));
 }
 if(!env.DB)return json({error:'DATABASE_NOT_CONNECTED'},503);
 const current=await snapshot(env);if(!current||Date.now()-Date.parse(current.updated_at)>20000)return json({error:'PYTHON_BRIDGE_OFFLINE',message:'Python 연결 프로그램을 확인해 주세요.'},503);
 const now=new Date().toISOString(),request_key=JSON.stringify([mode,payload,meta]);
 const old=await env.DB.prepare('SELECT id,result,status FROM porcupine_jobs WHERE request_key=? AND created_at>? AND expires_at>? ORDER BY created_at DESC LIMIT 1').bind(request_key,new Date(Date.now()-15000).toISOString(),now).first();
 if(old){if(old.status==='done')return json(presentResult(JSON.parse(old.result),meta,mode));if(old.status==='error')return json({error:'PYTHON_SERVICE_ERROR'},503);return json({request_id:old.id,status:'PENDING',retry_after_ms:600},202);}
 const pending=(await env.DB.prepare("SELECT COUNT(*) AS n FROM porcupine_jobs WHERE status IN ('pending','running') AND expires_at>?").bind(now).first())?.n||0;
 if(pending>=60)return json({error:'BUSY',message:'잠시 후 다시 확인해 주세요.'},429);
 await env.DB.prepare('DELETE FROM porcupine_jobs WHERE id IN (SELECT id FROM porcupine_jobs WHERE expires_at<? LIMIT 100)').bind(new Date(Date.now()-300000).toISOString()).run();
 const id=crypto.randomUUID();await env.DB.prepare("INSERT INTO porcupine_jobs(id,request_key,mode,payload,status,created_at,expires_at) VALUES(?,?,?,?,'pending',?,?)").bind(id,request_key,mode,JSON.stringify({input:payload,meta}),now,new Date(Date.now()+45000).toISOString()).run();
 return json({request_id:id,status:'PENDING',retry_after_ms:600},202);
}
export async function serviceRoutes(request,env,services={}){
 const url=new URL(request.url),path=url.pathname,now=new Date().toISOString();
 if(path==='/api/porcupine/config'&&request.method==='GET')return json({provider:'get_porcupine_status',implementation:nativeEnabled(env)?'PROVIDED_HGB_WORKER':'PYTHON_SERVICE',model:'HistGradientBoostingClassifier',settings:nativeEnabled(env)?SERVICE_SETTINGS:{...SERVICE_SETTINGS,crowd:LEGACY_CROWD},wait_policy:WAIT_POLICY,scenario_states:SCENARIO_STATES,demo_presets:demoPresentations(),sunset:sunsetForDate(),public_inputs:['walk_min','now_weather','forecast','sunset',...(nativeEnabled(env)?[]:['crowd'])]});
 if(path==='/api/porcupine/result'&&request.method==='GET'){
  const row=await env.DB.prepare('SELECT status,result,payload,mode,expires_at FROM porcupine_jobs WHERE id=?').bind(url.searchParams.get('id')).first();
  if(!row||row.expires_at<now)return json({error:'REQUEST_EXPIRED'},410);
  if(row.status==='error')return json({error:'PYTHON_SERVICE_ERROR'},503);
  if(row.status!=='done')return json({request_id:url.searchParams.get('id'),status:'PENDING',retry_after_ms:600},202);
  return json(presentResult(JSON.parse(row.result),JSON.parse(row.payload).meta,row.mode));
 }
 const routeSpecies=path.startsWith('/api/macaque')?SPECIES.macaque:SPECIES.porcupine;
 if(['/api/porcupine','/api/macaque'].includes(path)&&request.method==='GET'){
  const eta=Number(url.searchParams.get('walk_min'));
  if(!url.searchParams.has('walk_min')||!finite(eta,0,120))throw Error('INVALID_WALK_MIN');
  if(routeSpecies===SPECIES.porcupine&&url.searchParams.has('presentation')){
   const demo=presentationRequest(url.searchParams.get('presentation'),eta);
   return requestService(demo.payload,demo.meta,'SCENARIO',env);
  }
  return liveRequest(env,services,eta,routeSpecies);
 }
 if(['/api/porcupine/service-predict','/api/porcupine/predict','/api/macaque/service-predict'].includes(path)&&request.method==='POST'){
  const payload=validatePayload(await bodyJson(request,4096));
  return requestService(payload,{weather_source:'SCENARIO',forecast_source:'SCENARIO',light_source:payload.now_weather.light==null?'ESTIMATED':'SCENARIO'},payload.scenario_now?'SCENARIO':'LIVE',env,routeSpecies);
 }
 if(['/api/porcupine/live-state','/api/macaque/live-state'].includes(path)&&request.method==='POST'){
  const device=await deviceUploadAuthorized(request,env);
  if(presentationLocked(env)?!device:!bridgeAuth(request,env)&&!device)return json({error:'UNAUTHORIZED'},401);
  if(!env.DB)return json({error:'DATABASE_NOT_CONNECTED'},503);
  const incoming=await bodyJson(request,16384);
  const selectedSpecies=incoming?.species??(routeSpecies===SPECIES.macaque?'macaque':'porcupine');
  if(typeof selectedSpecies!=='string'||!Object.hasOwn(SPECIES,selectedSpecies)||routeSpecies===SPECIES.macaque&&selectedSpecies!=='macaque')throw Error('INVALID_SPECIES');
  const species=SPECIES[selectedSpecies];
  let observation=incoming;
  if(incoming?.species&&incoming.animals===undefined){
   const state=incoming.state??incoming;
   const animals=['zone_A','zone_B'].map((field,i)=>{
    const zone=state[field];
    return {id:i===0?'A':'B',zone,visible:observationZoneVisibility(species,zone)===1};
   });
   observation={...incoming,updated:incoming.updated??now,state,animals,visible:animals.some(animal=>animal.visible)};
  }
  let live=validateLiveState(observation,Date.now(),species);
  const previousRow=await env.DB.prepare(`SELECT document FROM porcupine_runtime WHERE slot='${species.cameraSlot}'`).first();
  const previous=previousRow?JSON.parse(previousRow.document):null;
  if(previous&&Date.parse(previous.updated)>=Date.parse(live.updated))return json({error:'OUT_OF_ORDER_OBSERVATION'},409);
  if(live.analysis.demo_holding){
   if(previous?.session_id===live.session_id&&previous.forecast_hold){
    live={...previous,updated:live.updated,seq:live.seq};
   }else{
    // Keep exactly one time and weather reading for the last recorded frame.
    live.forecast_hold={at:Date.parse(live.analysis.last_frame_at),weather:await (services.getWeather||getWeather)(env)};
   }
  }
  const stored=await env.DB.prepare(`INSERT INTO porcupine_runtime(slot,document,updated_at) VALUES('${species.cameraSlot}',?,?) ON CONFLICT(slot) DO UPDATE SET document=excluded.document,updated_at=excluded.updated_at WHERE json_extract(excluded.document,'$.updated')>json_extract(porcupine_runtime.document,'$.updated')`).bind(JSON.stringify(live),now).run();
  if(stored.meta?.changes===0)return json({error:'OUT_OF_ORDER_OBSERVATION'},409);
  return json({ok:true,updated:live.updated,species:selectedSpecies});
 }
 if(path.startsWith('/api/porcupine/bridge/')){
  if(!bridgeAuth(request,env))return json({error:'UNAUTHORIZED'},401);
  if(request.method!=='POST')return json({error:'METHOD_NOT_ALLOWED'},405);
  if(path.endsWith('/lease')){
   const expiry=new Date(Date.now()+25000).toISOString(),lease_token=crypto.randomUUID();
   const jobs=(await env.DB.prepare("UPDATE porcupine_jobs SET status='running',lease_until=?,lease_token=? WHERE id IN (SELECT id FROM porcupine_jobs WHERE expires_at>? AND (status='pending' OR (status='running' AND lease_until<?)) ORDER BY created_at LIMIT 5) RETURNING id,mode,payload,lease_token").bind(expiry,lease_token,now,now).all()).results;
   const context=contextFromWeather(await (services.getWeather||getWeather)(env),5);
   return json({context:{...context.payload,crowd:LEGACY_CROWD},jobs:jobs.map(j=>({...j,payload:JSON.parse(j.payload).input}))});
  }
  if(path.endsWith('/complete')){
   const body=await bodyJson(request),results=body.results;if(!Array.isArray(results)||results.length>5)throw Error('INVALID_RESULTS');
   for(const item of results){const row=await env.DB.prepare('SELECT id,payload FROM porcupine_jobs WHERE id=? AND lease_token=? AND status=\'running\'').bind(item.id,item.lease_token).first();if(!row)continue;
    if(item.error){await env.DB.prepare("UPDATE porcupine_jobs SET status='error' WHERE id=? AND lease_token=?").bind(item.id,item.lease_token).run();continue;}
    const result=validateServiceResult(item.result);if(result.arrive_in_min!==JSON.parse(row.payload).input.walk_min)throw Error('INVALID_RESULT_ETA');await env.DB.prepare("UPDATE porcupine_jobs SET status='done',result=? WHERE id=? AND lease_token=?").bind(JSON.stringify(result),item.id,item.lease_token).run();
   }
   if(body.heartbeat)await saveSnapshot(env,body.heartbeat);
   return json({ok:true,completed:results.length});
  }
  return json({error:'NOT_FOUND'},404);
 }
 return null;
}
