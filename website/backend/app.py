"""Optional Python AI service. Run from repo root: uvicorn backend.app:app --port 8000."""
import json, os, sqlite3, math
from pathlib import Path
from datetime import datetime, timezone, timedelta
from contextlib import asynccontextmanager, closing
from zoneinfo import ZoneInfo
from fastapi import FastAPI, Header, HTTPException, Query
from pydantic import BaseModel, Field

ROOT=Path(__file__).resolve().parents[1]
CONTRACT=json.loads((ROOT/'shared/contracts.json').read_text())
CATALOG=json.loads((ROOT/'shared/catalog.json').read_text())
DB_PATH=os.environ.get('VISIBILITY_DB',str(ROOT/'backend/visibility.sqlite'))
MODEL_DIR=Path(os.environ.get('MODEL_DIR',str(ROOT/'backend/models')))
model=None; manifest={}
def utcnow():return datetime.now(timezone.utc)
def db():
    c=sqlite3.connect(DB_PATH);c.row_factory=sqlite3.Row;return c
def initialize():
    with closing(db()) as c:
        c.executescript('CREATE TABLE IF NOT EXISTS observations (id INTEGER PRIMARY KEY, animal_id TEXT NOT NULL, visibility TEXT NOT NULL, observed_at TEXT NOT NULL, data_source TEXT NOT NULL, confidence REAL); CREATE INDEX IF NOT EXISTS observations_animal_time ON observations(animal_id,observed_at);')
        c.commit()
def load_model():
    global model,manifest
    if not (MODEL_DIR/'manifest.json').exists():return
    metadata=json.loads((MODEL_DIR/'manifest.json').read_text())
    if metadata.get('validated') is not True or metadata.get('features')!=CONTRACT['prediction_features'] or not metadata.get('version') or not metadata.get('metrics'):
        return
    import joblib
    candidate=joblib.load(MODEL_DIR/'visibility.joblib')
    if not hasattr(candidate,'predict_proba') or metadata.get('visible_class') not in list(candidate.classes_):return
    model=candidate;manifest=metadata
@asynccontextmanager
async def lifespan(app):
    initialize();load_model();yield
app=FastAPI(title='Wander to Wonder AI API',version=CONTRACT['schema_version'],lifespan=lifespan)

class Observation(BaseModel):
    animal_id:str
    visibility:str
    confidence:float|None=Field(None,ge=0,le=1)
    observed_at:datetime|None=None
@app.post('/api/demo/visibility')
def demo_visibility(o:Observation):
    with closing(db()) as c:
        old=c.execute("SELECT id FROM observations WHERE animal_id=? AND data_source='AI' LIMIT 1",(o.animal_id,)).fetchone()
        if old:raise HTTPException(409,'LIVE_STATE_PROTECTED')
    return write(o,'SIMULATED')
def authorize(authorization):
    token=os.environ.get('AI_WRITE_TOKEN')
    if not token:raise HTTPException(503,'AI_WRITE_TOKEN_NOT_CONFIGURED')
    if authorization!=f'Bearer {token}':raise HTTPException(401,'UNAUTHORIZED')
def validate(o):
    if o.animal_id not in CONTRACT['animal_ids'] or o.visibility not in CONTRACT['visibility']:raise HTTPException(400,'INVALID_OBSERVATION')
    stamp=o.observed_at or utcnow()
    if stamp.tzinfo is None:raise HTTPException(400,'TIMEZONE_REQUIRED')
    stamp=stamp.astimezone(timezone.utc)
    age=(utcnow()-stamp).total_seconds()
    if age < -30 or age>300:raise HTTPException(400,'INVALID_OBSERVED_AT')
    return stamp.isoformat()
def write(o,source):
    stamp=validate(o)
    with closing(db()) as c:
        # IMMEDIATE protects the monotonic observation check against concurrent writers.
        c.execute('BEGIN IMMEDIATE')
        old=c.execute('SELECT observed_at FROM observations WHERE animal_id=? AND data_source=? ORDER BY observed_at DESC LIMIT 1',(o.animal_id,source)).fetchone()
        if old and old['observed_at']>=stamp:raise HTTPException(409,'OUT_OF_ORDER_OBSERVATION')
        c.execute('INSERT INTO observations(animal_id,visibility,observed_at,data_source,confidence) VALUES(?,?,?,?,?)',(o.animal_id,o.visibility,stamp,source,o.confidence));c.commit()
    return {'ok':True,'animal_id':o.animal_id,'visibility':o.visibility,'data_source':source,'last_updated':stamp}
@app.post('/api/visibility')
def visibility(o:Observation,authorization:str|None=Header(None)):
    authorize(authorization);return write(o,'AI')
@app.get('/api/health')
def health():return {'ok':True,'prediction_model':'CONNECTED' if model else 'NOT_CONNECTED','schema_version':CONTRACT['schema_version']}
@app.get('/api/animals')
def animals():
    result=[]
    with closing(db()) as c:
        for a in CATALOG:
            record=dict(a)
            if a['core']:
                row=c.execute("SELECT * FROM observations WHERE animal_id=? ORDER BY CASE WHEN data_source='AI' THEN 0 ELSE 1 END, observed_at DESC LIMIT 1",(a['animal_id'],)).fetchone()
                if row:
                    record.update({k:row[k] for k in ['visibility','observed_at','data_source','confidence']});record['last_updated']=row['observed_at'];record['stale']=row['data_source']=='AI' and (utcnow()-datetime.fromisoformat(row['observed_at'])).total_seconds()>CONTRACT['stale_seconds']
                    if record['stale']:record['visibility']='UNKNOWN'
            result.append(record)
    return {'schema_version':CONTRACT['schema_version'],'mode':'MIXED' if any(x['data_source']=='AI' for x in result) else 'DEMO','animals':result}
def features(animal_id,eta):
    end=utcnow();start=end-timedelta(minutes=10)
    with closing(db()) as c:
        rows=c.execute("SELECT * FROM observations WHERE animal_id=? AND data_source='AI' AND observed_at>=? ORDER BY observed_at",(animal_id,(start-timedelta(seconds=15)).isoformat())).fetchall()
    if len(rows)<20:return None
    times=[datetime.fromisoformat(r['observed_at']) for r in rows]
    if times[0]>start+timedelta(seconds=15) or (end-times[-1]).total_seconds()>15 or any((b-a).total_seconds()>15 for a,b in zip(times,times[1:])) or any(r['visibility']=='UNKNOWN' for r in rows):return None
    values=[int(r['visibility']=='VISIBLE') for r in rows]
    recent=[v for t,v in zip(times,values) if t>=end-timedelta(minutes=5)]
    changes=[i for i in range(1,len(values)) if values[i]!=values[i-1]]
    duration=(end-times[changes[-1] if changes else 0]).total_seconds()/60
    return dict(zip(CONTRACT['prediction_features'],[animal_id,values[-1],sum(recent)/len(recent),sum(values)/len(values),duration,len(changes),end.astimezone(ZoneInfo('Asia/Seoul')).hour,eta]))
@app.get('/api/predict')
def predict(animal_id:str,eta_minutes:float=Query(ge=0,le=120),authorization:str|None=Header(None)):
    if os.environ.get('PREDICTION_API_TOKEN') and authorization!=f"Bearer {os.environ['PREDICTION_API_TOKEN']}":raise HTTPException(401,'UNAUTHORIZED')
    if animal_id not in CONTRACT['animal_ids']:raise HTTPException(400,'INVALID_ANIMAL_ID')
    response={'animal_id':animal_id,'eta_minutes':eta_minutes,'probability':None,'prediction_status':'MODEL_NOT_CONNECTED','data_source':'NOT_CONNECTED','model_version':None,'predicted_at':utcnow().isoformat()}
    if model is None:return response
    if not manifest.get('eta_min',0)<=eta_minutes<=manifest.get('eta_max',15):return {**response,'prediction_status':'INSUFFICIENT_DATA'}
    data=features(animal_id,eta_minutes)
    if data is None:return {**response,'prediction_status':'INSUFFICIENT_DATA'}
    import pandas as pd
    try:
        index=list(model.classes_).index(manifest['visible_class'])
        probability=float(model.predict_proba(pd.DataFrame([data],columns=CONTRACT['prediction_features']))[0][index])
        if not math.isfinite(probability) or not 0<=probability<=1:raise ValueError('INVALID_PROBABILITY')
        return {**response,'probability':probability,'prediction_status':'VALIDATED_MODEL','data_source':'AI','model_version':manifest['version']}
    except Exception:return {**response,'prediction_status':'DATA_UNAVAILABLE'}
