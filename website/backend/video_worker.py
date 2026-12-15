"""Trained visibility classifier adapter. Never uses ImageNet classes as visibility."""
import argparse, os, time, json
from pathlib import Path
from datetime import datetime, timezone
def main():
    import cv2, requests
    from ultralytics import YOLO
    contract=json.loads((Path(__file__).resolve().parents[1]/'shared/contracts.json').read_text())
    parser=argparse.ArgumentParser()
    parser.add_argument('--animal',choices=contract['animal_ids'],required=True)
    parser.add_argument('--video',required=True)
    parser.add_argument('--model',required=True,help='Fine-tuned visible/invisible best.pt')
    parser.add_argument('--api',default='http://127.0.0.1:8000')
    parser.add_argument('--recorded-demo',action='store_true',help='Recorded playback updates demo endpoint only, never live AI')
    parser.add_argument('--threshold',type=float,default=.75)
    args=parser.parse_args()
    model=YOLO(args.model)
    names={str(v).lower() for v in model.names.values()}
    if names!={'visible','invisible'}:raise SystemExit('Train a binary visible/invisible classifier first. Base ImageNet weights cannot be used.')
    if not args.recorded_demo and not os.environ.get('AI_WRITE_TOKEN'):raise SystemExit('Set AI_WRITE_TOKEN for live ingestion')
    cap=cv2.VideoCapture(args.video);last_sent=0;candidate=None;streak=0
    endpoint='/api/demo/visibility' if args.recorded_demo else '/api/visibility'
    def send(state,confidence=None):
        payload={'animal_id':args.animal,'visibility':state,'confidence':confidence,'observed_at':datetime.now(timezone.utc).isoformat()}
        headers={} if args.recorded_demo else {'Authorization':'Bearer '+os.environ['AI_WRITE_TOKEN']}
        r=requests.post(args.api.rstrip('/')+endpoint,json=payload,headers=headers,timeout=8);r.raise_for_status()
        # Keep a local real-history copy when posting to the hosted Worker.
        local=os.environ.get('LOCAL_AI_API')
        if local and not args.recorded_demo:
            requests.post(local.rstrip('/')+'/api/visibility',json=payload,headers=headers,timeout=8).raise_for_status()
    try:
        if not cap.isOpened():send('UNKNOWN');raise SystemExit('Video could not be opened')
        fps=cap.get(cv2.CAP_PROP_FPS) or 25
        frame=0
        while True:
            ok,image=cap.read()
            if not ok:send('UNKNOWN');break
            frame+=1
            if args.recorded_demo and frame%max(1,round(fps*2))!=0:continue
            if not args.recorded_demo and time.monotonic()-last_sent<2:continue
            last_sent=time.monotonic()
            result=model(image,verbose=False)[0].probs
            confidence=float(result.top1conf);state=str(model.names[int(result.top1)]).upper() if confidence>=args.threshold else 'UNKNOWN'
            streak=streak+1 if candidate==state else 1;candidate=state
            send(state if state=='UNKNOWN' or streak>=3 else 'UNKNOWN',confidence)
            if args.recorded_demo:time.sleep(2)
    finally:cap.release()
if __name__=='__main__':main()
