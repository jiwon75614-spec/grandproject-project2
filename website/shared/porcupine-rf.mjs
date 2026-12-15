export function parseForest(buffer){
 const view=new DataView(buffer);if(new TextDecoder().decode(new Uint8Array(buffer,0,8))!=='SPOTRF02')throw Error('INVALID_FOREST_FORMAT');
 const length=view.getUint32(8,true),meta=JSON.parse(new TextDecoder().decode(new Uint8Array(buffer,12,length))),base=Math.ceil((12+length)/8)*8;
 const arrays={};for(const [name,s] of Object.entries(meta.sections)){const offset=base+s.offset;arrays[name]=s.dtype==='<i4'?new Int32Array(buffer,offset,s.length):s.dtype==='<i2'?new Int16Array(buffer,offset,s.length):new Float64Array(buffer,offset,s.length);}
 return {meta,...arrays};
}
export function nearestHorizon(walk,horizons=[5,10,15,20,30]){return horizons.reduce((best,n)=>Math.abs(n-walk)<Math.abs(best-walk)?n:best,horizons[0]);}
// Python round(x, 2): exact binary64 ratio and ties-to-even, for probabilities >= 0.
export function roundProbability(value){
 const view=new DataView(new ArrayBuffer(8));view.setFloat64(0,value,false);const hi=view.getUint32(0,false),lo=view.getUint32(4,false),exp=((hi>>>20)&2047)-1023-52;
 const mantissa=(BigInt((hi&0xfffff)|0x100000)<<32n)|BigInt(lo);let numerator=mantissa*100n,denominator=1n;
 if(value===0)return 0;if(exp<0)denominator<<=BigInt(-exp);else numerator<<=BigInt(exp);
 let q=numerator/denominator;const r=numerator%denominator;if(2n*r>denominator||2n*r===denominator&&q%2n===1n)q++;
 return Number(q)/100;
}
export function predictForWeb(forest,input){
 const {time_str,now,forecast,walk_min}=input,{meta}=forest;
 const [h,m]=time_str.split(':').map(Number),n=nearestHorizon(walk_min,meta.horizons),wn=meta.weathers.indexOf(now.weather),wa=meta.weathers.indexOf(forecast.weather);
 const values={hour:h+m/60,n,temp_now:now.temp,humid_now:now.humidity,light_now:now.light,temp_arrive:forecast.temp};
 meta.weathers.forEach((_,i)=>{values['wnow_'+i]=Number(wn===i);values['warr_'+i]=Number(wa===i);});
 const x=meta.features.map(name=>Math.fround(values[name])),probs=Array(meta.classes.length).fill(0);
 for(const root of meta.roots){let node=root;while(forest.left[node]>=0)node=x[forest.feature[node]]<=forest.threshold[node]?forest.left[node]:forest.right[node];const leaf=-forest.left[node]-1;for(let j=0;j<probs.length;j++)probs[j]+=forest.leaves[leaf*probs.length+j];}
 for(let j=0;j<probs.length;j++)probs[j]/=meta.roots.length;
 const index=meta.classes.indexOf(1),visible=index<0?0:probs[index];
 return {animal:'아프리카 포큐파인',arrive_in_min:walk_min,now_weather:now.weather,forecast_weather:forecast.weather,visible_prob:roundProbability(visible),requires_current_location:false,model_horizon_minutes:n};
}
