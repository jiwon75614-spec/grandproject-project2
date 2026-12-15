import {SPECIES} from '../shared/species-hgb.mjs';
export const SCENARIO_STATES=[
 {id:'resting',label:'둘 다 은신처에서 쉬는 중 · 기본 예시',description:'제공 파일의 기본 상태: 휴식 40분, 최근 보임 비율 0%.'},
 {id:'rested',label:'둘 다 은신처에서 오래 쉰 상태',description:'발표용 가정: 휴식 120분, 최근 보임 비율 0%.'},
 {id:'active',label:'한 마리 이상 밖에서 보이는 상태',description:'발표용 가정: 보이는 구역에서 활동 중, 최근 보임 비율 80%.'},
];
export function scenarioState(id='resting',species=SPECIES.porcupine){
 if(!SCENARIO_STATES.some(s=>s.id===id))throw Error('INVALID_SCENARIO_STATE');
 const state=structuredClone(species.example);
 const hidden=state.state.zone_B,previous=state.state.prev_zone_A;
 if(id==='rested'){state.state.dwell_A=120;}
 if(id==='active'){
  state.visible=true;state.animals=[{id:'A',visible:true,zone:'관람창앞'},{id:'B',visible:false,zone:hidden}];
  state.state={zone_A:'관람창앞',zone_B:hidden,prev_zone_A:previous,dwell_A:5,recent_visible_ratio:.8};
 }return state;
}
function exampleDate(now){const day=new Date(now+9*3600000);day.setUTCDate(day.getUTCDate()-((day.getUTCDay()+2)%7));return day.toISOString().slice(0,10);}
export function demoPresentations(now=Date.now()){
 const date=exampleDate(now),base={walk_min:12,now_weather:{weather:'흐림',temp:9,humidity:60,light:null},forecast:{weather:'흐림',temp:9},sunset:'17:17'};
 return [
  {id:'feeding_soon',title:'높은 확률 예시',description:'오후 · 은신처에서 오래 쉰 상태',payload:{...base,scenario_now:date+'T13:45:00+09:00',scenario_state:'rested'}},
  {id:'wait_then_watch',title:'대기 추천 예시',description:'도착 때는 낮고 잠시 기다리면 높아지는 상황',payload:{...base,walk_min:8.2,scenario_now:date+'T13:40:00+09:00',scenario_state:'resting'}},
  {id:'active_now',title:'현재 보이는 예시',description:'한 마리 이상 밖에서 활동하는 상태',payload:{...base,scenario_now:date+'T13:45:00+09:00',scenario_state:'active'}},
 ];
}
export function presentationRequest(id,walk_min,now=Date.now()){
 const preset=demoPresentations(now).find(p=>p.id===id);if(!preset)throw Error('INVALID_PRESENTATION');
 return {payload:{...preset.payload,walk_min},meta:{weather_source:'SCENARIO',forecast_source:'SCENARIO',light_source:'SCENARIO',presentation:{id:preset.id,title:preset.title,description:preset.description,time:preset.payload.scenario_now.slice(11,16),weather:preset.payload.now_weather.weather,temp:preset.payload.now_weather.temp}}};
}
export function presentationAnimal(animal,id,now=Date.now()){
 const preset=demoPresentations(now).find(p=>p.id===id);if(!preset)throw Error('INVALID_PRESENTATION');const state=scenarioState(preset.payload.scenario_state);
 return {...animal,visibility:state.visible?'VISIBLE':'INVISIBLE',data_source:'SCENARIO',stale:false,last_updated:null,official_status:'UNKNOWN',camera_connected:false,pilot:true};
}
