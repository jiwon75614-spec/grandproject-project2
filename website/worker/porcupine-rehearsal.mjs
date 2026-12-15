import recording from './porcupine-rehearsal.json' with {type:'json'};
import {SPECIES, predictSpecies} from '../shared/species-hgb.mjs';
import {contextFromWeather} from './porcupine-service.mjs';
import {getWeather} from './weather.mjs';

export async function rehearsalForecast(env, services, eta) {
 const {start, end, video_bytes, frames} = recording;
 const now = services.now?.() ?? Date.now();
 const weather = await (services.getWeather || getWeather)(env);
 const {payload} = contextFromWeather(weather, eta, now);
 const kst = new Date(now + 9 * 3600000);
 const clock = kst.toISOString().slice(11, 16);
 const weekend = [0, 6].includes(kst.getUTCDay());
 const cold = payload.now_weather.temp < 0 || payload.forecast.temp < 0;
 return {
  start, end, video_bytes,
  frames: frames.map(({at, visible, state}) => ({
   at, visible,
   probability: cold ? 0 : predictSpecies(SPECIES.porcupine.model, {
    ...state, time: clock, sunset: payload.sunset, weekend,
   }, payload.now_weather, payload.forecast, payload.walk_min),
  })),
 };
}
