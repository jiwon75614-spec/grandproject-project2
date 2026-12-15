const form=document.querySelector('#rf-form'),result=document.querySelector('#rf-result'),error=document.querySelector('#error');
const node=(tag,value,cls)=>{const el=document.createElement(tag);el.textContent=value;if(cls)el.className=cls;return el;};
let seq=0;let scenarioConfig=null;
form.addEventListener('submit',async event=>{
 event.preventDefault();if(!form.reportValidity())return;
 const current=++seq,data=new FormData(form),number=key=>Number(data.get(key)),button=form.querySelector('button');
 button.disabled=true;button.textContent='계산 중';error.textContent='';
 const input={scenario_state:data.get('scenario_state'),scenario_now:data.get('date')+'T'+data.get('time_str')+':00+09:00',sunset:'17:17',crowd:0.3,now_weather:{weather:data.get('weather'),temp:number('temp'),humidity:number('humidity'),light:data.get('light')===''?null:number('light')},forecast:{weather:data.get('forecast_weather'),temp:number('forecast_temp')},walk_min:number('walk_min')};
 try{
  const response=await fetch('/api/porcupine/service-predict',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(input),cache:'no-store',signal:AbortSignal.timeout(15000)});
  let d=await response.json();if(!response.ok)throw Error(d.message||'예측 연결을 확인해 주세요.');
  let pending=response.status===202;const started=Date.now();
  while(pending&&Date.now()-started<35000){await new Promise(resolve=>setTimeout(resolve,600));const r=await fetch('/api/porcupine/result?id='+encodeURIComponent(d.request_id),{cache:'no-store'});d=await r.json();if(!r.ok)throw Error('예측 연결을 확인해 주세요.');pending=r.status===202;}
  if(pending)throw Error('예측 응답을 기다리고 있어요.');if(current!==seq)return;
  result.replaceChildren();
  const title=d.prediction_status==='PROVIDED_PORCUPINE_SERVICE'?`도착(약 ${Math.ceil(d.arrive_in_min)}분 후) 시 보일 확률`:'관찰 안내';
  const probability=node('div',d.label,'probability');probability.dataset.level=d.level;
  result.append(node('h3',title),probability,node('p','지금은 '+(d.visible_now===null?'알 수 없어요':d.visible_now?'보여요':'안 보여요')));
  if(d.scenario_state&&scenarioConfig){const state=scenarioConfig.scenario_states.find(s=>s.id===d.scenario_state);if(state)result.append(node('small','시연 상태: '+state.label));}
  if(d.wait_guidance&&!d.message&&d.wait_guidance.status!=='NEARBY_VISIBLE'){
   const w=d.wait_guidance,box=node('section','','wait-guidance');box.setAttribute('aria-label','도착 후 대기 안내');box.append(node('small','조금 기다린다면? · 추천 기준 '+Math.round(w.threshold*100)+'%'),node('strong',w.message),node('p',w.detail));result.append(box);
  }
  if(d.probability!==null){const icon={'맑음':'☀️','흐림':'☁️','비':'🌧️'}[d.forecast_weather];result.append(node('p',icon+' 도착할 때 날씨: '+d.forecast_weather+' (가정)'));}
  if(d.temperature_limited&&d.message)result.append(node('p',d.message));
  if(d.feeding_soon)result.append(node('p','맑은 날 오후에 먹이를 주는 경우가 많아요'));
  if(d.current_reason||d.reasons?.length){
   const details=node('details','','result-explanation');details.append(node('summary',d.visible_now?'왜 이렇게 예측했나요?':'왜 안 보이나요?'));
   if(d.current_reason)details.append(node('h4',d.visible_now?'현재 관찰 정보':'안 보이는 이유 · 추정'),node('p',d.current_reason),node('small',d.current_reason_note));
   if(d.reasons?.length){details.append(node('h4','이 확률이 나온 이유'));const list=document.createElement('ul');for(const reason of d.reasons)list.append(node('li',reason));details.append(list);}
   for(const warning of d.warnings||[])details.append(node('p',warning));
   if(d.explanation_note)details.append(node('small',d.explanation_note));if(d.wait_guidance)details.append(node('h4','대기 안내 기준'),node('p',d.wait_guidance.note),node('small','추천 기준 '+Math.round(d.wait_guidance.threshold*100)+'% · 추가 대기 최대 '+d.wait_guidance.max_wait_minutes+'분 · 출발 후 최대 '+d.wait_guidance.forecast_limit_minutes+'분 범위'));result.append(details);
  }
  result.append(node('small',(d.pilot?'시범 예측':'')+(d.mode==='SCENARIO'?' · 시연 조건 사용':!d.camera_connected?' · 영상 분석 결과 미연결':'')));
 }catch(e){error.textContent=e.message;}finally{button.disabled=false;button.textContent='이 조건으로 예측';}
});
function showStateNote(){const id=form.elements.scenario_state.value,state=scenarioConfig?.scenario_states.find(s=>s.id===id);if(state)document.querySelector('#state-note').textContent=state.description;}
form.elements.scenario_state.addEventListener('change',showStateNote);
for(const button of document.querySelectorAll('[data-demo-preset]'))button.addEventListener('click',()=>{
 const preset=scenarioConfig?.demo_presets.find(p=>p.id===button.dataset.demoPreset);if(!preset)return;const p=preset.payload;
 const values={scenario_state:p.scenario_state,date:p.scenario_now.slice(0,10),time_str:p.scenario_now.slice(11,16),walk_min:p.walk_min,weather:p.now_weather.weather,temp:p.now_weather.temp,humidity:p.now_weather.humidity,light:p.now_weather.light,forecast_weather:p.forecast.weather,forecast_temp:p.forecast.temp};
 for(const [name,value] of Object.entries(values))form.elements.namedItem(name).value=String(value??'');
 for(const b of document.querySelectorAll('[data-demo-preset]'))b.classList.toggle('active',b===button);
 document.querySelector('#preset-note').textContent=preset.description;
 const link=document.querySelector('#presentation-map');link.href='/?presentation='+encodeURIComponent(preset.id);link.textContent=preset.title+' 지도에서 보기';showStateNote();form.requestSubmit();
});
fetch('/api/porcupine/config',{cache:'no-store'}).then(r=>r.json()).then(d=>{
 scenarioConfig=d;document.querySelector('#metadata').textContent='HistGradientBoosting · 포큐파인 v2 · 사이트 서버에서 계산';
 for(const b of document.querySelectorAll('[data-demo-preset]'))b.disabled=false;showStateNote();
}).catch(()=>{document.querySelector('#metadata').textContent='모델 정보를 확인하지 못했습니다.';});form.requestSubmit();
