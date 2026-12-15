import test from 'node:test';
import assert from 'node:assert/strict';
import {api} from '../worker/api.mjs';
import {SPECIES,estimateLight,predictSpecies} from '../shared/species-hgb.mjs';

const at=Date.parse('2026-11-30T13:00:00+09:00');
const env={PORCUPINE_SERVICE_ENABLED:'1',PORCUPINE_NATIVE_ENABLED:'1'};
const request=path=>new Request('https://example.test'+path);
function services(weather,current=8,arrival=current){
 return {
  now:()=>at,
  getWeather:async()=>({
   status:'OK',weather,temperature_c:current,humidity_pct:60,forecast_status:'OK',
   forecasts:[{at:new Date(at+600_000).toISOString(),weather,temperature_c:arrival}],
  }),
 };
}
async function predict(id,context){
 const response=await api(request('/api/predict?eta_minutes=10&animal_id='+id),env,context);
 assert.equal(response.status,200);
 return response.json();
}

test('macaque v2 uses Seoul time, example state and automatic light for the requested weather comparison',async()=>{
 assert.equal(estimateLight('맑음',13*60),59389);
 assert.equal(estimateLight('비',13*60),8908);
 for(const [weather,probability] of [['비',.21],['맑음',.87]]){
  const result=await predict('japanese_macaque',services(weather));
  assert.equal(result.probability,probability);
  assert.equal(result.visible_now,null);
  assert.equal(result.animal_state_source,'EXAMPLE_STATE');
  assert.equal(result.input_meta.light_source,'ESTIMATED');
  assert.equal(result.input_meta.crowd_source,'FIXED');
  assert.equal(result.input_meta.crowd_value,.3);
  assert.equal(result.forecast_weather,weather);
  assert.ok(result.wait_guidance);
 }
});

test('both animals return 0% and a reason for cold current weather or a cold arrival forecast',async()=>{
 for(const species of Object.values(SPECIES)){
  for(const [current,arrival] of [[-1,8],[8,-1]]){
   const result=await predict(species.id,services('맑음',current,arrival));
   assert.equal(result.probability,0);
   assert.equal(result.label,'0%');
   assert.equal(result.visible_now,null);
   assert.equal(result.prediction_status,'TEMPERATURE_LIMIT');
   assert.match(result.message,current<0?/지금은 방사하지/:/도착할 때/);
   assert.ok(result.reason_factors.some(reason=>reason.key==='temperature'));
   assert.equal(result.wait_guidance,undefined);
  }
  const result=await predict(species.id,services('맑음',0,0));
  assert.equal(result.prediction_status,'PROVIDED_PORCUPINE_SERVICE');
 }
});


test('porcupine weather examples use the new model and preserve automatic lighting',async()=>{
 const time=Date.parse('2026-11-30T14:00:00+09:00');
 for(const [weather,humidity,probability] of [['맑음',60,.76],['흐림',40,.85],['비',85,.02],['비',60,.71]]){
  const context={now:()=>time,getWeather:async()=>({status:'OK',weather,temperature_c:6,humidity_pct:humidity,
   forecast_status:'OK',forecasts:[{at:new Date(time+600_000).toISOString(),weather,temperature_c:6}]})};
  const result=await predict('african_porcupine',context);
  assert.equal(result.model_version,'porcupine-hgb-v2-pooled-hidden');
  assert.equal(result.probability,probability);
  assert.equal(result.input_meta.light_source,'ESTIMATED');
  assert.equal(result.input_meta.crowd_source,undefined);
  assert.ok(!result.reason_factors.some(reason=>reason.key==='crowd'));
 }
});

test('forecast API uses no Seoul crowd client and preserves only the fixed macaque input',async()=>{
 const context={...services('맑음'),getCrowd:async()=>assert.fail('crowd must not be fetched')};
 const porcupine=await predict('african_porcupine',context);
 const macaque=await predict('japanese_macaque',context);
 assert.equal(porcupine.input_meta.crowd_value,undefined);
 assert.equal(macaque.input_meta.crowd_value,.3);
 const state={...SPECIES.macaque.example.state,time:'13:00',sunset:'17:14',weekend:false,crowd:.3};
 assert.equal(macaque.probability,predictSpecies(SPECIES.macaque.model,state,{weather:'맑음',temp:8,humidity:60,light:null},{weather:'맑음',temp:8},10));
 assert.ok(macaque.reasons.some(reason=>reason.includes('혼잡도 고정값 (0.3)')));
});

test('porcupine service accepts weather requests without crowd; legacy values do not affect either native model',async()=>{
 const body={walk_min:10,now_weather:{weather:'맑음',temp:6,humidity:60},forecast:{weather:'맑음',temp:6},sunset:'17:14',scenario_now:new Date(at).toISOString()};
 for(const name of ['porcupine','macaque']){
  const requestFor=payload=>new Request('https://example.test/api/'+name+'/service-predict',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
  const read=async payload=>{
   const response=await api(requestFor(payload),env);
   assert.equal(response.status,200);
   return response.json();
  };
  const normal=await read(body);
  const legacy=await read({...body,crowd:.95});
  assert.equal(legacy.visible_prob,normal.visible_prob);
  assert.deepEqual(legacy.reasons,normal.reasons);
  assert.equal(normal.input_meta.crowd_value,name==='macaque'?.3:undefined);
 }
});

test('visitor defaults and simulated hyrax values are distinct from model inputs and synchronized across reads', async()=>{
 const list=async now=>(await (await api(request('/api/animals'),env,{now:()=>now})).json()).animals;
 const before=await list(at), sameMinute=await list(at+59_000);
 const [porcupine,macaque,hyrax]=before;
 assert.equal(porcupine.visibility,'UNKNOWN');
 assert.equal(porcupine.display_visibility,'INVISIBLE');
 assert.equal(macaque.visibility,'UNKNOWN');
 assert.equal(macaque.display_visibility,'VISIBLE');
 for(const animal of [porcupine,macaque])assert.equal(animal.display_visibility_source,'DEFAULT');
 assert.equal(hyrax.display_visibility_source,'SIMULATED');
 assert.deepEqual(sameMinute[2],hyrax);
 const demo=await predict('rock_hyrax',{now:()=>at+59_000,getWeather:()=>assert.fail('demo needs no weather')});
 assert.equal(demo.probability,hyrax.demo_arrival_probability);
 assert.equal(demo.visible_now,hyrax.display_visibility==='VISIBLE');
 assert.equal(demo.prediction_status,'SIMULATED_VISIBILITY');
 assert.equal(demo.model_version,null);
 const future=await Promise.all(Array.from({length:12},(_,i)=>list(at+(i+1)*60_000)));
 assert.equal(new Set(future.map(rows=>rows[2].display_visibility)).size,2);
 assert.ok(future.some(rows=>rows[2].demo_arrival_probability!==demo.probability));
});
