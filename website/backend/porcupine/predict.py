"""Future visibility learned from behaviour logs, without live location or dwell inputs."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier

WEATHERS=['맑음','흐림','비']
HORIZONS=[5,10,15,20,30]
FORECAST_TEMP_ERR=1.5
FORECAST_WEATHER_ERR=.15


def prepare(df):
    required=['day','time','minute_of_day','weather','temp','humidity','light','visible']
    if not set(required).issubset(df.columns) or df[required].isna().any().any():raise ValueError('행동 로그의 필수 값이 없습니다.')
    result=df.copy().sort_values(['day','minute_of_day']).reset_index(drop=True)
    if result.duplicated(['day','minute_of_day']).any():raise ValueError('날짜·시각 중복 기록입니다.')
    if not result.visible.isin([0,1]).all() or not result.weather.isin(WEATHERS).all():raise ValueError('가시성·날씨 값을 확인하세요.')
    result['w_id']=result.weather.map({w:i for i,w in enumerate(WEATHERS)})
    return result


def make_pairs(df,seed=0):
    rng=np.random.default_rng(seed);rows=[]
    for _,g in df.groupby('day'):
        g=g.reset_index(drop=True);index=pd.Index(g.minute_of_day)
        for n in HORIZONS:
            future=index.get_indexer(g.minute_of_day.values+n);valid=future>=0
            now=g.loc[valid].reset_index(drop=True);later=g.iloc[future[valid]].reset_index(drop=True)
            if not len(now):continue
            fc_w=later.w_id.values.copy();wrong=rng.random(len(fc_w))<FORECAST_WEATHER_ERR
            fc_w[wrong]=rng.integers(0,3,wrong.sum())
            rows.append(pd.DataFrame({'hour':now.minute_of_day.values/60,'w_now':now.w_id.values,
                'temp_now':now.temp.values,'humid_now':now.humidity.values,'light_now':now.light.values,
                'w_arrive':fc_w,'temp_arrive':later.temp.values+rng.normal(0,FORECAST_TEMP_ERR,len(later)),
                'n':n,'target':later.visible.values}))
    if not rows:raise ValueError('미래 시점 쌍이 없습니다.')
    return pd.concat(rows,ignore_index=True)


def onehot(s,k,prefix):return pd.get_dummies(s.astype(pd.CategoricalDtype(range(k))),prefix=prefix).astype(int)


def features(p,use_weather=True):
    parts=[p[['hour','n']]]
    if use_weather:parts += [onehot(p.w_now,3,'wnow'),onehot(p.w_arrive,3,'warr'),p[['temp_now','humid_now','light_now','temp_arrive']]]
    return pd.concat([part.reset_index(drop=True) for part in parts],axis=1)


def train(p,use_weather=True):
    model=RandomForestClassifier(n_estimators=200,min_samples_leaf=40,max_depth=16,max_features=None,n_jobs=-1,random_state=0)
    model.fit(features(p,use_weather),p.target);return model


def visible_probabilities(model,p,use_weather=True):
    probability=model.predict_proba(features(p,use_weather));classes=list(model.classes_)
    return probability[:,classes.index(1)] if 1 in classes else np.zeros(len(p))


def evaluate(test_p,models):
    rows=[]
    for horizon in HORIZONS+['비 관련 상황만']:
        mask=test_p.n==horizon if isinstance(horizon,int) else (test_p.w_now==2)|(test_p.w_arrive==2)
        subset=test_p[mask]
        if not len(subset):continue
        row={'N분 뒤':horizon,'시험쌍':len(subset)}
        for name,(model,use_weather) in models.items():
            probability=visible_probabilities(model,subset,use_weather)
            row[name+'_보임정확도']=float(((probability>.5)==subset.target.values).mean())
            row[name+'_Brier']=float(np.mean((probability-subset.target.values)**2))
        rows.append(row)
    return pd.DataFrame(rows).round(4)


def predict_for_web(model,time_str,now,forecast,walk_min):
    h,m=map(int,time_str.split(':'));n=min(HORIZONS,key=lambda value:abs(value-walk_min))
    p=pd.DataFrame([{'hour':h+m/60,'n':n,'w_now':WEATHERS.index(now['weather']),'temp_now':now['temp'],
         'humid_now':now['humidity'],'light_now':now['light'],'w_arrive':WEATHERS.index(forecast['weather']),'temp_arrive':forecast['temp']}])
    return {'animal':'아프리카 포큐파인','arrive_in_min':walk_min,'now_weather':now['weather'],
            'forecast_weather':forecast['weather'],'visible_prob':round(float(visible_probabilities(model,p)[0]),2),
            'requires_current_location':False}


if __name__=='__main__':
    df=prepare(pd.read_csv(Path(__file__).with_name('fake_porcupine_log.csv')))
    training,testing=make_pairs(df[df.day<48],0),make_pairs(df[df.day>=48],1)
    models={'시간기준':(train(training,False),False),'환경포함':(train(training,True),True)}
    print('합성 행동 로그 시험 결과 (실제 동물원 성능 아님):');print(evaluate(testing,models).to_string(index=False))
    print(json.dumps(predict_for_web(models['환경포함'][0],'14:00',{'weather':'흐림','temp':14,'humidity':65,'light':15000},{'weather':'비','temp':11},15),ensure_ascii=False,indent=2))
