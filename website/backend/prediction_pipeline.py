#!/usr/bin/env python3
"""Generate and analyse an explicitly hypothetical zoo outlook model; Python 3.9+, no packages."""
import argparse
import copy
import csv
import getpass
import hashlib
import itertools
import json
import math
import os
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, HTTPRedirectHandler, build_opener

DEFAULT_URL = 'https://wander-to-wonder-seoul.gladswift1024.chatgpt.site'
DEFAULT_RULES = {
    'version':'rules-1.0', 'timezone':'Asia/Seoul', 'viewing_hours':{'open':10,'close':17},
    'persistence':{'high_until_minutes':10,'medium_until_minutes':30},
    'winter_months':[11,12,1,2,3],
    'species':{'african_porcupine':{'outdoor_min_c':0,'scope':'OUTDOOR'},
               'japanese_macaque':{'outdoor_min_c':None,'scope':'OUTDOOR'},
               'rock_hyrax':{'outdoor_min_c':None,'scope':'INDOOR'}},
    'humidity_weight':0,
    'official_source':'https://www.sisul.or.kr/open_content/childrenpark/guidance/animal/guide.jsp',
    'assumptions':[]
}
DEFAULT_RULES['assumptions'] = [
    '현재 상태가 짧은 시간 유지된다는 미검증 가설입니다.',
    '10분·30분은 학습으로 얻은 계수가 아닙니다.',
    '현재 지역 날씨가 유지된다고 가정하며 미래 기상예보가 아닙니다.',
    '습도는 기록하지만 검증된 가중치가 없어 등급 계산에는 사용하지 않습니다.',
    '실내 동물사 온습도를 지역 관측값으로 대체하지 않습니다.'
]
ANIMALS = {'african_porcupine':'아프리카포큐파인','japanese_macaque':'일본원숭이','rock_hyrax':'바위너구리'}
DIMENSIONS = [list(ANIMALS), ['VISIBLE','HIDDEN','UNKNOWN'], ['SHORT','MEDIUM','LONG'],
              ['OPEN','CLOSED_HOURS','CLOSED_NOTICE'], ['WINTER','OTHER'], ['COLD','NON_COLD','UNKNOWN']]
LABELS = {'HIGH':'높음','MEDIUM':'보통','LOW':'낮음','UNKNOWN':'판단 정보 부족','CLOSED':'관람시간 외'}
REASONS = {
    'HOURS':'예상 도착 시각이 동물원 기본 관람시간(10:00–17:00)을 벗어납니다.',
    'NOTICE':'현재 전달된 관람 중단 상태를 우선 적용했습니다.',
    'COLD':'지역 기온이 겨울철 아프리카포큐파인 야외 관람 기준(0°C 이상)보다 낮습니다.',
    'LONG':'도착까지의 시간이 상태 유지 가설의 최대 범위를 넘어 판단을 보류했습니다.',
    'VISIBLE':'현재 입력된 상태가 ‘보임’입니다.',
    'SHORT':'도착까지의 시간이 짧아 현재 상태가 유지된다는 가설을 적용했습니다.',
    'MEDIUM':'도착까지 시간이 더 남아 상태 변화 가능성을 더 크게 봤습니다.',
    'HIDDEN':'현재 ‘안 보임’ 상태여서 도착 후에도 바로 관찰하기 어려울 수 있습니다.',
    'UNKNOWN':'최근 보임·안 보임 상태가 없어 판단을 보류했습니다.'
}


def clean_numbers(value):
    if isinstance(value, dict):
        return {k:clean_numbers(v) for k,v in value.items()}
    if isinstance(value, list):
        return [clean_numbers(v) for v in value]
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


def digest(payload):
    return hashlib.sha256(json.dumps(clean_numbers(payload),ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()


def decision(animal, state, horizon, access, season, thermal):
    if access == 'CLOSED_HOURS': return ['CLOSED',['HOURS']]
    if access == 'CLOSED_NOTICE': return ['CLOSED',['NOTICE']]
    if animal == 'african_porcupine' and season == 'WINTER' and thermal == 'COLD': return ['LOW',['COLD']]
    if horizon == 'LONG': return ['UNKNOWN',['LONG']]
    if state == 'VISIBLE': return ['HIGH' if horizon == 'SHORT' else 'MEDIUM',['VISIBLE',horizon]]
    if state == 'HIDDEN': return ['LOW',['HIDDEN']]
    return ['UNKNOWN',['UNKNOWN']]


def build_model(rules, created_at=None):
    rules = clean_numbers(copy.deepcopy(rules))
    short,medium=rules['persistence']['high_until_minutes'],rules['persistence']['medium_until_minutes']
    if not all(isinstance(v,int) and not isinstance(v,bool) for v in (short,medium)) or not 0 < short < medium <= 120:
        raise ValueError('시간 기준은 0 < 짧은 시간 < 최대 시간 <= 120분으로 지정하세요.')
    if rules['species'] != DEFAULT_RULES['species'] or rules['humidity_weight'] != 0 or rules['viewing_hours'] != DEFAULT_RULES['viewing_hours'] or rules['winter_months'] != DEFAULT_RULES['winter_months']:
        raise ValueError('현재 버전은 시간 유지 가설만 조정합니다. 종별 환경·공식 운영 기준은 변경하지 마세요.')
    tables={'|'.join(values):decision(*values) for values in itertools.product(*DIMENSIONS)}
    model={'schema_version':1,'generator':'prediction_pipeline.py','generator_language':'Python',
           'model_kind':'RULE_BASED_HYPOTHESIS','created_at':created_at or datetime.now(timezone.utc).isoformat(),
           'rules':rules,'labels':LABELS,'reason_text':REASONS,'table':tables,
           'training_observations':0,'empirical_accuracy':None,
           'limitations':['실제 관측 데이터로 학습하거나 정확도를 검증하지 않았습니다.',
                          '조건 격자는 실제 관측 자료가 아닌 가정 시나리오입니다.',
                          'Python으로 실행했다는 사실 자체가 예측의 타당성을 보장하지 않습니다.']}
    model['model_id']=digest(model)
    return model


def lookup(model, animal, state, eta, temperature, humidity=60, winter=True, access='OPEN'):
    short=model['rules']['persistence']['high_until_minutes'];medium=model['rules']['persistence']['medium_until_minutes']
    horizon='SHORT' if eta<=short else 'MEDIUM' if eta<=medium else 'LONG'
    thermal='UNKNOWN' if temperature is None else 'COLD' if temperature<0 else 'NON_COLD'
    # Humidity remains an input column; no empirical coefficient is available.
    return model['table']['|'.join([animal,state,horizon,access,'WINTER' if winter else 'OTHER',thermal])]


def analyse(model):
    rules=model['rules'];rows=[];current_levels={}
    variants=[('current',rules['persistence']['high_until_minutes'],rules['persistence']['medium_until_minutes']),('shorter',5,15),('longer',15,45)]
    for variant,short,medium in variants:
        alternate=copy.deepcopy(rules);alternate['persistence']={'high_until_minutes':short,'medium_until_minutes':medium}
        active=build_model(alternate,model['created_at'])
        for animal,state,eta,temp,humidity in itertools.product(ANIMALS,['VISIBLE','HIDDEN','UNKNOWN'],[0,5,10,15,20,30,40,60,120],[-2,0,15],[30,60,90]):
            level,codes=lookup(active,animal,state,eta,temp,humidity)
            key=(animal,state,eta,temp,humidity)
            if variant=='current':current_levels[key]=level
            rows.append({'data_kind':'HYPOTHETICAL_SCENARIO','variant':variant,'animal_id':animal,'animal_name':ANIMALS[animal],
                         'visibility':state,'eta_minutes':eta,'temperature_c':temp,'humidity_pct':humidity,
                         'short_threshold_minutes':short,'medium_threshold_minutes':medium,'season':'WINTER','access':'OPEN',
                         'level':level,'label':LABELS[level],'reason_codes':'|'.join(codes),'humidity_used':False,
                         'changed_vs_current':level!=current_levels[key],'model_id':model['model_id']})
    changed={v:sum(r['changed_vs_current'] for r in rows if r['variant']==v) for v,_,_ in variants}
    counts={v:dict(Counter(r['level'] for r in rows if r['variant']==v)) for v,_,_ in variants}
    summary={'generator_language':'Python','model_id':model['model_id'],'created_at':model['created_at'],
             'data_kind':'HYPOTHETICAL_SCENARIO','scenario_rows':len(rows),'rows_per_variant':len(current_levels),
             'threshold_variants':[{'name':v,'short_minutes':s,'medium_minutes':m,'changed_rows':changed[v],'counts':counts[v]} for v,s,m in variants],
             'training_observations':0,'empirical_accuracy':None,'humidity_used':False,
             'note':''}
    summary['note']='변경 건수는 가정 조건에서 기준을 바꿨을 때 결과가 달라진 수이며 실제 정확도가 아닙니다.'
    return rows,summary


def write_outputs(model, output):
    output=Path(output);output.mkdir(parents=True,exist_ok=True)
    rows,summary=analyse(model)
    (output/'prediction_model.json').write_text(json.dumps(model,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (output/'analysis_summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    with (output/'scenario_analysis.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    report=['# Python 관찰 전망 조건 분석','',f"계산 시각: {model['created_at']}",f"결과 ID: {model['model_id']}",'',
            f"가정 시나리오 {summary['scenario_rows']}행을 Python 표준 라이브러리로 계산했습니다. 실제 동물을 관측한 행은 0개이며, 학습 모델·정확도는 없습니다.",'',
            '## 기준을 바꿨을 때의 변화','', '| 기준 | 짧은 시간 | 최대 시간 | 현재 기준과 결과가 다른 조건 수 |','|---|---:|---:|---:|']
    for variant in summary['threshold_variants']:
        report.append(f"| {variant['name']} | {variant['short_minutes']}분 | {variant['medium_minutes']}분 | {variant['changed_rows']} / {summary['rows_per_variant']} |")
    report+=['','비교 조건: 동물 3종 × 상태 3개 × 이동 시간 9개 × 기온 3개 × 습도 3개. 겨울철·관람시간 안이라는 조건으로 비교합니다. 기준 3세트를 계산하며, 이 빈도는 실제 가시율이 아닙니다.','',
             '## 해석','', '아프리카포큐파인의 겨울철 0°C 야외 관람 기준과 10:00–17:00 관람시간은 공식 운영 자료에 근거합니다. 현재 보임 상태가 얼마나 유지되는지는 관측 이력이 없어 시간 경계를 가정했습니다. 위 표는 그 경계를 바꿀 때 얼마나 많은 조건의 등급이 바뀌는지 보여 줍니다.',
             '습도를 30·60·90%로 바꿔도 등급은 변하지 않습니다. 검증된 영향 계수가 없어 기록만 합니다. 일본원숭이에 임의의 기온 계수를 주지 않으며, 바위너구리의 실내 기온을 지역 기상으로 대체하지 않습니다.','',
             '## 사이트 반영','', '사이트는 Python이 내보낸 prediction_model.json의 계산 결과 표를 읽습니다. 웹에서 조건을 바꾸는 것은 표의 해당 행을 찾는 동작입니다. Python 소스나 학습 데이터를 바꾸는 동작이 아닙니다.',
             'Python에서 --short-minutes와 --medium-minutes를 바꾸어 실행하고 결과를 전송하면 전체 접속 화면이 새 결과 표를 사용합니다.','',
             '공식 출처: '+model['rules']['official_source'],'','## 한계','']+['- '+line for line in model['limitations']]
    (output/'analysis_report.md').write_text('\n'.join(report)+'\n',encoding='utf-8')
    return summary


class SameOriginRedirect(HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        old,new=urlparse(req.full_url),urlparse(newurl)
        if (old.scheme,old.netloc)!=(new.scheme,new.netloc):raise ValueError('다른 사이트로 인증 키를 보내지 않습니다.')
        return super().redirect_request(req,fp,code,msg,headers,newurl)


def publish(model,base_url,secret):
    base_url=base_url.rstrip('/');u=urlparse(base_url)
    if (u.scheme!='https' and not (u.scheme=='http' and u.hostname in ('localhost','127.0.0.1'))) or u.path or u.query or u.fragment or u.username or u.password:
        raise ValueError('사이트의 HTTPS origin만 사용하세요.')
    credentials=json.loads(secret) if secret.startswith('{') else {'token':secret,'site_access_token':os.environ.get('WANDER_SITE_ACCESS_TOKEN')}
    if credentials.get('site_url') and credentials['site_url'].rstrip('/')!=base_url:raise ValueError('연결 키와 사이트 주소가 다릅니다.')
    token=credentials.get('token');site_token=credentials.get('site_access_token')
    if not isinstance(token,str) or not token or '\n' in token or '\r' in token:raise ValueError('올바른 연결 키를 입력하세요.')
    headers={'Content-Type':'application/json','Authorization':'Bearer '+token,'Accept':'application/json'}
    if site_token:headers['OAI-Sites-Authorization']='Bearer '+site_token
    req=Request(base_url+'/api/prediction/model',data=json.dumps(model,ensure_ascii=False).encode(),headers=headers,method='POST')
    opener=build_opener(SameOriginRedirect())
    try:
        with opener.open(req,timeout=25) as response:result=json.load(response)
        if result.get('model_id')!=model['model_id']:raise ValueError('서버의 결과 ID가 다릅니다.')
        read=Request(base_url+'/api/prediction/model',headers={k:v for k,v in headers.items() if k!='Authorization'})
        with opener.open(read,timeout=25) as response:saved=json.load(response)
        if saved.get('model_id')!=model['model_id']:raise ValueError('서버 재조회 결과 ID가 다릅니다.')
        return result
    except HTTPError as error:
        raise ValueError('전송 실패 HTTP %s. 사이트 연결 화면에서 소유자 전송 키를 다시 복사하세요.' % error.code) from None
    except (URLError,TimeoutError):raise ValueError('사이트에 연결하지 못했습니다. 인터넷 연결을 확인하세요.') from None


def main(argv=None):
    p=argparse.ArgumentParser(description='가정 조건 분석 → Python 결과 파일 생성 → 선택적으로 공유 사이트 반영')
    p.add_argument('--rules',type=Path);p.add_argument('--out',type=Path,default=Path('prediction_output'))
    p.add_argument('--short-minutes',type=int);p.add_argument('--medium-minutes',type=int)
    p.add_argument('--publish',action='store_true');p.add_argument('--url',default=os.environ.get('WANDER_SITE_URL',DEFAULT_URL))
    args=p.parse_args(argv);rules=json.loads(args.rules.read_text(encoding='utf-8')) if args.rules else copy.deepcopy(DEFAULT_RULES)
    for arg,key in [(args.short_minutes,'high_until_minutes'),(args.medium_minutes,'medium_until_minutes')]:
        if arg is not None:rules['persistence'][key]=arg
    model=build_model(rules);summary=write_outputs(model,args.out)
    print('Python 계산 완료: 가정 시나리오 %s행, 결과 표 %s행' % (summary['scenario_rows'],len(model['table'])),flush=True)
    print('저장 폴더: '+str(args.out.resolve()),flush=True)
    print('실제 관측 학습 없음 · 정확도 산출 없음 · 조건별 민감도 분석',flush=True)
    if args.publish:
        token=os.environ.get('WANDER_API_TOKEN') or os.environ.get('AI_WRITE_TOKEN')
        if not token:
            print('연결 키 복사: '+args.url.rstrip('/')+'/connect',flush=True)
            token=getpass.getpass('전송 키 붙여넣기 (화면에 표시되지 않음): ').strip()
        publish(model,args.url,token)
        print('서버 저장 및 재조회 일치. 접속 중인 지도에 10초 이내 반영됩니다.',flush=True)
    return model


if __name__=='__main__':
    try:main()
    except (ValueError,KeyError,TypeError,OSError) as error:
        print('오류: '+str(error));raise SystemExit(1)
    except (KeyboardInterrupt,EOFError):
        print('\n종료했습니다.');raise SystemExit(1)
