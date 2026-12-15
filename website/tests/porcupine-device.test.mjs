import test from 'node:test';import assert from 'node:assert/strict';import {createHash,webcrypto} from 'node:crypto';import {deviceUploadAuthorized} from '../worker/porcupine-device.mjs';
if(!globalThis.crypto)globalThis.crypto=webcrypto;
test('private device key works without visitor identity; wrong or missing key fails',async()=>{
 const token='device-test-'.repeat(8),env={PORCUPINE_DEVICE_TOKEN_HASH:createHash('sha256').update(token).digest('hex')};
 const req=t=>new Request('https://example.test/api/porcupine/live-state',{headers:t?{Authorization:'Bearer '+t}:{}});
 assert.equal(await deviceUploadAuthorized(req(token),env),true);
 assert.equal(await deviceUploadAuthorized(req(token+'x'),env),false);
 assert.equal(await deviceUploadAuthorized(req(),env),false);
 assert.equal(await deviceUploadAuthorized(req(token),{}),false);
});
