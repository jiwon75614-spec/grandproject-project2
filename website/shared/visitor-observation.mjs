export const HYRAX_ID = 'rock_hyrax';
const initialVisibility = {
 african_porcupine: 'INVISIBLE',
 japanese_macaque: 'VISIBLE',
};
export const FEATURED_ANIMALS = [...Object.keys(initialVisibility), HYRAX_ID];

const intervalMs = 60_000;

function sample(minute, salt) {
 // A time-based seed gives all visitors the same demo values during each minute.
 let value = minute ^ salt;
 value = Math.imul(value ^ (value >>> 16), 0x45d9f3b);
 value = Math.imul(value ^ (value >>> 16), 0x45d9f3b);
 return ((value ^ (value >>> 16)) >>> 0) / 2 ** 32;
}

export function hyraxDemo(now) {
 const minute = Math.floor(now / intervalMs);
 const visible = sample(minute, 0x38cb7461) < .5;
 const percentage = Math.round((visible ? 45 : 15) + 40 * sample(minute, 0x7619c39b));
 return {visible, probability: percentage / 100, updatedAt: new Date(minute * intervalMs).toISOString()};
}

export function withVisitorObservation(animal, now) {
 const id = animal.animal_id;
 if (id === HYRAX_ID) {
  const demo = hyraxDemo(now);
  const visibility = demo.visible ? 'VISIBLE' : 'INVISIBLE';
  return {...animal, visibility, display_visibility: visibility, display_visibility_source: 'SIMULATED',
   demo_arrival_probability: demo.probability, last_updated: demo.updatedAt};
 }
 if (!Object.hasOwn(initialVisibility, id)) return animal;
 if (!animal.camera_connected && animal.data_source !== 'SCENARIO') {
  return {...animal, display_visibility: initialVisibility[id], display_visibility_source: 'DEFAULT'};
 }
 const source = animal.data_source === 'SCENARIO' || animal.camera?.kind === 'SYNTHETIC_TEST' ? 'SIMULATED' :
  animal.camera?.kind === 'RECORDED_VIDEO' ? 'RECORDED' : 'OBSERVED';
 return {...animal, display_visibility: animal.visibility, display_visibility_source: source};
}
