// Sensitivity analysis of the ORIGINAL fitted HGB, not a new model or confidence interval.
import {predictForWeb,ZONES,HORIZONS} from '../shared/provided-hgb.mjs';
export function predictionContext(live,connected,mode='LIVE'){
 const s=live.state,detail=live.detail||live.animals||[],flags=live.tracking?.flags||[];
 if(mode==='SCENARIO')return {states:[s],uncertain:false,history_complete:true};
 const choices=detail.map((a,i)=>{
  const zone=s[i?'zone_B':'zone_A'];
  // A hidden or never-observed animal can also have been missed in a visible area.
  const trusted=connected&&a.zone_basis==='OBSERVED'&&a.visible&&a.position_confidence>=.6&&!flags.length;
  return trusted?[zone]:ZONES;
 });
 while(choices.length<2)choices.push(ZONES);
 const short=live.tracking?.history_complete===false||flags.includes('SEGMENT_BOUNDARY');
 const dwell=short?[...new Set([s.dwell_A,30,120])]:[s.dwell_A];
 const recent=short?[...new Set([s.recent_visible_ratio,0,.5,1])]:[s.recent_visible_ratio];
 const states=[];
 for(const zone_A of choices[0])for(const zone_B of choices[1])for(const dwell_A of dwell)for(const recent_visible_ratio of recent)states.push({...s,zone_A,zone_B,dwell_A,recent_visible_ratio});
 return {states,uncertain:states.length>1,history_complete:!short};
}
export function probabilityEnvelope(model,state,weather,forecast,walk,context){
 const values=context.states.map(s=>predictForWeb(model,{...state,...s,time:state.time,sunset:state.sunset,weekend:state.weekend,crowd:state.crowd},weather,forecast,walk));
 const min=Math.min(...values),max=Math.max(...values);
 return {min,max,method:'INPUT_SENSITIVITY',cases:values.length,history_complete:context.history_complete,
  horizon_minutes:HORIZONS.reduce((best,x)=>Math.abs(x-walk)<Math.abs(best-walk)?x:best,HORIZONS[0]),
  note:context.history_complete?'가능한 위치를 바꿔 계산한 예측 범위예요. 통계적 신뢰구간이나 보장을 뜻하지 않아요.':'위치·체류 시간·최근 관찰 비율의 여러 가정을 비교한 범위예요. 통계적 신뢰구간이나 보장을 뜻하지 않아요.'};
}
