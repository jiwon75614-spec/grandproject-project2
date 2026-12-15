import test from 'node:test';
import assert from 'node:assert/strict';
import {api} from '../worker/api.mjs';

const at = Date.parse('2026-11-20T14:00:00+09:00');
const get = (query, weather = {status:'OK', weather:'흐림', temperature_c:9, humidity_pct:60}) =>
 api(new Request('https://spot.test/api/porcupine/rehearsal' + query), {
  DB: {prepare() {throw Error('Rehearsal must not access production observations');}},
 }, {now: () => at, getWeather: async () => weather});

test('rehearsal returns the saved playback times and HGB forecasts without reading or changing shared observations', async () => {
 const response = await get('?eta_minutes=9');
 assert.equal(response.status, 200);
 const {start, end, video_bytes, frames} = await response.json();
 assert.equal(video_bytes, 316949565);
 assert.deepEqual([start, end, frames.length], [160, 280, 121]);
 assert.equal(frames[0].visible, false);
 assert.equal(frames.find(frame => frame.at === 172).visible, true);
 assert.ok(frames.every(frame => frame.probability >= 0 && frame.probability <= 1));
 assert.ok(new Set(frames.map(frame => frame.probability)).size > 1);
 assert.deepEqual(Object.keys(frames[0]), ['at', 'visible', 'probability']);
});

test('rehearsal keeps the temperature limit and requires a walking time in range', async () => {
 for (const query of ['', '?eta_minutes=31', '?eta_minutes=abc']) assert.equal((await get(query)).status, 400);
 const {frames} = await (await get('?eta_minutes=9', {status:'OK', weather:'맑음', temperature_c:-3, humidity_pct:60})).json();
 assert.ok(frames.every(frame => frame.probability === 0));
});
