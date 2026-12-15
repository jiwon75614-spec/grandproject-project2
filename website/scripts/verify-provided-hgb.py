"""Create differential fixtures from the original Python predictor and fitted model."""
import os
os.environ.setdefault('OMP_NUM_THREADS','1');os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
from pathlib import Path
import json,random,sys,joblib,pandas as pd
root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root/'backend/spot_porcupine/1_web'));import predict as P
m=joblib.load(root/'backend/spot_porcupine/1_web/porcupine_model.joblib')['model'];rng=random.Random(54192);rows=[];cases=[]
for i in range(2048):
 t=rng.randrange(600,1020);walk=rng.choice([0,2.5,5,7.5,10,12,15,17.5,20,25,30,60,120]);state={'zone_A':rng.choice(P.ZONES),'zone_B':rng.choice(P.ZONES),'prev_zone_A':rng.choice(P.ZONES),'dwell_A':rng.randrange(0,241),'recent_visible_ratio':rng.random(),'time':'%02d:%02d'%(t//60,t%60),'sunset':'17:17','weekend':bool(i%2),'crowd':rng.random()};now={'weather':rng.choice(P.WEATHERS),'temp':rng.uniform(-10,38),'humidity':rng.uniform(0,100),'light':rng.uniform(0,120000)};fc={'weather':rng.choice(P.WEATHERS),'temp':rng.uniform(-10,38)};n=min(P.HORIZONS,key=lambda x:abs(x-walk));values=[P.ZONES.index(state['zone_A']),state['dwell_A'],t/60,n,P.WEATHERS.index(now['weather']),now['temp'],now['humidity'],now['light'],P.WEATHERS.index(fc['weather']),fc['temp'],1037-t,P.FEED_TIME-t,P.ZONES.index(state['zone_B']),P.ZONES.index(state['prev_zone_A']),state['recent_visible_ratio'],int(state['weekend']),state['crowd']];rows.append(values);cases.append({'state':state,'now':now,'forecast':fc,'walk':walk,'values':values})
probs=m.predict_proba(pd.DataFrame(rows,columns=P.BASE+P.HABIT))[:,1]
for i,(c,p) in enumerate(zip(cases,probs)):
 c['raw']=float(p);c['visible_prob']=round(float(p),2)
 if i<24:assert c['visible_prob']==P.predict_for_web(m,c['state'],c['now'],c['forecast'],c['walk'])['visible_prob']
(root/'tests/fixtures/provided-hgb-parity.json').write_text(json.dumps(cases,ensure_ascii=False,separators=(',',':')))
print('Original Python fixtures generated:',len(cases))
