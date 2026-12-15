import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createRequire} from 'node:module';
import React from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {transform} from 'esbuild';
const {code}=await transform(readFileSync('src/PorcupinePrediction.tsx','utf8'),{loader:'tsx',format:'cjs',jsx:'transform'});
const module={exports:{}};
new Function('require','module','exports',code)(createRequire(import.meta.url),module,module.exports);
const Prediction=module.exports.default;
const render=p=>renderToStaticMarkup(React.createElement(Prediction,{prediction:p,loading:false,eta:12}));
test('visitor sees exactly the model probability even when an old response still carries a wide range',()=>{
 const html=render({source_function:'get_porcupine_status',prediction_status:'PROVIDED_PORCUPINE_SERVICE',visible_prob:.74,probability:.74,probability_range:{min:.04,max:.97,note:'old range'},label:'74%',level:'HIGH',forecast_weather:'흐림'});
 assert.match(html,/aria-label="도착 시 보일 확률 74%"/);assert.ok(!html.includes('4–97'));assert.ok(!html.includes('예측 범위'));assert.ok(!html.includes('old range'));
});
test('an unavailable model result does not render a made-up zero or range',()=>{
 const html=render({source_function:'get_porcupine_status',prediction_status:'DATA_UNAVAILABLE',visible_prob:null,probability:null,probability_range:{min:0,max:1}});
 assert.match(html,/잠시 후 다시 확인해 주세요/);assert.ok(!html.includes('도착 시 보일 확률 0%'));assert.ok(!html.includes('0–100'));
});
test('temperature-limited forecast displays 0%, the reason and the example state',()=>{
 const html=render({source_function:'get_porcupine_status',prediction_status:'TEMPERATURE_LIMIT',visible_prob:0,
  probability:0,temperature_limited:true,message:'도착할 때 기온이 0℃ 미만으로 예보돼 방사하지 않을 수 있어요.',
  level:'CLOSED',animal_state_source:'EXAMPLE_STATE',forecast_weather:'맑음',
  reasons:['SPOT 일본원숭이 예측 기준에 따라 0℃ 미만이면 예측을 0%로 표시해요.']});
 assert.match(html,/aria-label="도착 시 보일 확률 0%"/);
 assert.match(html,/0℃ 미만으로 예보/);
 assert.match(html,/예시 상태로 계산/);
 assert.match(html,/SPOT 일본원숭이 예측 기준/);
});
