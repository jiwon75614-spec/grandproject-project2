import defaults from '../shared/porcupine-inputs.json' with {type:'json'};
import manifest from '../shared/porcupine-manifest.json' with {type:'json'};
import compressed from '../shared/porcupine-model-data.mjs';
import {parseForest,predictForWeb,nearestHorizon} from '../shared/porcupine-rf.mjs';
export {defaults,manifest};
let modelPromise;
export function compressedModelBytes(){return Uint8Array.from(atob(compressed),c=>c.charCodeAt(0));}
export async function loadForest(){
 if(!modelPromise)modelPromise=(async()=>{const stream=new Response(compressedModelBytes()).body.pipeThrough(new DecompressionStream('gzip'));return parseForest(await new Response(stream).arrayBuffer());})().catch(e=>{modelPromise=null;throw e;});
 return modelPromise;
}
export function validatePorcupineInput(input){
 if(!input||typeof input.time_str!=='string'||!/^([01]\d|2[0-3]):[0-5]\d$/.test(input.time_str)||!Number.isFinite(input.walk_min)||input.walk_min<0||input.walk_min>120)throw Error('INVALID_PORCUPINE_INPUT');
 if(!input.now||!input.forecast||!manifest.weathers?.includes(input.now.weather)||!manifest.weathers.includes(input.forecast.weather))throw Error('INVALID_PORCUPINE_WEATHER');
 for(const [v,min,max] of [[input.now.temp,-40,60],[input.now.humidity,0,100],[input.now.light,0,200000],[input.forecast.temp,-40,60]])if(typeof v!=='number'||!Number.isFinite(v)||v<min||v>max)throw Error('INVALID_PORCUPINE_SENSOR');
 return {time_str:input.time_str,now:{weather:input.now.weather,temp:input.now.temp,humidity:input.now.humidity,light:input.now.light},forecast:{weather:input.forecast.weather,temp:input.forecast.temp},walk_min:input.walk_min};
}
export function demoInput(walk_min,now=Date.now()){
 // Current environment/forecast adapter only. No live animal location or replay state.
 const time_str=new Date(now).toLocaleTimeString('en-GB',{hour:'2-digit',minute:'2-digit',hourCycle:'h23',timeZone:'Asia/Seoul'});
 return {time_str,now:{...defaults.now},forecast:{...defaults.forecast},walk_min};
}
export async function porcupinePrediction(input,{currentVisible,officialClosed=false,scenario=false,forestProvider=loadForest}={}){
 input=validatePorcupineInput(input);
 const [h,m]=input.time_str.split(':').map(Number),minute=h*60+m,arrival=minute+input.walk_min;
 const base={animal_id:'african_porcupine',animal:'아프리카 포큐파인',eta_minutes:input.walk_min,arrive_in_min:input.walk_min,probability:null,visible_prob:null,requires_current_location:false,now_weather:input.now.weather,forecast_weather:input.forecast.weather,forecast_is_demo:true,input_provider:scenario?'MANUAL_SCENARIO':defaults.input_provider,data_kind:'SYNTHETIC',badge:'시범 예측',model_version:'porcupine-visibility-no-location-2',model_id:manifest.model_id,model_horizon_minutes:nearestHorizon(input.walk_min),predicted_at:new Date().toISOString(),inputs:input,reasons:[],warnings:[],method_note:'과거 행동 로그로 학습한 시범 예측입니다. 센서·예보는 가정값입니다.'};
 if(officialClosed)return {...base,prediction_status:'CLOSED',level:'CLOSED',label:'관람 중단'};
 if(minute<defaults.viewing_hours.open*60||minute>=defaults.viewing_hours.close*60||arrival>=defaults.viewing_hours.close*60)return {...base,prediction_status:'OUTSIDE_VIEWING_HOURS',level:'CLOSED',label:'관람 시간이 아니에요'};
 if(currentVisible&&input.walk_min<=defaults.nearby_walk_minutes)return {...base,prediction_status:'NEARBY_VISIBLE_RULE',label:'도착해도 보여요',level:'HIGH',rule_walk_minutes:defaults.nearby_walk_minutes,reasons:['현재 보이며 지정한 가까운 도보 범위 안에 있어 기존 규칙을 적용했습니다.']};
 const result=predictForWeb(await forestProvider(),input),probability=result.visible_prob;
 return {...base,...result,prediction_status:'SYNTHETIC_RF',probability,label:Math.round(probability*100)+'%',level:probability>=.6?'HIGH':probability>=.3?'MEDIUM':'LOW',warnings:input.walk_min>30?['30분을 넘는 이동 시간에는 모델의 최대 예측 간격인 30분 결과를 사용합니다.']:[]};
}
