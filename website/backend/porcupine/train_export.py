import os
os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
os.environ.setdefault('OMP_NUM_THREADS','1')
os.environ.setdefault('LOKY_MAX_CPU_COUNT','4')
try:os.sched_setaffinity(0,sorted(os.sched_getaffinity(0))[:4])
except AttributeError:pass
import sys,json,time,gzip,struct,hashlib
from pathlib import Path
import numpy as np,pandas as pd,sklearn
from predict import prepare,make_pairs,train,evaluate,features,predict_for_web,WEATHERS,HORIZONS
root=Path(__file__).resolve().parent
import argparse
parser=argparse.ArgumentParser(description='현재 위치 없이 행동 로그로 학습하고 웹용 모델을 내보냅니다.')
parser.add_argument('--data',type=Path,default=root/'fake_porcupine_log.csv')
parser.add_argument('--out',type=Path,default=root/'output')
args=parser.parse_args();csv=args.data;output=args.out;output.mkdir(parents=True,exist_ok=True)
df=prepare(pd.read_csv(csv));tr=df[df.day<48];te=df[df.day>=48]
train_p,test_p=make_pairs(tr,0),make_pairs(te,1)
print(json.dumps({'stage':'training','train_days':48,'test_days':12,'train_pairs':len(train_p),'test_pairs':len(test_p)}),flush=True)
models={}
for name,uw in [('시간기준',False),('환경포함',True)]:
 start=time.time();models[name]=(train(train_p,uw),uw);print(name+' trained in '+str(round(time.time()-start,1))+'s',flush=True)
metrics=evaluate(test_p,models);print(metrics.to_string(index=False),flush=True)
rf=models['환경포함'][0];names=list(features(train_p.iloc[:1],True).columns)
left=[];right=[];feature=[];threshold=[];leaves=[];roots=[];node_offset=0
for estimator in rf.estimators_:
 tree=estimator.tree_;roots.append(node_offset)
 for i in range(tree.node_count):
  leaf=tree.children_left[i]<0
  if leaf:
   probs=tree.value[i][0].astype(float);probs=probs/probs.sum()
   left.append(-len(leaves)-1);right.append(-1);leaves.append(probs)
  else:
   left.append(int(tree.children_left[i])+node_offset);right.append(int(tree.children_right[i])+node_offset)
  feature.append(int(tree.feature[i]));threshold.append(float(tree.threshold[i]))
 node_offset+=tree.node_count
arrays=[('left',np.array(left,dtype='<i4')),('right',np.array(right,dtype='<i4')),('feature',np.array(feature,dtype='<i2')),('threshold',np.array(threshold,dtype='<f8')),('leaves',np.array(leaves,dtype='<f8').reshape(-1))]
raw=bytearray();sections={}
for key,array in arrays:
 while len(raw)%8:raw.append(0)
 sections[key]={'offset':len(raw),'length':array.size,'dtype':array.dtype.str};raw.extend(array.tobytes())
header={'format':'SPOTRF02','features':names,'classes':rf.classes_.tolist(),'roots':roots,'sections':sections,'weathers':WEATHERS,'horizons':HORIZONS,'task':'FUTURE_VISIBILITY','requires_current_location':False,'n_estimators':rf.n_estimators,'node_count':len(left),'leaf_count':len(leaves),'data_kind':'SYNTHETIC','dataset_sha256':hashlib.sha256(csv.read_bytes()).hexdigest(),'sklearn_version':sklearn.__version__,'training_days':list(range(48)),'test_days':list(range(48,60)),'parameters':{'n_estimators':200,'min_samples_leaf':40,'max_depth':16,'max_features':None,'random_state':0}}
meta=json.dumps(header,ensure_ascii=False,separators=(',',':')).encode();packed=b'SPOTRF02'+struct.pack('<I',len(meta))+meta
while len(packed)%8:packed+=b'\x00'
packed+=raw
compressed=gzip.compress(packed,compresslevel=9,mtime=0);(output/'porcupine.rf.gz').write_bytes(compressed)
manifest={'model_id':hashlib.sha256(compressed).hexdigest(),'data_kind':'SYNTHETIC','dataset_rows':len(df),'dataset_days':60,'train_days':48,'test_days':12,'features':names,'classes':rf.classes_.tolist(),'horizons':HORIZONS,'weathers':WEATHERS,'task':'FUTURE_VISIBILITY','requires_current_location':False,'metrics':metrics.to_dict(orient='records'),'compressed_bytes':len(compressed),'raw_bytes':len(packed),'node_count':len(left),'leaf_count':len(leaves),'generator':'train_export.py','parameters':header['parameters']}
(output/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
# Cross-language fixtures contain no current animal state.
rng=np.random.default_rng(41);cases=[]
for clock in ['10:00','11:30','14:05','16:55']:
 for weather in WEATHERS:
  for forecast_weather in WEATHERS:
   for walk in [5,7.5,10,12.5,15,20,25,30,44]:
    inp={'time_str':clock,'now':{'weather':weather,'temp':float(rng.uniform(-10,35)),'humidity':int(rng.integers(20,101)),'light':int(rng.integers(0,70001))},'forecast':{'weather':forecast_weather,'temp':float(rng.uniform(-10,35))},'walk_min':walk}
    cases.append({'input':inp,'expected':predict_for_web(rf,**inp)})
(output/'parity.json').write_text(json.dumps(cases,ensure_ascii=False,separators=(',',':'))+'\n')
metrics.to_csv(output/'synthetic_evaluation.csv',index=False,encoding='utf-8-sig')
print(json.dumps({'stage':'exported','compressed_bytes':len(compressed),'raw_bytes':len(packed),'nodes':len(left),'leaves':len(leaves),'parity_cases':len(cases),'model_id':manifest['model_id']}),flush=True)
