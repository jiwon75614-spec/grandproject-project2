import React from 'react';
export default function PorcupineCurrent({animal}:{animal:any}){
 const known=(animal.camera_connected===true||animal.data_source==='SCENARIO')&&['VISIBLE','INVISIBLE'].includes(animal.visibility);
 const visible=animal.visibility==='VISIBLE';
 return <section className="porcupine-current" aria-label="현재 관찰 상태">
  <small>지금 관찰할 수 있나요?</small>
  <div className={'current-state '+(!known?'unknown':visible?'visible':'hidden')}><i/><strong>{known?(visible?'지금은 보여요':'지금은 안 보여요'):'알 수 없음'}</strong></div>
 </section>;
}
