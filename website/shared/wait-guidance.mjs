import {HORIZONS} from './provided-hgb.mjs';
export const WAIT_POLICY=Object.freeze({threshold:.70,max_wait_minutes:15,nearby_minutes:10});
export function recommendWait({walk_min,arrival_probability,at=Date.now(),current_visible=false,unavailable=false,pointProbability},policy=WAIT_POLICY){
 const limit=Math.max(...HORIZONS),base={threshold:policy.threshold,max_wait_minutes:policy.max_wait_minutes,forecast_limit_minutes:limit,method:'POINT_IN_TIME',wait_minutes:null,probability:null,target_at:null,samples:[],comparison_window_minutes:0,note:'각 시점의 보일 확률을 비교한 추천이에요. 도착 시점의 입력 날씨가 이어진다고 가정해요.'};
 const finish=(status,message,detail,extra={})=>({...base,status,message,detail,...extra});
 const arrivalAt=at+walk_min*60000;
 if(unavailable||arrival_probability===null)return finish('UNAVAILABLE','지금은 대기 시간을 추천할 수 없어요.','잠시 후 다시 확인해 주세요.');
 if(current_visible&&walk_min<=policy.nearby_minutes)return finish('NEARBY_VISIBLE','먼저 바로 관찰해 보세요.','현재 보이며 가까운 도보 범위 안에 있어요.',{wait_minutes:0});
 if(walk_min>limit)return finish('OUT_OF_RANGE','대기 시간까지 예측하기에는 너무 먼 거리예요.','현재 모델은 출발 후 최대 '+limit+'분까지 비교해요.');
 if(walk_min>=HORIZONS[0]&&arrival_probability>=policy.threshold)return finish('ARRIVAL_FAVORABLE','추가 대기 없이 먼저 관찰해 보세요.','도착 시점 예측이 추천 기준 '+Math.round(policy.threshold*100)+'% 이상이에요.',{wait_minutes:0,probability:arrival_probability,target_at:new Date(arrivalAt).toISOString()});
 const window=Math.max(0,Math.min(policy.max_wait_minutes,limit-walk_min));
 const samples=HORIZONS.filter(n=>n>walk_min+1e-8&&n-walk_min<=window+1e-8).map(n=>({after_start_minutes:n,wait_minutes:Number((n-walk_min).toFixed(3)),probability:pointProbability(n),at:new Date(at+n*60000).toISOString()}));
 if(!samples.every(s=>typeof s.probability==='number'&&Number.isFinite(s.probability)&&s.probability>=0&&s.probability<=1))return finish('UNAVAILABLE','지금은 대기 시간을 추천할 수 없어요.','예측 결과를 다시 확인하고 있어요.');
 const choice=samples.find(s=>s.probability>=policy.threshold),common={samples,comparison_window_minutes:Number(window.toFixed(3))};
 if(choice){
  const label=choice.wait_minutes<1?'1분 미만':`약 ${Math.round(choice.wait_minutes)}분`;
  return finish('WAIT_RECOMMENDED',`도착 후 ${label} 더 기다려 보세요.`,`그 시점에 보일 확률은 ${Math.round(choice.probability*100)}%로 예측돼요.`,{...common,wait_minutes:choice.wait_minutes,probability:choice.probability,target_at:choice.at});
 }
 if(!samples.length)return finish('NO_LATER_POINT','추가 대기를 추천할 시점이 없어요.','모델의 예측 범위에 가까워요.',common);
 return finish('THRESHOLD_NOT_REACHED','추천할 대기 시간을 찾지 못했어요.',`비교 가능한 ${Math.ceil(window)}분 범위에서 ${Math.round(policy.threshold*100)}% 이상인 시점이 없어요.`,common);
}
