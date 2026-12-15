// Presentation lock: visitors remain read-only; only the delivered device key
// can update porcupine observations. Older integration/bridge writers are paused.
export const presentationLocked=env=>env.PORCUPINE_PRESENTATION_LOCK==='1';
export function blockedWrite(path,method,env){
 if(!presentationLocked(env)||['GET','HEAD','OPTIONS'].includes(method))return false;
 return ['/api/demo/visibility','/api/visibility','/api/prediction/model','/api/integration/access'].includes(path)||path.startsWith('/api/porcupine/bridge/');
}
