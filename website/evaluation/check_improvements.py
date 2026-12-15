"""Evaluate cached detections against provisional labels. Evaluation labels never enter production."""
import argparse,importlib.util,json,sys,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'camera'))
from replay_analysis import replay_records,load_recording
from tracker import PorcupineTracker

def raw_replay(cls,records,zones,conf):
 tr=cls(str(zones));cfg=json.loads(Path(zones).read_text());sx=cfg['image_size'][0];sy=cfg['image_size'][1]
 for r in records:
  boxes=[tuple(v*(sx/r['w'] if i%2==0 else sy/r['h'])for i,v in enumerate(d['xyxy']))for d in r['detections']if d['cls']==0 and d['conf']>=conf]
  tr.update(r['t'],boxes)
  yield {'frame_index':r['frame_index'],'visible':tr.led_state()['visible'],'animals':tr.animals(),'tracking':{}}

def score(rows,truth):
 visible_ok=total=hidden_ok=hidden_total=decided=decided_ok=unknown=0
 for r in rows:
  f=truth.get(r['frame_index'])
  if f is None:continue
  total+=1;visible_ok+=r['visible']==bool(f['animals'])
  status=r['tracking'].get('observation_status', 'VISIBLE' if r['visible'] else 'HIDDEN')
  if status=='UNKNOWN':unknown+=1
  else:decided+=1;decided_ok+=(status=='VISIBLE')==bool(f['animals'])
  if 'hidden_location'in f:
   hidden_total+=1
   seen=[a for a in r['animals']if not a['visible'] and a.get('zone_basis')!='PRIOR_ONLY' and a.get('last_seen_sec_ago',0)is not None]
   # For legacy trackers, hidden animals with any observed history are encoded via last_seen in the wrapper below.
   if seen and not r['visible']:
    a=min(seen,key=lambda a:a.get('last_seen_sec_ago',1e9));hidden_ok+=a['zone']==f['hidden_location']['zone']
 return {'samples':total,'legacy_boolean_matches':visible_ok,'legacy_boolean_accuracy':round(visible_ok/total,4),'decided':decided,'unknown':unknown,'decided_matches':decided_ok,'decision_accuracy':round(decided_ok/decided,4)if decided else None,'hidden_location_correct':hidden_ok,'hidden_location_samples':hidden_total}

def main():
 p=argparse.ArgumentParser();p.add_argument('--ground-truth',default=str(ROOT/'evaluation/data/ground_truth_provisional.json'));p.add_argument('--out',default=str(ROOT/'evaluation/results/improvement_audit.json'));a=p.parse_args()
 truth_doc=json.loads(Path(a.ground_truth).read_text(encoding='utf-8-sig'));truth={f['frame_index']:f for f in truth_doc['frames']}
 records=[json.loads(l)for l in (ROOT/'camera/demo/porcupine_detections.jsonl').read_text().splitlines()if l.strip()]
 spec=importlib.util.spec_from_file_location('original_tracker',ROOT/'original_ai/2_camera/tracker.py');old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
 cfg=json.loads((ROOT/'camera/zones_video18_proposed.json').read_text());cfg.pop('hidden_prior',None)
 with tempfile.TemporaryDirectory()as tmp:
  z=Path(tmp)/'zones.json';z.write_text(json.dumps(cfg))
  result={'original_cached':score(raw_replay(old.PorcupineTracker,records,z,.3),truth),'uploaded_patch_cached':score(raw_replay(PorcupineTracker,records,ROOT/'camera/zones_video18_proposed.json',.1),truth),'current_cut_reset_and_unknown':score(load_recording(ROOT),truth)}
 result['limitations']=['Same edited video, not independent validation','Provisional AI-labelled reference, not human-verified','Cached MegaDetector boxes; no detector rerun or new model weights','Unknowns are reported separately; they are not counted as correct','Future HGB prediction accuracy was not measured']
 Path(a.out).parent.mkdir(parents=True,exist_ok=True);Path(a.out).write_text(json.dumps(result,ensure_ascii=False,indent=2));print(json.dumps(result,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
