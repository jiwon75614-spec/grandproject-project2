"""HTTP/transport adapter. Supplied 1_web decision files remain byte-for-byte unchanged."""
import os
os.environ.setdefault('OMP_NUM_THREADS','1')
os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
os.environ.setdefault('LOKY_MAX_CPU_COUNT','4')
import datetime as dt
import importlib
import json
from pathlib import Path
import sys
import threading
from zoneinfo import ZoneInfo

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'1_web'))
SERVICE=importlib.import_module('porcupine_service')
LOCK=threading.RLock()
KST=ZoneInfo('Asia/Seoul')
WEATHERS={'맑음','흐림','비'}
ZONES={'굴입구','벽쪽모래','덤불더미','타이어은신처','관람창앞'}


def number(value,lo,hi):
    if isinstance(value,bool) or not isinstance(value,(int,float)) or not lo<=value<=hi:raise ValueError('INVALID_NUMBER')
    return value


def validate_request(body):
    if not isinstance(body,dict):raise ValueError('INVALID_REQUEST')
    walk=number(body.get('walk_min'),0,120);now=body.get('now_weather');forecast=body.get('forecast')
    if not isinstance(now,dict) or not isinstance(forecast,dict) or now.get('weather') not in WEATHERS or forecast.get('weather') not in WEATHERS:raise ValueError('INVALID_WEATHER')
    now={'weather':now['weather'],'temp':number(now.get('temp'),-60,65),'humidity':number(now.get('humidity'),0,100),'light':number(now.get('light'),0,200000)}
    forecast={'weather':forecast['weather'],'temp':number(forecast.get('temp'),-60,65)}
    sunset=body.get('sunset')
    try:
        h,m=map(int,sunset.split(':'));assert 0<=h<24 and 0<=m<60 and len(sunset)==5
    except (AttributeError,ValueError,AssertionError):raise ValueError('INVALID_SUNSET') from None
    return {'walk_min':walk,'now_weather':now,'forecast':forecast,'sunset':sunset,'crowd':number(body.get('crowd',.3),0,1)}


def status(body,scenario=False):
    args=validate_request(body);now=dt.datetime.now(KST).replace(tzinfo=None)
    if scenario:
        value=body.get('scenario_now')
        try:
            parsed=dt.datetime.fromisoformat(value)
            now=parsed.astimezone(KST).replace(tzinfo=None) if parsed.tzinfo else parsed
            if abs((now-dt.datetime.now(KST).replace(tzinfo=None)).days)>366:raise ValueError()
        except (TypeError,ValueError):raise ValueError('INVALID_SCENARIO_TIME') from None
    with LOCK:
        old_path=SERVICE.LIVE_STATE_PATH
        if scenario:SERVICE.LIVE_STATE_PATH=str(ROOT/'.scenario-no-camera.json')
        try:return SERVICE.get_porcupine_status(**args,now=now)
        finally:SERVICE.LIVE_STATE_PATH=old_path


def warm_up():
    # The original function loads the supplied fitted model once, without training.
    return status({'walk_min':12,'now_weather':{'weather':'흐림','temp':9,'humidity':60,'light':15000},'forecast':{'weather':'흐림','temp':9},'sunset':'17:17','crowd':.3,'scenario_now':dt.datetime.now(KST).replace(hour=13,minute=45,second=0,microsecond=0).isoformat()},scenario=True)


def save_live_state(body):
    if not isinstance(body,dict) or not isinstance(body.get('visible'),bool):raise ValueError('INVALID_LIVE_STATE')
    try:
        stamp=dt.datetime.fromisoformat(body['updated']);stamp=stamp.astimezone(KST).replace(tzinfo=None) if stamp.tzinfo else stamp
    except (KeyError,TypeError,ValueError):raise ValueError('INVALID_UPDATED') from None
    if (stamp-dt.datetime.now(KST).replace(tzinfo=None)).total_seconds()>30:raise ValueError('FUTURE_FRAME')
    state=body.get('state',{})
    for key in ['zone_A','zone_B','prev_zone_A']:
        if state.get(key) not in ZONES:raise ValueError('INVALID_ZONE')
    if not isinstance(state.get('dwell_A'),int) or isinstance(state['dwell_A'],bool) or not 0<=state['dwell_A']<=10080:raise ValueError('INVALID_DWELL')
    number(state.get('recent_visible_ratio'),0,1)
    animals=body.get('animals')
    if not isinstance(animals,list) or len(animals)!=2 or not all(isinstance(a,dict) and isinstance(a.get('visible'),bool) for a in animals):raise ValueError('INVALID_TRACKS')
    if body['visible']!=any(a['visible'] for a in animals):raise ValueError('INCONSISTENT_VISIBLE')
    body={**body,'updated':stamp.isoformat()}
    path=Path(SERVICE.LIVE_STATE_PATH);path.parent.mkdir(parents=True,exist_ok=True)
    with LOCK:
        temp=path.with_name(path.name+'.tmp');temp.write_text(json.dumps(body,ensure_ascii=False),encoding='utf-8');os.replace(temp,path)
    return {'ok':True,'updated':body['updated']}
