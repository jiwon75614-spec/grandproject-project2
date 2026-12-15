"""Export the supplied fitted trees without training or changing their decisions."""
import base64,gzip,hashlib,json,os,sys
os.environ.setdefault('OMP_NUM_THREADS','1');os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
from pathlib import Path
import joblib,numpy as np
root=Path(__file__).resolve().parents[1];path=root/'backend/spot_porcupine/1_web/porcupine_model.joblib';bundle=joblib.load(path);m=bundle['model']
cat=[i for i,x in enumerate(m.is_categorical_) if x];num=[i for i,x in enumerate(m.is_categorical_) if not x]
encoder=m._preprocessor.named_transformers_['encoder']
trees=[];covers=[]
for predictors in m._predictors:
 assert len(predictors)==1
 t=predictors[0];nodes=[]
 for n in t.nodes:
  if n['is_leaf']:nodes.append(float(n['value']))
  else:nodes.append([int(n['feature_idx']),float(n['num_threshold']),int(n['left']),int(n['right']),int(n['missing_go_to_left']),t.raw_left_cat_bitsets[int(n['bitset_idx'])].tolist() if n['is_categorical'] else None])
 trees.append(nodes);covers.append([int(x) for x in t.nodes['count']])
data={'format':'provided-sklearn-hgb-1','model_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'sklearn_version':bundle['sklearn_version'],'feature_names':m.feature_names_in_.tolist(),'order':cat+num,'categories':[x.tolist() for x in encoder.categories_],'baseline':float(m._baseline_prediction[0,0]),'feed_time':int(bundle['feed_time']),'trees':trees,'covers':covers}
raw=json.dumps(data,separators=(',',':'),allow_nan=False).encode();encoded=base64.b64encode(gzip.compress(raw,mtime=0)).decode();(root/'shared/provided-hgb-model.mjs').write_text('// Generated from the supplied joblib. No fit() or retraining. Server-only.\nexport default '+json.dumps(encoded)+';\n')
print('Exported %d trees; model SHA256 %s' % (len(trees),data['model_sha256']))
