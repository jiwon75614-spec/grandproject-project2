import test from 'node:test';
import assert from 'node:assert/strict';
import {catalog} from '../shared/catalog.mjs';
import {zoneGuide} from '../shared/zone-guide.mjs';
test('all 37 registered animals can be found exactly once through the seven map section icons',()=>{
 assert.equal(zoneGuide.length,7);
 const ids=zoneGuide.flatMap(z=>z.animal_ids);
 assert.equal(new Set(ids).size,ids.length);
 assert.deepEqual([...ids].sort(),catalog.map(a=>a.animal_id).sort());
});
