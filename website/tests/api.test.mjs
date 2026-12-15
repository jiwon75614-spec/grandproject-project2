import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {DatabaseSync} from 'node:sqlite';
import {api} from '../worker/api.mjs';
import {catalog,effectiveState} from '../shared/catalog.mjs';
function environment(){
 const db=new DatabaseSync(':memory:');db.exec(fs.readFileSync(new URL('../drizzle/0000_animal_state.sql',import.meta.url),'utf8').replaceAll('--> statement-breakpoint',''));
 db.exec(fs.readFileSync(new URL('../drizzle/0001_prediction_models.sql',import.meta.url),'utf8'));
 return {DB:{prepare(sql){const s=db.prepare(sql);let args=[];const q={bind(...values){args=values;return q;},async first(){return s.get(...args)||null;},async all(){return {results:s.all(...args)};},async run(){return s.run(...args);}};return q;},async batch(queries){return Promise.all(queries.map(q=>q.run()));}},AI_WRITE_TOKEN:'test-only-token'};
}
const req=(path,body,token)=>new Request('https://test.invalid'+path,body?{method:'POST',headers:{'Content-Type':'application/json',...(token?{authorization:'Bearer '+token}:{})},body:JSON.stringify(body)}:{});
test('catalog returns 37 stable official-catalog demo entries with no fake open status',async()=>{
 const env=environment();const a=await (await api(req('/api/animals'),env)).json(),b=await (await api(req('/api/animals'),env)).json();
 assert.equal(a.animals.length,37);assert.deepEqual(a.animals,b.animals);assert.ok(a.animals.every(a=>a.official_status==='UNKNOWN'));
});
test('shared demo state is durable across API reads, never changes regular seeded states',async()=>{
 const env=environment();const r=await api(req('/api/demo/visibility',{animal_id:'african_porcupine',visibility:'INVISIBLE'}),env);assert.equal(r.status,200);
 const d=await (await api(req('/api/animals'),env)).json();assert.equal(d.animals[0].visibility,'INVISIBLE');assert.equal(d.animals[0].data_source,'SIMULATED');assert.ok(d.animals[0].last_updated);
 assert.deepEqual(d.animals.filter(a=>!a.core).map(a=>a.visibility),catalog.filter(a=>!a.core).map(a=>a.visibility));
});
test('real ingestion authenticates, protects live state from demo updates and rejects old events',async()=>{
 const env=environment(),body={animal_id:'japanese_macaque',visibility:'VISIBLE',observed_at:new Date().toISOString(),confidence:.91};
 assert.equal((await api(req('/api/visibility',body),env)).status,401);
 assert.equal((await api(req('/api/visibility',body,'test-only-token'),env)).status,200);
 assert.equal((await api(req('/api/visibility',body,'test-only-token'),env)).status,409);
 assert.equal((await api(req('/api/demo/visibility',body),env)).status,409);
});
test('invalid species, states, confidence and timestamp cannot enter the database',async()=>{
 const env=environment();
 for(const body of [{animal_id:'lion',visibility:'VISIBLE'},{animal_id:'rock_hyrax',visibility:'banana'},{animal_id:'rock_hyrax',visibility:'VISIBLE',confidence:2},{animal_id:'rock_hyrax',visibility:'VISIBLE',observed_at:'invalid'}])assert.equal((await api(req('/api/demo/visibility',body),env)).status,400);
});
test('AI observed-frame time determines expiry; stale AI becomes unknown',()=>{
 const now=Date.now();assert.equal(effectiveState({data_source:'AI',visibility:'VISIBLE',observed_at:new Date(now-91000).toISOString()},now).visibility,'UNKNOWN');
 assert.equal(effectiveState({data_source:'AI',visibility:'VISIBLE',observed_at:new Date(now-1000).toISOString()},now).visibility,'VISIBLE');
});
test('rule fallback returns null probability and explicit method; invalid ETA fails',async()=>{
 const env=environment();const p=await (await api(req('/api/predict?animal_id=rock_hyrax&eta_minutes=8'),env,{getWeather:async()=>({status:'UNAVAILABLE'})})).json();assert.equal(p.probability,null);assert.equal(p.prediction_status,'RULE_BASED_ESTIMATE');assert.ok(p.reasons.length);assert.equal(p.model_version,'python-rules-1.0');
 assert.equal((await api(req('/api/predict?animal_id=rock_hyrax&eta_minutes=-1'),env)).status,400);
 assert.equal((await api(req('/api/predict?animal_id=rock_hyrax'),env)).status,400);
});
test('closed demo limits visibility display without inventing an official open status',async()=>{
 const env=environment();await api(req('/api/demo/visibility',{animal_id:'rock_hyrax',visibility:'UNKNOWN',closed:true}),env);
 const d=await (await api(req('/api/animals'),env)).json();assert.equal(d.animals[2].official_status,'CLOSED');assert.equal(d.animals[2].data_source,'SIMULATED');
});

test('authenticated Python test updates accept HIDDEN and persist in shared reads without live expiry',async()=>{
 const env=environment();
 for(const id of ['african_porcupine','japanese_macaque','rock_hyrax'])for(const state of ['VISIBLE','HIDDEN','UNKNOWN']){
  const body={animal_id:id,visibility:state,mode:'test',observed_at:new Date(Date.now()+Math.random()*100).toISOString()};
  // Distinct timestamps avoid intentional duplicate-observation rejection.
  body.observed_at=new Date(Date.now()+['VISIBLE','HIDDEN','UNKNOWN'].indexOf(state)*1000).toISOString();
  const response=await api(req('/api/visibility',body,'test-only-token'),env);assert.equal(response.status,200);
  const saved=await response.json();assert.equal(saved.state,state);assert.equal(saved.data_source,'EXTERNAL_TEST');
  const a=(await (await api(req('/api/animals'),env)).json()).animals.find(a=>a.animal_id===id);
  assert.equal(a.visibility,state==='HIDDEN'?'INVISIBLE':state);assert.equal(a.stale,false);
  assert.equal(effectiveState(a,Date.now()+86400000).visibility,a.visibility);
 }
});
test('test ingestion rejects bad modes, protects externally saved state and never bypasses authentication',async()=>{
 const env=environment();const body={animal_id:'rock_hyrax',visibility:'HIDDEN',mode:'test'};
 assert.equal((await api(req('/api/visibility',body),env)).status,401);
 assert.equal((await api(req('/api/visibility',{...body,mode:'anything'},'test-only-token'),env)).status,400);
 assert.equal((await api(req('/api/visibility',body,'test-only-token'),env)).status,200);
 assert.equal((await api(req('/api/demo/visibility',{animal_id:'rock_hyrax',visibility:'VISIBLE'}),env)).status,409);
 assert.equal((await api(req('/api/visibility',{...body,observed_at:new Date(Date.now()-10000).toISOString()},'test-only-token'),env)).status,409);
});
test('only platform-authenticated owner can copy the integration key; cross-origin POST is rejected',async()=>{
 const env={...environment(),INTEGRATION_OWNER_EMAIL:'owner@example.test'};
 assert.equal((await api(req('/api/integration/access'),env)).status,401);
 const make=(email,method='GET',origin='https://test.invalid')=>new Request('https://test.invalid/api/integration/access',{method,headers:{'oai-authenticated-user-email':email,'X-Wander-Admin':'1',Origin:origin}});
 assert.equal((await api(make('someone@example.test'),env)).status,403);
 const access=await (await api(make('OWNER@example.test'),env)).json();assert.equal(access.authorized,true);assert.equal(access.token,undefined);
 assert.equal((await api(make('owner@example.test','POST','https://evil.invalid'),env)).status,403);
 const copied=await (await api(make('owner@example.test','POST'),env)).json();assert.equal(copied.token,'test-only-token');
});


test('Python result upload authenticates, validates provenance and updates independent shared lookups',async()=>{
 const {builtModel}=await import('../shared/python-outlook.mjs');
 const {spawnSync}=await import('node:child_process');
 const env=environment();
 assert.equal((await api(req('/api/prediction/model',builtModel),env)).status,401);
 const python=spawnSync('python3',['-c',"import sys,json;sys.path.insert(0,'backend');import prediction_pipeline as p;r=p.DEFAULT_RULES;r['persistence']={'high_until_minutes':5,'medium_until_minutes':20};print(json.dumps(p.build_model(r)))"],{encoding:'utf8'});
 assert.equal(python.status,0,python.stderr);const model=JSON.parse(python.stdout);
 const response=await api(req('/api/prediction/model',model,'test-only-token'),env);assert.equal(response.status,200);assert.equal((await response.json()).model_id,model.model_id);
 const saved=await (await api(req('/api/prediction/model'),env)).json();assert.equal(saved.model_id,model.model_id);
 const params=new URLSearchParams({animal_id:'japanese_macaque',visibility:'VISIBLE',eta_minutes:'8',temperature_c:'15',humidity_pct:'60',at:'2026-11-20T14:00:00+09:00'});
 const result=await (await api(req('/api/prediction/scenario?'+params),env)).json();assert.equal(result.level,'MEDIUM');assert.equal(result.model_id,model.model_id);assert.equal(result.implementation,'PYTHON_PRECOMPUTED_LOOKUP');
 const invalid=structuredClone(model);invalid.table[Object.keys(invalid.table)[0]]=['HIGH',['VISIBLE']];
 assert.equal((await api(req('/api/prediction/model',invalid,'test-only-token'),env)).status,400);
 assert.equal((await api(req('/api/prediction/model',builtModel,'test-only-token'),env)).status,409);
});


test('model file application requires platform owner identity and same-origin admin intent',async()=>{
 const {builtModel}=await import('../shared/python-outlook.mjs');const env={...environment(),INTEGRATION_OWNER_EMAIL:'owner@example.test'};
 const make=origin=>new Request('https://test.invalid/api/prediction/model',{method:'POST',headers:{'Content-Type':'application/json','oai-authenticated-user-email':'owner@example.test','X-Wander-Admin':'1',Origin:origin},body:JSON.stringify(builtModel)});
 assert.equal((await api(make('https://evil.invalid'),env)).status,401);
 assert.equal((await api(make('https://test.invalid'),env)).status,200);
});
