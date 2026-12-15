import {AI_ANIMAL_IDS,speciesForAnimal,SPECIES} from '../shared/species-hgb.mjs';
import {blockedWrite} from './write-lock.mjs';
import {presentationAnimal,presentationRequest} from './porcupine-demo.mjs';
import {catalog,CORE_IDS,DEMO_ONLY_IDS,effectiveState,validateUpdate,schemaVersion} from '../shared/catalog.mjs';
import {hyraxDemo,withVisitorObservation} from '../shared/visitor-observation.mjs';
import {integrationOwner,integrationAccess} from './integration.mjs';
import {getWeather} from './weather.mjs';
import {rehearsalForecast} from './porcupine-rehearsal.mjs';
import {predictOutlook,parseScenario} from '../shared/prediction.mjs';
import {activeModel,validatePythonModel} from '../shared/python-outlook.mjs';
import {porcupinePrediction,demoInput,defaults as porcupineDefaults,manifest as porcupineManifest} from './porcupine.mjs';
import {nativeEnabled} from './porcupine-native.mjs';
import {enabled as porcupineServiceEnabled,serviceRoutes,requestService,liveRequest,serviceAnimal} from './porcupine-service.mjs';
const json=(body,status=200)=>Response.json(body,{status,headers:{'Cache-Control':'no-store'}});
export async function api(request,env,services={}){
 const url=new URL(request.url),path=url.pathname;
 if(blockedWrite(path,request.method,env))return json({error:'WRITES_LOCKED'},423);
 try{
  if(porcupineServiceEnabled(env)){const response=await serviceRoutes(request,env,services);if(response)return response;}
  if(path==='/api/integration/access'&&['GET','POST'].includes(request.method))return integrationAccess(request,env);
  if(path==='/api/porcupine/rehearsal'&&request.method==='GET'){
   const eta=Number(url.searchParams.get('eta_minutes'));
   if(!url.searchParams.has('eta_minutes')||!Number.isFinite(eta)||eta<0||eta>30)return json({error:'INVALID_PREDICTION_REQUEST'},400);
   return json(await rehearsalForecast(env,services,eta));
  }
  if(path==='/api/weather'&&request.method==='GET')return json(await (services.getWeather||getWeather)(env));
  if(path==='/api/health')return json({ok:true,schema_version:schemaVersion,storage:env.DB?'D1':'NOT_CONNECTED',prediction_model:porcupineServiceEnabled(env)?'PROVIDED_HIST_GRADIENT_BOOSTING':'PORCUPINE_SYNTHETIC_RANDOM_FOREST',visibility_ingest:env.AI_WRITE_TOKEN?'CONFIGURED':'NOT_CONNECTED',poll_interval_ms:2000,prediction_runtime:porcupineServiceEnabled(env)&&nativeEnabled(env)?'SITE_SERVER':'PYTHON_SERVICE',ai_animals:porcupineServiceEnabled(env)?AI_ANIMAL_IDS:CORE_IDS});
  if(path==='/api/animals'&&request.method==='GET'){
   const rows=env.DB?(await env.DB.prepare('SELECT * FROM animal_state').all()).results:[];
   const byId=Object.fromEntries(rows.map(r=>[r.animal_id,r]));
   const now=services.now?.()??Date.now();
   const service=porcupineServiceEnabled(env);
   const animals=await Promise.all(catalog.map(async a=>{
    const species=speciesForAnimal(a.animal_id);
    if(service){
     if(species===SPECIES.porcupine&&url.searchParams.has('presentation'))return withVisitorObservation(presentationAnimal(a,url.searchParams.get('presentation')),now);
     if(species)return withVisitorObservation(await serviceAnimal(env,a,now,species),now);
     if(DEMO_ONLY_IDS.includes(a.animal_id))return withVisitorObservation({...a,stale:false},now);
    }
    return effectiveState({...a,...byId[a.animal_id]},now);
   }));
   return json({schema_version:schemaVersion,mode:animals.some(a=>a.data_source==='AI')?'MIXED':'DEMO',server_time:new Date().toISOString(),animals});
  }
  if(path==='/api/porcupine/config'&&request.method==='GET')return json({defaults:porcupineDefaults,manifest:porcupineManifest});
  if(path==='/api/porcupine/predict'&&request.method==='POST'){
   if(Number(request.headers.get('content-length')||0)>4096)return json({error:'BODY_TOO_LARGE'},413);
   const raw=await request.text();if(raw.length>4096)return json({error:'BODY_TOO_LARGE'},413);
   const input=JSON.parse(raw);
   const row=env.DB?await env.DB.prepare('SELECT * FROM animal_state WHERE animal_id=?').bind('african_porcupine').first():null;
   const current=effectiveState({...catalog.find(a=>a.animal_id==='african_porcupine'),...row});
   return json(await porcupinePrediction(input,{currentVisible:current.visibility==='VISIBLE'&&!current.stale,scenario:true}));
  }
  if(path==='/api/prediction/model'&&request.method==='GET')return json(await activeModel(env));
  if(path==='/api/prediction/model'&&request.method==='POST'){
   const origin=request.headers.get('origin');
   const token=!!env.AI_WRITE_TOKEN&&request.headers.get('authorization')===`Bearer ${env.AI_WRITE_TOKEN}`;
   const owner=integrationOwner(request,env)==='OWNER'&&request.headers.get('x-wander-admin')==='1'&&origin===url.origin;
   if(!token&&!owner)return json({error:'UNAUTHORIZED'},401);
   if(!env.DB)return json({error:'DATABASE_NOT_CONNECTED'},503);
   if(Number(request.headers.get('content-length')||0)>262144)return json({error:'BODY_TOO_LARGE'},413);
   const raw=await request.text();if(new TextEncoder().encode(raw).length>262144)return json({error:'BODY_TOO_LARGE'},413);
   const model=await validatePythonModel(JSON.parse(raw)),current=await activeModel(env);
   if(Date.parse(model.created_at)<Date.parse(current.created_at))return json({error:'OLDER_MODEL'},409);
   const uploaded_at=new Date().toISOString();
   await env.DB.prepare("INSERT INTO prediction_models(slot,model_id,generated_at,uploaded_at,document) VALUES('active',?,?,?,?) ON CONFLICT(slot) DO UPDATE SET model_id=excluded.model_id,generated_at=excluded.generated_at,uploaded_at=excluded.uploaded_at,document=excluded.document WHERE excluded.generated_at>=prediction_models.generated_at").bind(model.model_id,model.created_at,uploaded_at,JSON.stringify(model)).run();
   const saved=await activeModel(env);if(saved.model_id!==model.model_id)return json({error:'OLDER_MODEL'},409);
   return json({ok:true,model_id:model.model_id,generated_at:model.created_at,uploaded_at,poll_interval_ms:10000});
  }
  if(path==='/api/prediction/rules'&&request.method==='GET')return json((await activeModel(env)).rules);
  if(path==='/api/prediction/scenario'&&request.method==='GET')return json(predictOutlook(parseScenario(url.searchParams),await activeModel(env)));
  if(path==='/api/predict'&&request.method==='GET'){
   const animal_id=url.searchParams.get('animal_id'),eta=Number(url.searchParams.get('eta_minutes'));
   if(!CORE_IDS.includes(animal_id)||!url.searchParams.has('eta_minutes')||!Number.isFinite(eta)||eta<0||eta>120)return json({error:'INVALID_PREDICTION_REQUEST'},400);
   const base={animal_id,eta_minutes:eta,probability:null,prediction_status:'MODEL_NOT_CONNECTED',data_source:'NOT_CONNECTED',model_version:null,predicted_at:new Date().toISOString()};
   if(porcupineServiceEnabled(env)&&DEMO_ONLY_IDS.includes(animal_id)){
    const demo=hyraxDemo(services.now?.()??Date.now());
    return json({...base,probability:demo.probability,visible_now:demo.visible,prediction_status:'SIMULATED_VISIBILITY',
     data_source:'FIXED_DEMO',animal_state_source:'SIMULATED_DEMO',predicted_at:demo.updatedAt,label:'시연 값',requires_ai:false});
   }
   const species=speciesForAnimal(animal_id);
   if(species&&porcupineServiceEnabled(env)){
    if(species===SPECIES.porcupine&&url.searchParams.has('presentation')){
     const demo=presentationRequest(url.searchParams.get('presentation'),eta);
     return requestService(demo.payload,demo.meta,'SCENARIO',env);
    }
    return liveRequest(env,services,eta,species);
   }
   if(animal_id==='african_porcupine'){
    const row=env.DB?await env.DB.prepare('SELECT * FROM animal_state WHERE animal_id=?').bind(animal_id).first():null;
    const animal=effectiveState({...catalog.find(a=>a.animal_id===animal_id),...row});
    return json(await porcupinePrediction(demoInput(eta,services.now?services.now():Date.now()),{currentVisible:animal.visibility==='VISIBLE'&&!animal.stale,officialClosed:animal.official_status==='CLOSED'}));
   }
   if(!env.PREDICTION_API_URL){
    const row=env.DB?await env.DB.prepare('SELECT * FROM animal_state WHERE animal_id=?').bind(animal_id).first():null;
    const animal=effectiveState({...catalog.find(a=>a.animal_id===animal_id),...row});
    return json(predictOutlook({animal,eta_minutes:eta,weather:await (services.getWeather||getWeather)(env)},await activeModel(env)));
   }
   // A private server-to-server proxy: no secrets or service URLs reach the browser.
   const response=await fetch(env.PREDICTION_API_URL.replace(/\/$/,'')+`/api/predict?animal_id=${animal_id}&eta_minutes=${eta}`,{headers:env.PREDICTION_API_TOKEN?{Authorization:`Bearer ${env.PREDICTION_API_TOKEN}`}:{},signal:AbortSignal.timeout(5000)});
   if(!response.ok)return json({...base,prediction_status:'DATA_UNAVAILABLE'});
   const prediction=await response.json();
   if(prediction.probability===null)return json({...base,prediction_status:['INSUFFICIENT_DATA','DATA_UNAVAILABLE','MODEL_NOT_CONNECTED'].includes(prediction.prediction_status)?prediction.prediction_status:'DATA_UNAVAILABLE'});
   if(prediction.animal_id!==animal_id||prediction.eta_minutes!==eta||typeof prediction.probability!=='number'||!Number.isFinite(prediction.probability)||prediction.probability<0||prediction.probability>1||prediction.prediction_status!=='VALIDATED_MODEL'||!prediction.model_version)return json({...base,prediction_status:'DATA_UNAVAILABLE'});
   return json({...base,...prediction});
  }
  if((path==='/api/demo/visibility'||path==='/api/visibility')&&request.method==='POST'){
   const demo=path.includes('/demo/');
   if(!demo&&(!env.AI_WRITE_TOKEN||request.headers.get('authorization')!==`Bearer ${env.AI_WRITE_TOKEN}`))return json({error:env.AI_WRITE_TOKEN?'UNAUTHORIZED':'AI_WRITE_TOKEN_NOT_CONFIGURED'},env.AI_WRITE_TOKEN?401:503);
   if(!env.DB)return json({error:'DATABASE_NOT_CONNECTED'},503);
   if(Number(request.headers.get('content-length')||0)>4096)return json({error:'BODY_TOO_LARGE'},413);
   const raw=await request.text();if(raw.length>4096)return json({error:'BODY_TOO_LARGE'},413);
   const body=JSON.parse(raw);
   if(porcupineServiceEnabled(env)&&(DEMO_ONLY_IDS.includes(body?.animal_id)||body?.animal_id===SPECIES.macaque.id))return json({error:'DEMO_ONLY_ANIMAL'},409);
   if(body?.mode!=null&&!['test','live'].includes(body.mode))return json({error:'INVALID_MODE'},400);
   if(body?.state!=null&&body?.visibility!=null&&body.state!==body.visibility)return json({error:'INVALID_VISIBILITY'},400);
   const input=body?.visibility??body?.state;
   const update=validateUpdate({...body,visibility:input==='HIDDEN'?'INVISIBLE':input});
   const source=demo?'SIMULATED':body?.mode==='test'?'EXTERNAL_TEST':'AI',now=new Date().toISOString();
   const old=await env.DB.prepare('SELECT observed_at, data_source FROM animal_state WHERE animal_id=?').bind(update.animal_id).first();
   if(old&&['AI','EXTERNAL_TEST'].includes(old.data_source)&&demo)return json({error:'LIVE_STATE_PROTECTED'},409);
   if(old&&!demo&&['AI','EXTERNAL_TEST'].includes(old.data_source)&&old.observed_at>=update.observed_at)return json({error:'OUT_OF_ORDER_OBSERVATION'},409);
   await env.DB.batch([
    env.DB.prepare("INSERT INTO animal_state(animal_id,visibility,data_source,official_status,last_updated,confidence,observed_at) VALUES(?,?,?,?,?,?,?) ON CONFLICT(animal_id) DO UPDATE SET visibility=excluded.visibility,data_source=excluded.data_source,official_status=excluded.official_status,last_updated=excluded.last_updated,confidence=excluded.confidence,observed_at=excluded.observed_at").bind(update.animal_id,update.visibility,source,demo&&update.closed?'CLOSED':'UNKNOWN',now,update.confidence??null,update.observed_at),
    env.DB.prepare('INSERT INTO visibility_history(animal_id,visibility,observed_at,data_source) VALUES(?,?,?,?)').bind(update.animal_id,update.visibility,update.observed_at,source)
   ]);
   return json({ok:true,animal_id:update.animal_id,visibility:update.visibility,state:update.visibility==='INVISIBLE'?'HIDDEN':update.visibility,mode:source==='EXTERNAL_TEST'?'test':demo?'demo':'live',data_source:source,observed_at:update.observed_at,last_updated:now});
  }
  return json({error:'NOT_FOUND'},404);
 }catch(error){
  const msg=error instanceof Error?error.message:'';
  if(msg.startsWith('INVALID_')||error instanceof SyntaxError)return json({error:msg||'INVALID_JSON'},400);
  // Do not leak database or upstream credentials in API errors.
  return json({error:'SERVICE_UNAVAILABLE'},503);
 }
}
