import React from 'react';
import {Sparkles,ChevronDown} from 'lucide-react';
type Props={prediction:any;loading:boolean;eta:number;live?:any};
const icons:Record<string,string>={'맑음':'☀️','흐림':'☁️','비':'🌧️'};
export default function PorcupinePrediction({prediction:p,loading,eta,live}:Props){
 const nearby=p.prediction_status==='NEARBY_VISIBLE_RULE',message=p.message||(p.prediction_status==='OUTSIDE_VIEWING_HOURS'?p.label:null),provided=p.source_function==='get_porcupine_status';
 const probability=p.visible_prob??p.probability,showPercent=provided&&!nearby&&(!message||p.temperature_limited)&&probability!=null;
 const waiting=p.wait_guidance;
 const percentLabel=`${Math.round(probability*100)}%`;
 const scenario=p.mode==='SCENARIO';
 const connected=!scenario&&(live?.camera_connected??p.camera_connected)===true;
 const meta=p.input_meta||{};
 const liveMatchesPrediction=!live||live.visibility===(p.visible_now?'VISIBLE':'INVISIBLE');
 const showCurrentReason=!!p.current_reason&&(scenario||connected&&liveMatchesPrediction);
 const hasReasons=showCurrentReason||p.reasons?.length>0;
 const label=loading&&!provided?'확인 중':message||(p.prediction_status==='DATA_UNAVAILABLE'?'잠시 후 다시 확인해 주세요':p.label)||(probability!=null?Math.round(probability*100)+'%':'확인 중');
 return <div className="prediction porcupine-prediction probability-first">
  {p.presentation&&<div className="presentation-banner"><strong>선택한 관찰 조건</strong><span>{p.presentation.time} · {p.presentation.weather} {p.presentation.temp}°C</span><a href="/">기본 화면</a></div>}
  <div className="prediction-title"><Sparkles size={17}/><b>{nearby?'가까운 곳에서 만나기':showPercent?'도착할 때 보일 확률':'관람 안내'}</b>{showPercent&&<span className="prediction-eta">약 {Math.ceil(eta)}분 후</span>}</div>
  <div className="prediction-value probability-focus"><strong className={'probability-hero '+(showPercent?'is-percent':'is-message')} data-level={p.level} aria-label={showPercent?`도착 시 보일 확률 ${percentLabel}`:undefined}>{showPercent?<>{Math.round(probability*100)}<span className="percent-unit">%</span></>:label}</strong></div>
  {p.temperature_limited&&message&&<p className="arrival-forecast">{message}</p>}
  {p.animal_state_source==='EXAMPLE_STATE'&&<p className="arrival-forecast">예시 상태로 계산한 예측이에요.</p>}
  {!message&&waiting&&waiting.status!=='NEARBY_VISIBLE'&&<section className={'wait-guidance wait-'+waiting.status.toLowerCase()} aria-label="도착 후 대기 안내"><div className="wait-heading"><span>조금 기다린다면?</span><small>추천 기준 {Math.round(waiting.threshold*100)}%</small></div><strong>{waiting.message}</strong><p>{waiting.detail}</p>{waiting.status==='WAIT_RECOMMENDED'&&waiting.target_at&&<small className="wait-target">예상 관찰 시각 {new Date(waiting.target_at).toLocaleTimeString('ko-KR',{hour:'2-digit',minute:'2-digit',hourCycle:'h23',timeZone:'Asia/Seoul'})}</small>}</section>}
  {!nearby&&probability!=null&&<p className="arrival-forecast"><span aria-hidden="true">{icons[p.forecast_weather]||'☁️'}</span>도착할 때 날씨: {p.forecast_weather}<small>{meta.forecast_source==='DEMO_FALLBACK'?'(예비값)':meta.forecast_source==='CURRENT_WEATHER_ASSUMPTION'?'(현재 날씨 유지 가정)':scenario?'(가정)':''}</small></p>}
  {p.feeding_soon&&<p className="feeding-soon">맑은 날 오후에 먹이를 주는 경우가 많아요</p>}
  {(hasReasons||meta.weather_source)&&<details className="prediction-explanation"><summary><span>{showCurrentReason&&!p.visible_now?'왜 안 보이나요?':'왜 이렇게 예측했나요?'}</span><ChevronDown size={17}/></summary><div className="explanation-content">
   {showCurrentReason&&<div className="visibility-reason" aria-label={p.visible_now?'현재 관찰 정보':'안 보이는 이유'}><strong>{p.visible_now?'현재 관찰 정보':'안 보이는 이유 · 추정'}</strong><p>{p.current_reason}</p><small>관찰 상태를 바탕으로 한 추정이며, 동물의 실제 행동 원인과 다를 수 있어요.</small></div>}
   {p.reasons?.length>0&&<div className="prediction-reasons" aria-label={nearby?'안내 기준':'예측 이유'}><strong>{nearby?'안내 기준':'이 확률이 나온 이유'}</strong><ul>{p.reasons.map((r:string,i:number)=><li key={i}>{r}</li>)}</ul></div>}
   {!scenario&&meta.weather_source&&<div className="prediction-reasons"><strong>예측에 쓴 입력</strong><p>현재 날씨: {meta.weather_condition_source==='DEMO_FALLBACK'?'예비값':'기상청'} · 온습도: {meta.weather_source==='DEMO_FALLBACK'?'예비값 포함':'기상청'}<br/>도착 날씨: {meta.forecast_source==='EXISTING_FORECAST'?`기상청 초단기예보${meta.forecast_at?' · '+new Date(meta.forecast_at).toLocaleTimeString('ko-KR',{hour:'2-digit',minute:'2-digit',timeZone:'Asia/Seoul'}):''}`:meta.forecast_source==='DEMO_FALLBACK'?'예비값':'현재 날씨 유지 가정'}<br/>조도 {meta.light_source==='ESTIMATED'?'날씨·시각으로 추정':'입력값'}{meta.crowd_source==='FIXED'&&` · 혼잡도 고정값 ${meta.crowd_value}`}</p></div>}
   {p.forecast_horizon_minutes&&<p className="waiting-method">이동 시간에 가장 가까운 {p.forecast_horizon_minutes}분 후 예측을 사용해요.</p>}
   {waiting&&<div className="waiting-method"><strong>대기 안내 기준</strong><p>{waiting.note}</p><small>추천 기준 {Math.round(waiting.threshold*100)}% · 추가 대기 최대 {waiting.max_wait_minutes}분 · 출발 후 최대 {waiting.forecast_limit_minutes}분 범위</small></div>}
  </div></details>}
 </div>;
}
