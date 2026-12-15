import fs from 'node:fs';
import {spawnSync} from 'node:child_process';
for(const file of ['README.md','AI_INTEGRATION.md','TEST_REPORT.md','SOURCES.md','PYTHON_CONNECTION.md','PREDICTION_GUIDE.md','PORCUPINE_ML.md','SPOT_PYTHON_API.md'])fs.copyFileSync(file,'public/'+file);
fs.copyFileSync('backend/visibility_test.py','public/visibility_test.py');
fs.copyFileSync('backend/prediction_pipeline.py','public/prediction_pipeline.py');
const pythonBundle=spawnSync('python3',['-c',`from pathlib import Path
import zipfile
with zipfile.ZipFile('public/wander-prediction-python.zip','w',zipfile.ZIP_DEFLATED) as z:
 z.write('backend/prediction_pipeline.py','prediction_pipeline.py')
 z.write('shared/prediction-rules.json','prediction_rules.json')
 z.write('PREDICTION_GUIDE.md','READ_ME.md')
 for p in sorted(Path('public/python-analysis').glob('*')):
  if p.is_file():z.write(p,'initial_output/'+p.name)
`],{stdio:'inherit'});
if(pythonBundle.status!==0)process.exit(1);
const rfBundle=spawnSync('python3',['-c',`from pathlib import Path
import zipfile
with zipfile.ZipFile('public/porcupine-ml-python.zip','w',zipfile.ZIP_DEFLATED) as z:
 for name in ['make_fake_data.py','predict.py','train_export.py','fake_porcupine_log.csv']:
  z.write('backend/porcupine/'+name,name)
 z.write('PORCUPINE_ML.md','READ_ME.md')
 z.write('public/models/synthetic_evaluation.csv','synthetic_evaluation.csv')
 z.write('shared/porcupine-manifest.json','trained_model_manifest.json')
`],{stdio:'inherit'});
if(rfBundle.status!==0)process.exit(1);
const providedBundle=spawnSync('python3',['-c',`from pathlib import Path
import zipfile
with zipfile.ZipFile('public/spot-python-api.zip','w',zipfile.ZIP_DEFLATED) as z:
 for p in sorted(Path('backend/spot_porcupine').rglob('*')):
  if p.is_file() and '__pycache__' not in p.parts and p.name not in {'live_state.json'} and not p.name.endswith('.tmp'):z.write(p,str(p.relative_to('backend/spot_porcupine')))
 z.write('SPOT_PYTHON_API.md','START_HERE.md')
`],{stdio:'inherit'});
if(providedBundle.status!==0)process.exit(1);
const result=spawnSync('python',['-c',`from pathlib import Path
import zipfile
root=Path.cwd()
excluded={'node_modules','dist','.git','.wrangler','.venv','__pycache__','qa','.sites-runtime'}
with zipfile.ZipFile(root/'public/wander-to-wonder-source.zip','w',zipfile.ZIP_DEFLATED) as z:
 for p in sorted(root.rglob('*')):
  rel=p.relative_to(root)
  if not p.is_file() or any(x in excluded for x in rel.parts):continue
  if p.name.startswith('research') or p.name.startswith('qa-') or p.suffix in {'.zip','.sqlite','.pyc','.joblib','.pt'} or p.name.endswith('.rf.gz') or p.name in {'porcupine-model-data.mjs','provided-hgb-model.mjs'} or p.name in {'.env','spot-device.json'}:continue
  if rel.parts[0]=='public' and p.suffix=='.md':continue
  z.write(p,'wander-to-wonder/'+str(rel))
print('Source archive prepared')`],{stdio:'inherit'});
if(result.status!==0)process.exit(result.status||1);
