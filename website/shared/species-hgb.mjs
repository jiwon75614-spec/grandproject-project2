import porcupine from './porcupine-hgb-model.json' with {type:'json'};
import macaque from './macaque-hgb-model.json' with {type:'json'};
import porcupineExample from '../backend/spot_porcupine/1_web/demo_live_state.json' with {type:'json'};

export const SPECIES = {
  porcupine: {
    id: 'african_porcupine', name: '아프리카 포큐파인', model: porcupine,
    version: 'porcupine-hgb-v2-pooled-hidden', cameraSlot: 'camera', example: porcupineExample,
  },
  macaque: {
    id: 'japanese_macaque', name: '일본원숭이', model: macaque,
    version: 'macaque-hgb', cameraSlot: 'camera_macaque', crowd: 0.3,
    example: {
      visible: false,
      state: {zone_A: '내실', zone_B: '내실', prev_zone_A: '탁자', dwell_A: 40, recent_visible_ratio: 0},
    },
  },
};
export const AI_ANIMAL_IDS = Object.values(SPECIES).map(species => species.id);
export const speciesForAnimal = id => Object.values(SPECIES).find(species => species.id === id);

const PORCUPINE_ZONE_CODES = new Map([
  ['관람창 앞', '관람창앞'], ['가운데 모래', '벽쪽모래'], ['덤불 앞', '덤불더미'],
  ['덤불 뒤', '가려짐'], ['굴입구', '가려짐'], ['타이어은신처', '가려짐'],
]);

export function observationZoneVisibility(species, zone) {
  return species.model.visible[species.model.zones.indexOf(modelZone(species.model, zone))];
}

const modelZone = (model, zone) => model === porcupine ? PORCUPINE_ZONE_CODES.get(zone) ?? zone : zone;

const WEATHER_LIGHT = {'맑음': 1, '흐림': 0.4, '비': 0.15};
const minutes = time => {
  const [hour, minute] = time.split(':').map(Number);
  return hour * 60 + minute;
};
const oneHot = (values, value) => values.map(candidate => Number(candidate === value));

export function estimateLight(weather, seoulMinute) {
  const sun = Math.max(0, Math.sin((seoulMinute / 60 - 7) / 11 * Math.PI));
  return Math.round(60000 * sun * (WEATHER_LIGHT[weather] ?? 0.4));
}

export function forecastHorizon(model, walk) {
  return model.horizons.reduce((best, n) => Math.abs(n - walk) < Math.abs(best - walk) ? n : best);
}

export function speciesFeatures(model, state, now, forecast, walk) {
  const minute = minutes(state.time);
  const values = [
    ...oneHot(model.zones, modelZone(model, state.zone_A)), ...oneHot(model.zones, modelZone(model, state.zone_B)),
    ...oneHot(model.zones, modelZone(model, state.prev_zone_A || state.zone_A)),
    ...oneHot(model.weathers, now.weather), ...oneHot(model.weathers, forecast.weather),
    state.dwell_A, minute / 60, forecastHorizon(model, walk), now.temp, now.humidity,
    now.light ?? estimateLight(now.weather, minute), forecast.temp, minutes(state.sunset) - minute,
    model.feed_time - minute, state.recent_visible_ratio, Number(state.weekend),
  ];
  if (model.features.at(-1) === 'crowd') values.push(state.crowd);
  return values;
}

const referenceCache = new WeakMap();
function references(tree) {
  if (!referenceCache.has(tree)) {
    const values = [];
    const visit = index => {
      const [, , , left, right, leaf, value] = tree[index];
      return values[index] = leaf ? value : (visit(left) + visit(right)) / 2;
    };
    visit(0);
    referenceCache.set(tree, values);
  }
  return referenceCache.get(tree);
}

function score(model, input, effects) {
  let result = model.baseline;
  for (const tree of model.trees) {
    const referencesByNode = effects && references(tree);
    let index = 0;
    while (true) {
      const [feature, threshold, missingLeft, left, right, leaf, value] = tree[index];
      if (leaf) {
        result += value;
        break;
      }
      const inputValue = input[feature];
      const next = (inputValue == null || Number.isNaN(inputValue) ? missingLeft : inputValue <= threshold)
        ? left : right;
      if (effects) effects[feature] += referencesByNode[next] - referencesByNode[index];
      index = next;
    }
  }
  return result;
}

export function predictSpeciesRaw(model, input) {
  return 1 / (1 + Math.exp(-score(model, input)));
}

export function predictSpecies(model, state, now, forecast, walk) {
  const probability = predictSpeciesRaw(model, speciesFeatures(model, state, now, forecast, walk));
  return Math.round(probability * 100) / 100;
}

export function explainSpecies(model, state, now, forecast, walk) {
  const effects = Array(model.features.length).fill(0);
  score(model, speciesFeatures(model, state, now, forecast, walk), effects);
  return Object.fromEntries(model.features.map((key, i) => [key, effects[i]]));
}
