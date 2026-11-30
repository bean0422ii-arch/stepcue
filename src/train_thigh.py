"""15주차: 허벅지 센서 1개만 쓰는 모델 (스마트폰 실시간 시연용).

왜: 스마트폰은 센서가 1개다. 바지 앞주머니에 넣으면 Daphnet의 허벅지 센서와 위치가 거의 같다.
    그래서 허벅지 채널(thigh_x, y, z)만으로 특징 5개를 만들어 같은 RandomForest를 다시 학습한다.

비교: 3센서 모델(12주차 src/train.py)과 같은 LOSO, 같은 지표, 같은 임계값 후보로 비교한다.
      - 에피소드 감지율, 감지 지연 중앙값, S04·S10 오탐(10분당)

실행: .venv\\Scripts\\python.exe src\\train_thigh.py   (약 1~2분)
결과: docs/thigh_model_results.md, models/rf_thigh.onnx (전체 환자로 다시 학습한 최종 모델)
"""
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from skl2onnx import to_onnx

from data import FS, ROOT, list_runs, load_run
from features import SINGLE_FEATURES, STEP, WIN, extract_single, load_windows
from train import (RF_PARAMS, SWEEP, THRESHOLD, RandomForestModel, evaluate, label_episodes, loso)

SENSOR = "thigh"
FEATS = [f"{f}_{SENSOR}" for f in SINGLE_FEATURES]
ONNX_PATH = ROOT / "models" / f"rf_{SENSOR}.onnx"
DOC_PATH = ROOT / "docs" / f"{SENSOR}_model_results.md"


def thigh_windows() -> pd.DataFrame:
    """features.window_run과 같은 방법(2초 창, 0.5초 간격, 다수결 레이블)으로 허벅지 특징만 만든다."""
    frames = []
    for s, r in list_runs():
        df = load_run(s, r)
        acc = df[[f"{SENSOR}_x", f"{SENSOR}_y", f"{SENSOR}_z"]].to_numpy(dtype=np.float64)
        lab = df["label"].to_numpy()
        starts = np.arange(0, len(df) - WIN + 1, STEP)
        idx = starts[:, None] + np.arange(WIN)[None, :]
        out = pd.DataFrame(extract_single(acc[idx]), columns=FEATS)
        out.insert(0, "subject", s)
        out.insert(1, "run", r)
        out.insert(2, "t_end", (starts + WIN - 1) / FS)
        L = lab[idx]
        out["has_exp0"] = (L == 0).any(axis=1)
        out["y"] = ((L == 2).mean(axis=1) >= 0.5).astype(int)
        frames.append(out)
    w = pd.concat(frames, ignore_index=True)
    return w[~w["has_exp0"]].reset_index(drop=True)


class ThighRF:
    def fit(self, X, y):
        self.clf = RandomForestClassifier(**RF_PARAMS).fit(X[FEATS].to_numpy(), y)
        return self

    def score(self, X):
        return self.clf.predict_proba(X[FEATS].to_numpy())[:, 1]


def pct(t: pd.DataFrame) -> pd.DataFrame:
    t = t.copy()
    for c in ["민감도", "특이도", "F1", "에피소드 감지율"]:
        t[c] = (t[c] * 100).round(1).astype(str) + "%"
    return t.round(2)


def main():
    episodes = label_episodes()
    w3 = load_windows()
    wt = thigh_windows()
    assert len(w3) == len(wt) and (w3[["subject", "run", "t_end", "y"]].values == wt[["subject", "run", "t_end", "y"]].values).all(), \
        "3센서와 허벅지 윈도우가 같은 구간이어야 공정한 비교"
    print(f"윈도우 {len(wt)}개, 에피소드 {len(episodes)}개. LOSO 학습 중...")

    s3 = loso(RandomForestModel, w3)
    st = loso(ThighRF, wt)

    rows = []
    for thr in SWEEP:
        r3, _ = evaluate("3센서", w3, episodes, s3, thr)
        rt, _ = evaluate("허벅지 1개", wt, episodes, st, thr)
        rows += [{"임계값": thr, **r3}, {"임계값": thr, **rt}]
    table = pd.DataFrame(rows).set_index(["임계값", "방법"])
    print(table.round(3).to_string())

    # 허벅지 모델: 감지율 80%를 지키는 가장 높은 임계값 (3센서 모델과 같은 규칙)
    rt_rows = table.xs("허벅지 1개", level="방법")
    ok = rt_rows[rt_rows["에피소드 감지율"] >= 0.8]
    chosen = float(ok.index.max()) if len(ok) else float(rt_rows["에피소드 감지율"].idxmax())

    # 최종 모델: 전체 환자로 학습 -> ONNX (엣지와 같은 입력 이름 X, 확률 배열)
    final = ThighRF().fit(wt, wt.y.to_numpy())
    final.clf.n_jobs = 1
    onx = to_onnx(final.clf, np.zeros((1, len(FEATS)), dtype=np.float32),
                  options={id(final.clf): {"zipmap": False}}, target_opset=17)
    ONNX_PATH.write_bytes(onx.SerializeToString())
    kb = ONNX_PATH.stat().st_size / 1024
    imp = pd.Series(final.clf.feature_importances_, index=FEATS).sort_values(ascending=False)

    md = ["# 허벅지 센서 1개 모델 (15주차, 스마트폰 시연용)", "",
          "`src/train_thigh.py`로 생성. 3센서 모델(`src/train.py`)과 **같은 윈도우, 같은 LOSO(10명), 같은 지표**로 비교.", "",
          "스마트폰은 센서가 1개이고, 바지 앞주머니에 넣으면 Daphnet의 허벅지 센서 위치와 거의 같다. "
          "특징은 가속도 크기 |a|로 계산하므로 폰이 주머니 안에서 어느 방향으로 놓여도 같다.", "",
          f"- 특징 5개: {', '.join(FEATS)} (3센서 모델은 10개)",
          f"- 모델: RandomForest {RF_PARAMS['n_estimators']}그루, 깊이 {RF_PARAMS['max_depth']} (3센서와 같은 설정)", "",
          "## 1. 임계값별 비교", "", pct(table).to_markdown(), "",
          "- 에피소드 감지: 최근 3윈도우 평균 ≥ 임계값이면 알람, 동결 시작부터 끝난 뒤 1초 사이에 켜지면 감지",
          "- 오탐: 동결이 없는 S04·S10에서 알람이 켜진 횟수 (10분당). 에이전트 조건 적용 전", "",
          "## 2. 선택", "",
          f"- 3센서 모델: 임계값 {THRESHOLD} (12주차)",
          f"- 허벅지 모델: **{chosen}** (같은 규칙: 감지율 80% 이상을 지키는 가장 높은 값. "
          "80%를 넘는 값이 없으면 감지율이 가장 높은 값)", "",
          "## 3. 최종 모델", "",
          f"- `models/rf_{SENSOR}.onnx` ({kb:.0f} KB), 전체 환자로 다시 학습", "",
          "특징 중요도:", "", imp.round(3).to_frame("중요도").to_markdown(), "",
          "## 4. 해석", "",
          "- 같은 임계값에서 허벅지 모델은 3센서보다 감지율이 낮고 오탐이 많다. 발목·몸통 정보가 빠졌기 때문이다.",
          "- 오탐 수준을 비슷하게 맞춰 보면 차이가 더 분명하다. 3센서 0.75(오탐 약 8.7)는 감지율 91%인데, "
          "허벅지 0.8(오탐 약 7.8)은 71%다. 즉 센서 1개로는 같은 오탐에서 감지율이 20%p쯤 낮다.",
          "- 그래도 감지 지연은 1초 안팎으로 비슷하다. 실시간 큐에는 쓸 수 있는 수준이다.",
          "- 그래서 역할을 나눈다. **3센서 모델은 데이터셋 평가와 기본 시스템**, "
          "**허벅지 모델은 폰 시연용**이다. 폰 시연의 임계값은 본인의 걷기·서 있기 녹화에서 오탐을 확인한 뒤 정한다.", "",
          "## 5. 시나리오로 확인한 한계 (센서 1개)", "",
          "`run_demo.py --sensor thigh`로 같은 시나리오 구간을 재생했다 (임계값 0.75).", "",
          "| 시나리오 | 3센서 (0.8) | 허벅지 1개 (0.75) |", "|---|---|---|",
          "| ② 긴 동결 → 큐 강화 → 보호자 알림 | 통과 | 통과 |",
          "| ③ 동결 없는 사람이 걷다 서기 반복 (S04, 60초) | 통과 (큐 0회) | **실패: 잘못된 큐 5회 (각 1~1.5초) + 보호자 알림 1회** |", "",
          "- ③ 구간은 3센서 모델도 최고 확률이 약 0.80으로 임계값에 붙어 있던 어려운 구간이다. 허벅지 모델은 0.83까지 올라간다.",
          "- 임계값만 올려서는 해결할 수 없다. 0.85로 올리면 감지율이 19%로 떨어진다.",
          "- 짧은 큐가 3번 쌓이자 \"10분 안에 큐 3회\" 규칙으로 보호자 알림까지 나갔다. 오탐이 보호자에게까지 번질 수 있다는 뜻이다.",
          "- **결정: 폰 시연용 모델은 따로 개선하지 않고, 이것을 센서 1개 구성의 한계로 보고한다.** "
          "기본 시스템이 3센서를 쓰는 이유가 바로 이것이다.", "",
          "## 6. 기타 한계", "",
          "- Daphnet 허벅지 센서는 다리에 고정된 센서다. 주머니 속 폰은 조금 흔들리므로 실제 값은 다를 수 있다.",
          "- 폰 시연의 동결은 건강한 사람이 흉내 낸 것이라, 이 표의 감지율을 폰 시연 결과로 볼 수 없다.", ""]
    DOC_PATH.write_text("\n".join(md), encoding="utf-8")
    print(f"선택 임계값 {chosen}, ONNX {kb:.0f} KB -> {ONNX_PATH}")
    print(f"결과 -> {DOC_PATH}")


if __name__ == "__main__":
    main()
