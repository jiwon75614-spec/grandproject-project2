import test from 'node:test';
import assert from 'node:assert/strict';
import {weatherName,kmaBase,parseObservations,parseForecasts,createWeatherClient,KMA_URL} from '../worker/weather.mjs';
import {api} from '../worker/api.mjs';
import {contextFromWeather} from '../worker/porcupine-service.mjs';
const now=Date.parse('2026-11-23T10:50:00+09:00');
const observations=(pty=0,temp=8,rh=60)=>Object.entries({T1H:temp,REH:rh,PTY:pty}).map(([category,obsrValue])=>({baseDate:'20261123',baseTime:'1000',category,obsrValue:String(obsrValue),nx:62,ny:126}));
const forecast=(hours=[11,12,13,14,15,16],pty=0,sky=1)=>hours.flatMap((hour,i)=>Object.entries({SKY:sky,PTY:pty,T1H:9+i}).map(([category,fcstValue])=>({baseDate:'20261123',baseTime:'1030',fcstDate:'20261123',fcstTime:String(hour).padStart(2,'0')+'00',category,fcstValue:String(fcstValue),nx:62,ny:126})));
const response=items=>Response.json({response:{header:{resultCode:'00',resultMsg:'NORMAL_SERVICE'},body:{items:{item:items}}}});
const fetcher=(obs=observations(),fc=forecast())=>async url=>response(new URL(url).pathname.endsWith('getUltraSrtNcst')?obs:fc);

test('current observation PTY wins over SKY and no invalid code becomes cloudy',()=>{
 for(const pty of [1,2,3,4,5,6,7])assert.equal(weatherName(pty,1),'비');
 assert.equal(weatherName(0,1),'맑음');for(const sky of [3,4])assert.equal(weatherName(0,sky),'흐림');
 for(const [pty,sky] of [[undefined,1],[NaN,1],[-999,4],[0,2],[0,undefined]])assert.equal(weatherName(pty,sky),null);
 const d=parseObservations(observations(),now);assert.equal(d.temperature_c,8);assert.equal(d.humidity_pct,60);assert.equal(d.observed_at,'2026-11-23T01:00:00.000Z');assert.equal(d.status,'OK');
 assert.equal(parseObservations(observations(),now+2*3600000).status,'STALE');
 assert.throws(()=>parseObservations(observations(0,-999),now));assert.throws(()=>parseObservations(observations(0,8,101),now));assert.throws(()=>parseObservations(observations().slice(0,2),now));
});

test('KST publication cycles are safe before availability and across midnight/year boundary',()=>{
 assert.deepEqual(kmaBase('getUltraSrtNcst',Date.parse('2027-01-01T00:09:00+09:00')),{base_date:'20261231',base_time:'2300'});
 assert.deepEqual(kmaBase('getUltraSrtNcst',Date.parse('2027-01-01T00:10:00+09:00')),{base_date:'20270101',base_time:'0000'});
 assert.deepEqual(kmaBase('getUltraSrtFcst',Date.parse('2027-01-01T00:44:00+09:00')),{base_date:'20261231',base_time:'2330'});
 assert.deepEqual(kmaBase('getUltraSrtFcst',Date.parse('2027-01-01T00:45:00+09:00')),{base_date:'20270101',base_time:'0030'});
 assert.deepEqual(kmaBase('getUltraSrtFcst',now,1),{base_date:'20261123',base_time:'0930'});
});

test('forecast categories join by date/time, sort, reject missing/sentinel values and remain timezone explicit',()=>{
 const items=forecast().reverse(),d=parseForecasts(items,now);assert.equal(d.length,6);assert.equal(d[0].at,'2026-11-23T02:00:00.000Z');assert.equal(d[0].temperature_c,9);assert.equal(d[5].weather,'맑음');
 const incomplete=forecast([11]).filter(i=>i.category!=='PTY');assert.deepEqual(parseForecasts(incomplete,now),[]);
 assert.deepEqual(parseForecasts(forecast([11]).map(i=>i.category==='T1H'?{...i,fcstValue:'-999'}:i),now),[]);
 const midnight=forecast([0,1]).map(i=>({...i,fcstDate:'20261124'}));assert.equal(parseForecasts(midnight,Date.parse('2026-11-23T23:50:00+09:00'))[0].at,'2026-11-23T15:00:00.000Z');
});

test('official JSON requests use secret encoded once, correct grid, six forecasts and observations for current rain',async()=>{
 const calls=[],client=createWeatherClient();
 const d=await client({KMA_SERVICE_KEY:'secret%2Bkey%2F%3D'},async(url,options)=>{const u=new URL(url);calls.push(u);assert.equal(options.redirect,'manual');assert.equal(u.searchParams.get('serviceKey'),'secret+key/=');assert.equal(u.searchParams.get('dataType'),'JSON');assert.equal(u.searchParams.get('nx'),'62');assert.equal(u.searchParams.get('ny'),'126');return fetcher(observations(1))(url);},now);
 assert.equal(calls.length,2);assert.equal(d.status,'OK');assert.equal(d.weather,'비');assert.equal(d.forecasts.length,6);assert.equal(d.forecasts[0].weather,'맑음');assert.equal(d.weather_basis,'OBSERVED_PRECIPITATION');assert.ok(!JSON.stringify(d).includes('secret'));assert.ok(!d.source_url.includes('serviceKey'));
});

test('clear and cloudy sky forecast resolve current dry weather instead of constant cloudy fallback',async()=>{
 for(const [sky,name] of [[1,'맑음'],[3,'흐림'],[4,'흐림']]){
  const d=await createWeatherClient()({KMA_SERVICE_KEY:'unit'},fetcher(observations(0),forecast(undefined,0,sky)),now);
  assert.equal(d.weather,name);assert.equal(d.weather_basis,'OBSERVED_PTY_FORECAST_SKY');assert.equal(d.sky_forecast_at,d.forecasts[0].at);
 }
});

test('missing key uses no network; adding it later recovers without stale cache',async()=>{
 const client=createWeatherClient();let calls=0;
 const f=async url=>{calls++;return fetcher()(url);};
 const missing=await client({},f,now);assert.equal(calls,0);assert.equal(missing.weather,null);assert.equal(missing.fallback_reason,'KEY_NOT_CONFIGURED');assert.deepEqual(missing.forecasts,[]);
 const d=await client({KMA_SERVICE_KEY:'unit'},f,now);assert.equal(calls,2);assert.equal(d.weather,'맑음');
});

test('HTTP, invalid JSON, portal resultCode and transport errors fall back without leaking a key',async()=>{
 for(const f of [async()=>new Response('fail',{status:503}),async()=>new Response('<OpenAPI_ServiceResponse>error</OpenAPI_ServiceResponse>'),async()=>Response.json({response:{header:{resultCode:'30',resultMsg:'private key might be echoed'}}}),async()=>{throw Error(KMA_URL+'?serviceKey=private');}]){
  const d=await createWeatherClient()({KMA_SERVICE_KEY:'private'},f,now);assert.equal(d.status,'UNAVAILABLE');assert.equal(d.fallback_reason,'API_FAILED');assert.ok(d.upstream_errors.observation.code.startsWith('KMA_'));assert.equal(d.weather,null);assert.deepEqual(d.forecasts,[]);assert.ok(!JSON.stringify(d).includes('private'));
 }
});

test('unpublished newest cycle retries exactly once at preceding base time',async()=>{
 const calls=[];
 const d=await createWeatherClient()({KMA_SERVICE_KEY:'unit'},async url=>{
  const u=new URL(url),kind=u.pathname.split('/').at(-1),time=u.searchParams.get('base_time');calls.push([kind,time]);
  if(time==='1000')return Response.json({response:{header:{resultCode:'03'}}});
  if(kind==='getUltraSrtNcst')return response(observations().map(i=>({...i,baseTime:'0900'})));
  return response(forecast());
 },now);
 assert.equal(calls.length,3);assert.ok(calls.some(([kind,time])=>kind==='getUltraSrtNcst'&&time==='0900'));assert.equal(d.status,'STALE');assert.equal(d.forecast_status,'OK');
});

test('partial failure preserves usable observations/forecasts and individually marks assumptions',async()=>{
 const client=createWeatherClient();
 const d=await client({KMA_SERVICE_KEY:'unit'},async url=>url.includes('getUltraSrtFcst')?new Response('',{status:503}):response(observations(0)),now);
 const c=contextFromWeather(d,12,now);assert.equal(d.status,'OK');assert.equal(d.weather,null);assert.equal(c.payload.now_weather.temp,8);assert.equal(c.payload.now_weather.weather,'흐림');assert.equal(c.meta.weather_condition_source,'DEMO_FALLBACK');assert.equal(c.meta.forecast_source,'DEMO_FALLBACK');
 const rainy=await createWeatherClient()({KMA_SERVICE_KEY:'unit'},async url=>url.includes('getUltraSrtFcst')?new Response('',{status:503}):response(observations(1)),now);
 const r=contextFromWeather(rainy,12,now);assert.equal(r.payload.now_weather.weather,'비');assert.equal(r.meta.forecast_source,'CURRENT_WEATHER_ASSUMPTION');
 const fcOnly=await createWeatherClient()({KMA_SERVICE_KEY:'unit'},async url=>url.includes('getUltraSrtNcst')?new Response('',{status:503}):response(forecast()),now);
 const f=contextFromWeather(fcOnly,12,now);assert.equal(f.meta.weather_source,'DEMO_FALLBACK');assert.equal(f.meta.forecast_source,'EXISTING_FORECAST');assert.equal(f.payload.forecast.weather,'맑음');
});

test('cache coalesces concurrent requests and expires safely; failed refresh never passes stale data as live inputs',async()=>{
 const client=createWeatherClient();let calls=0;const f=async url=>{calls++;return fetcher()(url);};
 const [a,b]=await Promise.all([client({KMA_SERVICE_KEY:'unit'},f,now),client({KMA_SERVICE_KEY:'unit'},f,now)]);assert.deepEqual(a,b);assert.equal(calls,2);
 await client({KMA_SERVICE_KEY:'unit'},f,now+299999);assert.equal(calls,2);
 const stale=await client({KMA_SERVICE_KEY:'unit'},async()=>new Response('',{status:503}),now+300001);
 assert.equal(stale.status,'STALE');assert.equal(stale.observed_at,a.observed_at);assert.deepEqual(stale.forecasts,[]);
 const context=contextFromWeather(stale,12,now+300001);assert.equal(context.meta.weather_source,'DEMO_FALLBACK');assert.equal(context.meta.weather_condition_source,'DEMO_FALLBACK');assert.equal(context.meta.forecast_source,'DEMO_FALLBACK');
 const updated=await client({KMA_SERVICE_KEY:'another'},f,now+300002);assert.equal(updated.status,'OK');assert.equal(calls,4);
});

test('/api/weather forwards runtime env; ETA chooses nearest hourly KMA forecast and changes on ETA',async()=>{
 const env={KMA_SERVICE_KEY:'unit'},client=createWeatherClient();let received;
 const weather=async e=>{received=e;return client(e,fetcher(observations(0),[...forecast([11],0,1),...forecast([12],1,4)]),now);};
 const response=await api(new Request('https://test.invalid/api/weather'),env,{getWeather:weather});assert.equal(response.status,200);assert.equal(received,env);
 const d=await response.json();assert.equal(d.weather,'맑음');assert.equal(d.forecasts.length,2);
 const soon=contextFromWeather(d,10,now),later=contextFromWeather(d,60,now);assert.equal(soon.payload.forecast.weather,'맑음');assert.equal(later.payload.forecast.weather,'비');assert.equal(later.meta.forecast_at,'2026-11-23T03:00:00.000Z');assert.equal(later.meta.forecast_source,'EXISTING_FORECAST');
 const far=contextFromWeather({...d,forecasts:d.forecasts.slice(0,1)},120,now);assert.equal(far.meta.forecast_source,'CURRENT_WEATHER_ASSUMPTION');
});

test('production prediction route carries env and selected weather into the existing HGB result',async()=>{
 const env={PORCUPINE_SERVICE_ENABLED:'1',PORCUPINE_NATIVE_ENABLED:'1',KMA_SERVICE_KEY:'unit-private'},at=Date.now();
 const services={getWeather:async e=>{assert.equal(e,env);return {status:'OK',temperature_c:12,humidity_pct:65,weather:'맑음',forecast_status:'OK',forecasts:[{at:new Date(at+12*60000).toISOString(),weather:'비',temperature_c:10}]};}};
 for(const path of ['/api/predict?animal_id=african_porcupine&eta_minutes=12','/api/porcupine?walk_min=12']){
  const response=await api(new Request('https://test.invalid'+path),env,services);assert.equal(response.status,200);const p=await response.json();
  assert.equal(p.forecast_weather,'비');assert.equal(p.input_meta.forecast_source,'EXISTING_FORECAST');assert.equal(p.input_meta.weather_condition_source,'EXISTING_KMA');assert.equal(p.model_version,'porcupine-hgb-v2-pooled-hidden');assert.equal(p.implementation,'PROVIDED_HGB_WORKER');assert.ok(Number.isFinite(p.visible_prob));assert.ok(!JSON.stringify(p).includes('unit-private'));
 }
 const missing=await api(new Request('https://test.invalid/api/predict?animal_id=african_porcupine&eta_minutes=12'),{PORCUPINE_SERVICE_ENABLED:'1',PORCUPINE_NATIVE_ENABLED:'1'});
 const p=await missing.json();assert.equal(p.input_meta.forecast_source,'DEMO_FALLBACK');assert.equal(p.input_meta.weather_condition_source,'DEMO_FALLBACK');assert.equal(p.input_meta.weather_fallback_reason,'KEY_NOT_CONFIGURED');
});

test('actual Cloudflare runtime makes KMA requests and refuses redirect responses without forwarding the key',async()=>{
 const {Miniflare,convertV4MiniflareOptions}=await import('miniflare'),{readFileSync}=await import('node:fs');
 let redirect=false,calls=0;
 const source=readFileSync(new URL('../worker/weather.mjs',import.meta.url),'utf8').replace(/^export /gm,'');
 const mf=new Miniflare(convertV4MiniflareOptions({workers:[{modules:true,compatibilityDate:'2026-11-01',script:source+`\nexport default {async fetch(request){return Response.json(await getWeather({KMA_SERVICE_KEY:'unit'+new URL(request.url).pathname},fetch,${now}));}};`,outboundService:async request=>{
  calls++;assert.equal(new URL(request.url).hostname,'apis.data.go.kr');
  if(redirect)return new Response(null,{status:302,headers:{Location:'https://other.invalid/secret-receiver'}});
  return fetcher()(request.url);
 }}]}));
 try{
  const r=await mf.dispatchFetch('https://test.invalid/success'),d=await r.json();assert.equal(d.status,'OK');assert.equal(d.weather,'맑음');assert.equal(d.forecasts.length,6);assert.equal(calls,2);
  redirect=true;const fail=await(await mf.dispatchFetch('https://test.invalid/redirect')).json();assert.equal(calls,4);assert.equal(fail.status,'UNAVAILABLE');assert.equal(fail.upstream_errors.observation.http_status,302);assert.equal(fail.upstream_errors.observation.code,'KMA_HTTP_ERROR');assert.ok(!JSON.stringify(fail).includes('secret-receiver'));
 }finally{await mf.dispose();}
});
