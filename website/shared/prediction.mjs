import rules from './prediction-rules.json' with {type:'json'};
export {rules};
export {lookupPython as predictOutlook} from './python-outlook.mjs';
export function parseScenario(params,now=Date.now()){
 const animal_id=params.get('animal_id'),visibility=params.get('visibility'),eta=Number(params.get('eta_minutes')),temperature=Number(params.get('temperature_c')),humidity=Number(params.get('humidity_pct')),stamp=params.get('at'),at=Date.parse(stamp||'');
 if(!rules.species[animal_id]||!['VISIBLE','HIDDEN','UNKNOWN'].includes(visibility)||!params.has('eta_minutes')||!Number.isFinite(eta)||eta<0||eta>120||!params.has('temperature_c')||!Number.isFinite(temperature)||temperature< -40||temperature>50||!params.has('humidity_pct')||!Number.isFinite(humidity)||humidity<0||humidity>100||!stamp||!/[Zz]|[+-]\d\d:\d\d$/.test(stamp)||!Number.isFinite(at)||Math.abs(at-now)>366*86400000)throw Error('INVALID_SCENARIO');
 return {animal:{animal_id,visibility:visibility==='HIDDEN'?'INVISIBLE':visibility,data_source:'SCENARIO',official_status:'UNKNOWN'},eta_minutes:eta,weather:{temperature_c:temperature,humidity_pct:humidity,status:'OK',observed_at:new Date(at).toISOString()},now:at,scenario:true};
}
