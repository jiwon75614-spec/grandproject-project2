import seed from './catalog.json' with {type:'json'};
import contract from './contracts.json' with {type:'json'};
export const catalog=seed.map(a=>({...a}));
export const CORE_IDS=contract.animal_ids; // Legacy ingestion IDs; current AI eligibility is separate.
export const DEMO_ONLY_IDS=['rock_hyrax'];
export const STALE_MS=contract.stale_seconds*1000;
export const schemaVersion=contract.schema_version;
export function effectiveState(animal,now=Date.now()){
 if(animal.data_source==='AI' && (!animal.observed_at || !Number.isFinite(Date.parse(animal.observed_at)) || now-Date.parse(animal.observed_at)>STALE_MS))return {...animal,visibility:'UNKNOWN',stale:true};
 return {...animal,stale:false};
}
export function validateUpdate(body,now=Date.now()){
 if(!body || !CORE_IDS.includes(body.animal_id))throw new Error('INVALID_ANIMAL_ID');
 if(!contract.visibility.includes(body.visibility))throw new Error('INVALID_VISIBILITY');
 if(body.confidence!=null && (typeof body.confidence!=='number'||!Number.isFinite(body.confidence)||body.confidence<0||body.confidence>1))throw new Error('INVALID_CONFIDENCE');
 const timestamp=body.observed_at?Date.parse(body.observed_at):now;
 if(!Number.isFinite(timestamp)||timestamp>now+30_000||now-timestamp>300_000)throw new Error('INVALID_OBSERVED_AT');
 return {...body,observed_at:new Date(timestamp).toISOString()};
}
