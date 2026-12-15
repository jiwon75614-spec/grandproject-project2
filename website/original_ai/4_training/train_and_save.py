"""
예측 모델을 한 번 학습해서 파일로 저장
  python train_and_save.py   →  porcupine_model.joblib 생성
진짜 관찰 기록이 생기면 fake_porcupine_log.csv를 같은 형식의 실제 기록으로 바꾸고 다시 실행하면 됨.
"""
import joblib
import pandas as pd
import sklearn
import predict as P

df = P.prepare(pd.read_csv("fake_porcupine_log.csv"))
model = P.train(P.make_pairs(df, 0), P.BASE + P.HABIT)    # 전체 데이터로 학습
joblib.dump({"model": model, "sklearn_version": sklearn.__version__,
             "feed_time": P.FEED_TIME}, "porcupine_model.joblib")
print("저장 완료: porcupine_model.joblib (scikit-learn", sklearn.__version__, ")")
