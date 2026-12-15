import {scenarioState} from './porcupine-demo.mjs';
import {recommendWait} from '../shared/wait-guidance.mjs';
import {currentExplanation,speciesPredictionExplanation} from './porcupine-reasons.mjs';
import demo from '../backend/spot_porcupine/1_web/demo_live_state.json' with {type:'json'};
import {predictForWeb} from '../shared/provided-hgb.mjs';
import {SPECIES,forecastHorizon,predictSpecies,estimateLight,observationZoneVisibility} from '../shared/species-hgb.mjs';
export const nativeEnabled=env=>env.PORCUPINE_NATIVE_ENABLED!=='0';
const finite=(x,a,b)=>typeof x==='number'&&Number.isFinite(x)&&x>=a&&x<=b;
export const CAMERA_STALE_MS=120000;
const DEMO_HOLD_STALE_MS=25000;
export const SOURCE_TYPES=['LIVE_CAMERA','RECORDED_VIDEO','SYNTHETIC_TEST','UNSPECIFIED'];
export const ANALYSIS_STATUSES=['OK','STARTING','CAMERA_LOST','DETECTOR_ERROR','ENDED','STOPPED'];
const TRACK_FLAGS=['CROSSING','POSSIBLE_DUPLICATE','EXTRA_DETECTIONS','IDENTITY_GUESS','SEGMENT_BOUNDARY'];
const BASES=['DETECTED','RECENT_DETECTION','NOT_DETECTED'];
const ZONE_BASES=['OBSERVED','RECENT_OBSERVATION','ESTIMATED_HIDDEN','PRIOR_ONLY'];
const text=(x,max)=>typeof x==='string'?x.replace(/[\u0000-\u001f\u007f]/g,'').slice(0,max):null;
const num=(x,a,b)=>finite(x,a,b)?x:null;
const int=(x,a,b)=>Number.isInteger(x)&&x>=a&&x<=b?x:null;
const kstTime=x=>{if(typeof x!=='string')return null;const t=Date.parse(/[zZ]|[+-]\d\d:\d\d$/.test(x)?x:x+'+09:00');return Number.isFinite(t)?new Date(t).toISOString():null;};
function sanitizeExtras(d,species){
 const knownZone=zone=>observationZoneVisibility(species,zone)!==undefined;
 const zoneMap=x=>x&&typeof x==='object'&&!Array.isArray(x)?Object.fromEntries(Object.entries(x).filter(([k,v])=>knownZone(k)&&finite(v,0,1e7)).map(([k,v])=>[k,Math.round(v*10)/10])):{};
 const src=d.source&&typeof d.source==='object'?d.source:{},an=d.analysis&&typeof d.analysis==='object'?d.analysis:{},tr=d.tracking&&typeof d.tracking==='object'?d.tracking:{};
 const source={type:SOURCE_TYPES.includes(src.type)?src.type:'UNSPECIFIED',label:text(src.label,120),pace:text(src.pace,20),video_time_sec:num(src.video_time_sec,0,864000),video_duration_sec:num(src.video_duration_sec,0,864000),segment_index:int(src.segment_index,0,100000),segment_count:int(src.segment_count,1,100000),replay_policy:src.type==='RECORDED_VIDEO'&&src.replay_policy==='TRACKER_REPLAY'?'TRACKER_REPLAY':null};
 const analysis={status:ANALYSIS_STATUSES.includes(an.status)?an.status:'OK',detector:text(an.detector,80),detector_mode:['LIVE_INFERENCE','CACHED_INFERENCE'].includes(an.detector_mode)?an.detector_mode:null,conf_threshold:num(an.conf_threshold,0,1),frame_interval_sec:num(an.frame_interval_sec,0,3600),frames_processed:int(an.frames_processed,0,1e9),infer_sec:num(an.infer_sec,0,3600),last_frame_at:kstTime(an.last_frame_at),animal_boxes:int(an.animal_boxes,0,100)};
 const tracking={confidence:num(tr.confidence,0,1),uncertain:typeof tr.uncertain==='boolean'?tr.uncertain:null,flags:Array.isArray(tr.flags)?tr.flags.filter(f=>TRACK_FLAGS.includes(f)):[],visibility_basis:BASES.includes(tr.visibility_basis)?tr.visibility_basis:null,location_estimated:typeof tr.location_estimated==='boolean'?tr.location_estimated:null,history_seconds:num(tr.history_seconds,0,1e7),history_complete:typeof tr.history_complete==='boolean'?tr.history_complete:null,observation_status:['VISIBLE','HIDDEN','UNKNOWN'].includes(tr.observation_status)?tr.observation_status:null};
 const detail=d.animals.map(a=>({id:text(a.id,8),visible:a.visible,zone:knownZone(a.zone)?a.zone:null,zone_basis:ZONE_BASES.includes(a.zone_basis)?a.zone_basis:null,last_observed_zone:knownZone(a.last_observed_zone)?a.last_observed_zone:null,estimated_hidden_zone:knownZone(a.estimated_hidden_zone)?a.estimated_hidden_zone:null,hidden_probs:zoneMap(a.hidden_probs),position_confidence:num(a.position_confidence,0,1),last_seen_at:kstTime(a.last_seen_at),current_zone_dwell_sec:num(a.current_zone_dwell_sec,0,1e7),zone_seconds:{observed:zoneMap(a.zone_seconds?.observed),estimated:zoneMap(a.zone_seconds?.estimated)}}));
 const vis=d.visibility&&typeof d.visibility==='object'?d.visibility:{};
 return {schema:text(d.schema,40),seq:int(d.seq,0,Number.MAX_SAFE_INTEGER),session_id:typeof d.session_id==='string'&&/^[A-Za-z0-9_-]{1,64}$/.test(d.session_id)?d.session_id:null,source,analysis,tracking,detail,recent_ratio_5min:num(vis.recent_ratio_5min,0,1),last_observed_at:kstTime(d.last_observed_at)};
}
function validateCore(d,now,species){
 const time=typeof d?.updated==='string'?Date.parse(/[zZ]|[+-]\d\d:\d\d$/.test(d.updated)?d.updated:d.updated+'+09:00'):NaN;
 if(!Number.isFinite(time)||time>now+30000||now-time>300000||typeof d.visible!=='boolean'||!Array.isArray(d.animals)||d.animals.length!==2||!d.animals.every(a=>a&&typeof a.visible==='boolean')||d.visible!==d.animals.some(a=>a.visible))throw Error('INVALID_LIVE_STATE');
 const s=d.state;if(!s||!['zone_A','zone_B','prev_zone_A'].every(k=>observationZoneVisibility(species,s[k])!==undefined)||!Number.isInteger(s.dwell_A)||!finite(s.dwell_A,0,10080)||!finite(s.recent_visible_ratio,0,1))throw Error('INVALID_LIVE_STATE');
 if(['zone_A','zone_B'].some((key,index)=>s[key]==='덤불 뒤'&&d.animals[index].visible))throw Error('INVALID_LIVE_STATE');
 return {updated:new Date(time).toISOString(),visible:d.visible,animals:d.animals.map(a=>({visible:a.visible})),state:{zone_A:s.zone_A,zone_B:s.zone_B,prev_zone_A:s.prev_zone_A,dwell_A:s.dwell_A,recent_visible_ratio:s.recent_visible_ratio}};
}
export function validateLiveState(d,now=Date.now(),species=SPECIES.porcupine){
 const live={...validateCore(d,now,species),...sanitizeExtras(d,species)};
 if(d.analysis?.demo_holding===true){
  const lastFrame=Date.parse(live.analysis.last_frame_at);
  if(species!==SPECIES.porcupine||live.source.type!=='RECORDED_VIDEO'||!live.session_id||
     live.analysis.status!=='OK'||!(live.analysis.detector_mode==='LIVE_INFERENCE'||
       isRecordedReplay(live)&&live.analysis.detector_mode==='CACHED_INFERENCE')||
     !Number.isFinite(lastFrame)||lastFrame>Date.parse(live.updated))throw Error('INVALID_LIVE_STATE');
  live.analysis.demo_holding=true;
 }
 return live;
}
export function cameraSummary(d,connected,reason,now=Date.now()){
 if(!d)return {connected:false,kind:null,status:null,reason,updated_at:null,last_observed_at:null,visibility_basis:null,tracking_uncertain:null,location_estimated:null,video_time_sec:null,segment_index:null,segment_count:null,age_sec:null};
 const src=d.source||{},an=d.analysis||{},tr=d.tracking||{};
 return {connected,replay_policy:src.replay_policy||null,kind:src.type||'UNSPECIFIED',status:an.status||'OK',reason,updated_at:d.updated,last_observed_at:d.last_observed_at??null,visibility_basis:tr.visibility_basis??null,tracking_uncertain:tr.uncertain??null,location_estimated:tr.location_estimated??null,video_time_sec:src.video_time_sec??null,segment_index:src.segment_index??null,segment_count:src.segment_count??null,age_sec:Math.max(0,Math.round((now-Date.parse(d.updated))/1000)),demo_holding:connected&&an.demo_holding===true};
}
export async function readCamera(env,now=Date.now(),species=SPECIES.porcupine){
 const row=env.DB?await env.DB.prepare(`SELECT document, updated_at FROM porcupine_runtime WHERE slot='${species.cameraSlot}'`).first():null;
 let stored=null,reason='NO_CAMERA_DATA';
 if(row){try{stored=JSON.parse(row.document);const age=now-Date.parse(stored.updated);const status=stored.analysis?.status||'OK';
  const ttl=stored.analysis?.demo_holding?DEMO_HOLD_STALE_MS:CAMERA_STALE_MS;
  if(!Number.isFinite(age)||age>ttl)reason='STALE';
  else if(status!=='OK')reason=status;
  else{const d={...stored,...validateCore(stored,now,species)};return {live:d,connected:true,updated_at:d.updated,camera:cameraSummary(d,true,null,now)};}
 }catch{reason='INVALID';}}
 return {live:species.example,connected:false,updated_at:null,camera:cameraSummary(stored&&stored.updated?stored:null,false,reason,now)};
}
// The uploader owns the recorded replay decision. Do not reinterpret its visible
// value from detection metadata: terminal, uploaded state and website must agree.
export function isRecordedReplay(live){return live?.source?.type==='RECORDED_VIDEO'&&live.source.replay_policy==='TRACKER_REPLAY';}
export function cameraVisibility(camera){
 if(!camera.connected)return null;
 const live=camera.live;
 if(!isRecordedReplay(live)&&(live.tracking?.observation_status==='UNKNOWN'||live.tracking?.visibility_basis==='RECENT_DETECTION'))return null;
 return !!live.visible;
}

export function evaluateStatus(model,payload,live=demo,camera=false,now=Date.now()){
 const kst=new Date(now+9*3600000),minute=kst.getUTCHours()*60+kst.getUTCMinutes(),toFeed=14*60-minute;
 const result={animal:'아프리카 포큐파인',visible_now:!!live.visible,camera_connected:camera,feeding_soon:toFeed>=0&&toFeed<=30,pilot:true,arrive_in_min:payload.walk_min,forecast_weather:payload.forecast.weather,visible_prob:null,message:null};
 const state={...live.state,time:String(kst.getUTCHours()).padStart(2,'0')+':'+String(kst.getUTCMinutes()).padStart(2,'0'),sunset:payload.sunset,weekend:[0,6].includes(kst.getUTCDay()),crowd:payload.crowd};
 result.visible_prob=predictForWeb(model,state,payload.now_weather,payload.forecast,payload.walk_min);return result;
}
export function animalStateSource(mode,camera){
 if(mode==='SCENARIO')return 'SCENARIO';
 if(!camera.connected)return 'EXAMPLE_STATE';
 return {LIVE_CAMERA:'LIVE_VIDEO_ANALYSIS',RECORDED_VIDEO:'RECORDED_VIDEO_ANALYSIS',SYNTHETIC_TEST:'SYNTHETIC_TEST_FRAME'}[camera.camera?.kind]||'VIDEO_ANALYSIS_UNLABELED';
}
export async function nativeStatus(payload,env,mode='LIVE',now=Date.now(),species=SPECIES.porcupine,liveCamera){
 const scenario=mode==='SCENARIO';
 const camera=scenario
  ? {live:scenarioState(payload.scenario_state,species),connected:false,camera:{...cameraSummary(null,false,'SCENARIO',now),kind:'SCENARIO'}}
  : liveCamera??await readCamera(env,now,species);
 const at=scenario?Date.parse(payload.scenario_now):camera.live.forecast_hold?.at??now;
 const kst=new Date(at+9*3600000),hour=kst.getUTCHours(),minute=kst.getUTCMinutes();
 const clock=kst.toISOString().slice(11,16);
 const state={...camera.live.state,time:clock,sunset:payload.sunset,weekend:[0,6].includes(kst.getUTCDay())};
 if(species===SPECIES.macaque)state.crowd=species.crowd;
 const weather={...payload.now_weather,light:payload.now_weather.light??estimateLight(payload.now_weather.weather,hour*60+minute)};
 const toFeed=species.model.feed_time-hour*60-minute;
 const result={
  animal:species.name,visible_now:scenario?!!camera.live.visible:cameraVisibility(camera),camera_connected:camera.connected,
  feeding_soon:toFeed>=0&&toFeed<=30,pilot:true,arrive_in_min:payload.walk_min,forecast_weather:payload.forecast.weather,
  visible_prob:null,message:null,camera:camera.camera,animal_state_source:animalStateSource(mode,camera),
  probability_range:null,forecast_horizon_minutes:forecastHorizon(species.model,payload.walk_min),
  model_version:species.version,
 };
 const current=currentExplanation(camera.live,camera.connected,species);
 if(scenario)current.current_reason_note='설정 화면에서 선택한 시연용 예시 상태를 바탕으로 설명해요.';
 const coldNow=weather.temp<0;
 const coldArrival=payload.forecast.temp<0;
 if(coldNow||coldArrival){
  const message=coldNow?'기온이 0℃ 미만이라 지금은 방사하지 않아요.':'도착할 때 기온이 0℃ 미만으로 예보돼 방사하지 않을 수 있어요.';
  const basis=species.id===SPECIES.porcupine.id?'어린이대공원 겨울철 관람 기준':'SPOT 일본원숭이 예측 기준';
  return {...result,visible_prob:0,on_display:false,temperature_limited:true,message,
   reasons:[basis+'에 따라 0℃ 미만이면 예측을 0%로 표시해요.'],
   reason_factors:[{key:'temperature',direction:'LOWER'}]};
 }
 const context={...result,...current,on_display:true};
 if(payload.walk_min>Math.max(...species.model.horizons))return {...context,out_of_model_range:true,message:'도보 30분 이내에서 예측할 수 있어요.',reasons:[]};
 const probabilityAt=n=>predictSpecies(species.model,state,weather,payload.forecast,n);
 const visible_prob=probabilityAt(payload.walk_min);
 const wait_guidance=recommendWait({walk_min:payload.walk_min,arrival_probability:visible_prob,at,pointProbability:probabilityAt});
 return {...context,visible_prob,wait_guidance,...speciesPredictionExplanation(species.model,state,weather,payload.forecast,payload.walk_min,scenario)};
}
