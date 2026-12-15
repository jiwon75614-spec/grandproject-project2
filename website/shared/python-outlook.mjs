import builtModel from './python-prediction-model.json' with {type:'json'};
export {builtModel};
export async function activeModel(env){
 if(!env.DB)return builtModel;
 const row=await env.DB.prepare("SELECT document FROM prediction_models WHERE slot='active'").first();
 return row?JSON.parse(row.document):builtModel;
}
export function lookupPython(input,model=builtModel){
 const {animal,eta_minutes,weather,now=Date.now(),scenario=false}=input,rules=model.rules;
 const arrival=now+eta_minutes*60000,korea=new Date(arrival+9*3600000),hour=korea.getUTCHours(),month=korea.getUTCMonth()+1;
 const trusted=scenario||['AI','EXTERNAL_TEST'].includes(animal.data_source);
 const visibility=trusted&&!animal.stale?(animal.visibility==='INVISIBLE'?'HIDDEN':animal.visibility):'UNKNOWN';
 const state=['VISIBLE','HIDDEN','UNKNOWN'].includes(visibility)?visibility:'UNKNOWN';
 const access=hour<rules.viewing_hours.open||hour>=rules.viewing_hours.close?'CLOSED_HOURS':animal.official_status==='CLOSED'?'CLOSED_NOTICE':'OPEN';
 const horizon=eta_minutes<=rules.persistence.high_until_minutes?'SHORT':eta_minutes<=rules.persistence.medium_until_minutes?'MEDIUM':'LONG';
 const usableWeather=weather?.status==='OK'&&typeof weather.temperature_c==='number'&&Number.isFinite(weather.temperature_c);
 const thermal=!usableWeather?'UNKNOWN':weather.temperature_c<0?'COLD':'NON_COLD';
 const key=[animal.animal_id,state,horizon,access,rules.winter_months.includes(month)?'WINTER':'OTHER',thermal].join('|');
 const entry=model.table[key];if(!entry)throw Error('INVALID_MODEL_LOOKUP');
 const [level,codes]=entry,warnings=[];
 if(!usableWeather)warnings.push('최신 기상 정보가 없어 기온 조건은 적용하지 않았습니다.');
 if(rules.species[animal.animal_id]?.scope==='INDOOR')warnings.push('실내 동물사이므로 외부 기온·습도를 등급에 직접 적용하지 않았습니다.');
 if(codes.includes('COLD'))warnings.push('지역 기온 기준이며 현장 방사 여부와 다를 수 있습니다.');
 if(!scenario&&animal.data_source==='EXTERNAL_TEST')warnings.push('현재 상태는 외부 프로그램 입력값 기준입니다.');
 return {animal_id:animal.animal_id,eta_minutes,probability:null,prediction_status:'RULE_BASED_ESTIMATE',data_source:scenario?'PYTHON_SCENARIO':'PYTHON_MODEL',model_version:'python-rules-1.0',model_id:model.model_id,model_generated_at:model.created_at,implementation:'PYTHON_PRECOMPUTED_LOOKUP',lookup_key:key,predicted_at:new Date(now).toISOString(),arrival_at:new Date(arrival).toISOString(),level,label:access==='CLOSED_NOTICE'?'관람 중단':model.labels[level],reasons:codes.map(code=>model.reason_text[code]),warnings,inputs:{visibility:state,visibility_source:animal.data_source,observed_at:animal.observed_at??null,temperature_c:weather?.temperature_c??null,humidity_pct:weather?.humidity_pct??null,weather_status:weather?.status??'UNAVAILABLE',weather_observed_at:weather?.observed_at??null,measurement_scope:rules.species[animal.animal_id]?.scope??'UNKNOWN',humidity_used:false},method_note:'Python이 계산한 가정 조건 결과 표를 조회한 참고 전망입니다. 실제 관측으로 학습·검증한 확률이 아닙니다.'};
}
const canonical=value=>value===null||typeof value!=='object'?JSON.stringify(value):Array.isArray(value)?'['+value.map(canonical).join(',')+']':'{'+Object.keys(value).sort().map(k=>JSON.stringify(k)+':'+canonical(value[k])).join(',')+'}';
export async function validatePythonModel(model,now=Date.now()){
 if(!model||model.schema_version!==1||model.generator!=='prediction_pipeline.py'||model.generator_language!=='Python'||model.model_kind!=='RULE_BASED_HYPOTHESIS'||model.training_observations!==0||model.empirical_accuracy!==null||!model.rules||!model.table||!model.reason_text||!model.labels)throw Error('INVALID_PREDICTION_MODEL');
 const r=model.rules,short=r.persistence?.high_until_minutes,medium=r.persistence?.medium_until_minutes;
 if(!Number.isInteger(short)||!Number.isInteger(medium)||short<=0||short>=medium||medium>120||r.humidity_weight!==0||canonical(r.species)!==canonical(builtModel.rules.species)||canonical(r.viewing_hours)!==canonical(builtModel.rules.viewing_hours)||canonical(r.winter_months)!==canonical(builtModel.rules.winter_months))throw Error('INVALID_PREDICTION_RULES');
 if(!Number.isFinite(Date.parse(model.created_at))||Date.parse(model.created_at)>now+300000)throw Error('INVALID_MODEL_TIME');
 const keys=Object.keys(builtModel.table);
 if(Object.keys(model.table).length!==keys.length)throw Error('INVALID_PREDICTION_TABLE');
 for(const key of keys){const entry=model.table[key];if(!Array.isArray(entry)||entry.length!==2||!['HIGH','MEDIUM','LOW','UNKNOWN','CLOSED'].includes(entry[0])||!Array.isArray(entry[1])||!entry[1].length||entry[1].length>5||entry[1].some(code=>!Object.hasOwn(model.reason_text,code)||typeof model.reason_text[code]!=='string'||model.reason_text[code].length>300))throw Error('INVALID_PREDICTION_TABLE');}
 if(Object.values(model.labels).some(v=>typeof v!=='string'||v.length>40)||Object.keys(builtModel.labels).some(k=>!model.labels[k]))throw Error('INVALID_PREDICTION_LABELS');
 const {model_id,...payload}=model;
 const hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(canonical(payload)))),b=>b.toString(16).padStart(2,'0')).join('');
 if(hash!==model_id)throw Error('INVALID_MODEL_CHECKSUM');
 return model;
}
