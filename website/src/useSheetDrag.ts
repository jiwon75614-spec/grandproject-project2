import {useRef,useState} from 'react';
import type {PointerEvent,KeyboardEvent,Dispatch,SetStateAction} from 'react';

/** Drag the handle independently of the sheet's scrollable content. */
export function useSheetDrag(value:number,setValue:Dispatch<SetStateAction<number>>,toggle:()=>void){
 const active=useRef<{id:number;y:number;height:number;available:number}|null>(null),moved=useRef(false);
 const [dragging,setDragging]=useState(false);
 return {dragging,bindings:{
  onPointerDown:(e:PointerEvent<HTMLButtonElement>)=>{
   if(e.button!==0)return;
   const sheet=e.currentTarget.closest('section'),shell=e.currentTarget.closest('.map-shell');if(!sheet||!shell)return;
   const available=shell.getBoundingClientRect().height;
   active.current={id:e.pointerId,y:e.clientY,height:sheet.getBoundingClientRect().height,available};moved.current=false;
   e.currentTarget.setPointerCapture(e.pointerId);e.preventDefault();setDragging(true);
  },
  onPointerMove:(e:PointerEvent<HTMLButtonElement>)=>{
   const a=active.current;if(!a||a.id!==e.pointerId)return;
   const delta=a.y-e.clientY;if(Math.abs(delta)>4)moved.current=true;
   if(moved.current)setValue(Math.max(64,Math.min(a.available-90,a.height+delta))/a.available*100);
  },
  onPointerUp:(e:PointerEvent<HTMLButtonElement>)=>{if(active.current?.id!==e.pointerId)return;active.current=null;setDragging(false);if(e.currentTarget.hasPointerCapture(e.pointerId))e.currentTarget.releasePointerCapture(e.pointerId);},
  onPointerCancel:()=>{active.current=null;setDragging(false);},
  onClick:()=>{if(moved.current){moved.current=false;return;}toggle();},
  onKeyDown:(e:KeyboardEvent<HTMLButtonElement>)=>{
   if(!['ArrowUp','ArrowDown','Home','End'].includes(e.key))return;e.preventDefault();
   setValue(e.key==='Home'?0:e.key==='End'?85:Math.max(0,Math.min(85,value+(e.key==='ArrowUp'?10:-10))));
  }
 }};
}
