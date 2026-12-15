import {explainRaw,modelFeatures} from '../shared/provided-hgb.mjs';
import {SPECIES,explainSpecies,observationZoneVisibility} from '../shared/species-hgb.mjs';
export function currentExplanation(live,connected,species=SPECIES.porcupine){
 const kind=live.source?.type,base=kind==='RECORDED_VIDEO'?'녹화 영상을 분석한 시험 결과에 따른 설명이에요. 실시간 관측이 아니에요.':kind==='LIVE_CAMERA'?'실시간 카메라 영상 분석과 위치 추정에 따른 설명이에요.':'영상 분석과 위치 추정에 따른 설명이에요.';
 const source=connected?'VIDEO_TRACKER':'EXAMPLE_STATE',note=connected?base+(live.tracking?.uncertain?' 지금은 개체 구분이나 위치 추적이 불확실한 구간이에요.':''):'영상 분석 결과가 아직 없어, 제공된 예시 상태를 바탕으로 설명해요.';
 if(connected&&live.source?.type==='RECORDED_VIDEO'&&live.source?.replay_policy==='TRACKER_REPLAY')return {current_reason:live.visible?(live.tracking?.visibility_basis==='RECENT_DETECTION'?'영상 분석 프로그램이 최근 탐지와 추적 결과를 바탕으로 보임 상태를 유지하고 있어요.':'영상 분석 프로그램에서 한 마리 이상 보임 상태로 전송됐어요.'):'영상 분석 프로그램에서 안 보임 상태로 전송됐어요. 탐지 누락이나 가려짐일 수 있어 은신 여부는 단정할 수 없어요.',current_reason_note:note,reason_source:source};
 if(connected&&live.tracking?.observation_status==='UNKNOWN')return {current_reason:'최근 관찰만으로 현재 보임 여부를 확정하기 어려워요.',current_reason_note:note,reason_source:source};
 if(live.visible)return {current_reason:connected?(live.tracking?.visibility_basis==='RECENT_DETECTION'?'최근 30초 안에 영상에서 한 마리 이상 확인됐어요. 방금 분석한 화면에서는 잠시 확인되지 않았어요.':'두 마리 중 한 마리 이상이 관람객에게 보이는 상태로 확인됐어요.'):'예시 상태에서는 두 마리 중 한 마리 이상이 보이는 것으로 설정돼 있어요.',current_reason_note:note,reason_source:source};
 const hidden=['zone_A','zone_B'].every(k=>observationZoneVisibility(species,live.state[k])===0);
 const current_reason=hidden?'두 마리 모두 시야에서 가려지는 은신처에 있을 가능성이 있어요.':'두 마리 모두 화면에서 확인되지 않았어요. 시야 밖에 있거나 물체에 가려졌을 가능성이 있어요.';
 return {current_reason,current_reason_note:note,reason_source:source};
}
const GROUPS=[
 {key:'activity',columns:[0,1,12,13,14],subject:'은신 상태와 최근 행동 기록'},
 {key:'rhythm',columns:[2,10,11],subject:'현재 시각과 일몰·먹이 시간까지의 간격'},
 {key:'weather',columns:[4,5,6,7,8,9],subject:'입력된 날씨·온습도·밝기 조건'},
 {key:'crowd',columns:[15,16],subject:'주말·혼잡 조건'},
 {key:'walk',columns:[3],subject:'걸어서 도착하기까지 남은 시간'},
];
export function predictionExplanation(model,state,now,forecast,walk){
 const explanation=explainRaw(model,modelFeatures(state,now,forecast,walk));
 const rhythm=`현재 시각(${state.time})과 일몰·오후 활동 시간대`;
 const activity=state.recent_visible_ratio<=.2?'최근 보이지 않았던 기록과 은신 상태':'최근 관찰 기록과 현재 관찰 상태';
 const subjects={activity,rhythm,weather:`기온 ${now.temp}°C·습도 ${now.humidity}% 등 날씨·밝기 조건`,crowd:`${state.weekend?'주말':'평일'} 여부와 혼잡도 가정`,walk:`약 ${Math.ceil(walk)}분 뒤 도착하는 이동 시간`};
 const factors=GROUPS.map(group=>({...group,score:group.columns.reduce((s,i)=>s+explanation.contributions[i],0)})).filter(g=>Math.abs(g.score)>.02).sort((a,b)=>Math.abs(b.score)-Math.abs(a.score)).slice(0,3);
 return {reasons:factors.map(g=>`${subjects[g.key]}: 보일 확률을 ${g.score>0?'높이는':'낮추는'} 쪽으로 반영됐어요.`),reason_factors:factors.map(g=>({key:g.key,direction:g.score>0?'HIGHER':'LOWER'})),explanation_method:'TREE_PATH_COUNT_REFERENCE',explanation_note:'모델이 참고한 정보에 대한 설명이며, 실제 행동 원인을 확인한 것은 아니에요.'};
}


export function speciesPredictionExplanation(model,state,now,forecast,walk,scenario){
 const effects=explainSpecies(model,state,now,forecast,walk);
 const definitions=[
  ['activity',/^(zA_|zB_|prev_|dwell$|recent_vis$)/,scenario?'시연 구역과 최근 활동':'입력된 구역과 최근 활동'],
  ['rhythm',/^(hour|to_sunset|to_feed)$/,`현재 시각(${state.time})과 일몰·오후 활동 시간대`],
  ['weather',/^(wnow_|warr_|temp_|humid_|light_)/,`기온 ${now.temp}°C·습도 ${now.humidity}% 등 날씨·밝기 조건`],
  ['weekend',/^weekend$/,state.weekend?'주말 조건':'평일 조건'],
  ['walk',/^n$/,`약 ${Math.ceil(walk)}분 뒤 도착하는 이동 시간`],
 ];
 const factors=definitions.map(([key,pattern,label])=>({key,label,score:Object.entries(effects).filter(([name])=>pattern.test(name)).reduce((total,[,value])=>total+value,0)}))
  .filter(f=>Math.abs(f.score)>.02).sort((a,b)=>Math.abs(b.score)-Math.abs(a.score)).slice(0,3);
 if(Math.abs(effects.crowd)>1e-9)factors.push({key:'crowd',label:`혼잡도 고정값 (${state.crowd})`,score:effects.crowd});
 return {
  reasons:factors.map(f=>`${f.label} · 보일 확률을 ${f.score>0?'높이는':'낮추는'} 쪽으로 반영됐어요.`),
  reason_factors:factors.map(f=>({key:f.key,direction:f.score>0?'HIGHER':'LOWER'})),
  explanation_method:'TREE_PATH_REFERENCE',
  explanation_note:'모델이 참고한 입력의 영향이에요.',
 };
}
