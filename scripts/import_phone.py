"""15주차: 스마트폰(phyphox) 가속도 녹화를 Daphnet 형식(64Hz, mg)으로 바꾼다.

입력: data/raw/phone/{walk,stand,freeze,demo}.csv   phyphox "Acceleration with g" 내보내기 (CSV)
      열: Time (s), Acceleration x/y/z (m/s^2), Absolute acceleration (m/s^2). 아이폰은 약 100Hz
출력: data/raw/phone/{name}_64hz.csv   열: t(초), x, y, z (mg), label (1 = 정상, 2 = 모방 동결)

변환
  - 단위: m/s² → mg (× 1000 / 9.81). Daphnet 센서도 mg라서 서 있을 때 크기가 약 1000
  - 속도: 64Hz 시각 격자에 선형 보간 (폰 샘플 간격이 일정하지 않아도 됨)
  - 앞뒤 3초 버림: 폰을 주머니에 넣고 꺼내는 움직임
  - 정답 라벨: 녹화하면서 적은 구간 시각 (아래 SEGMENTS). 건강한 사람이 동결을 흉내 낸 것이라
    실제 환자 동결과는 떨림 세기·주파수가 다르다. 성능 검증이 아니라 파이프라인 시연용

실행: .venv\\Scripts\\python.exe scripts\\import_phone.py
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PHONE = ROOT / "data" / "raw" / "phone"
FS = 64
G = 9.81
TRIM = 3.0      # 초

# 녹화 메모: (구간 시작 초, 라벨, 설명). 다음 구간 시작 전까지 같은 라벨
SEGMENTS = {
    "walk":   [(0, 1, "평소처럼 걷기 1분, 방향 전환 2번")],
    "stand":  [(0, 1, "가만히 서 있기 30초")],
    "freeze": [(0, 2, "제자리에서 발을 잘게 떨기 30초 (모방 동결)")],
    # demo 계획은 걷기 0 → 서기 20 → 떨기 30 → 걷기 45초였지만, 처음 걷기가 5초 길었다 (서기 10초, 떨기 15초는 계획대로).
    # 실제 시각은 모델과 무관한 두 근거로 정함: 폰 가속도 0.5초 표준편차(걷기 ≥1, 서기 <0.15 → 25.0초에 멈춤, 35.0초에
    # 떨림 시작)와 동시에 찍은 실험 영상(영상 시각 + 3.2초 = 데이터 시각, 움직임 상관 0.76; 50초에 다시 걷기)
    "demo":   [(0, 1, "걷기"), (25, 1, "서기"), (35, 2, "떨기 (모방 동결)"), (50, 1, "다시 걷기")],
}
DEMO_NOTE = ("demo 라벨: 계획(걷기 0, 서기 20, 떨기 30~45초)보다 처음 걷기가 5초 길었다. 실제 시각은 모델 출력이 아니라 "
             "폰 가속도의 흔들림 크기(25.0초에 멈춤, 35.0초에 떨림 시작)와 함께 찍은 실험 영상(영상 + 3.2초 = 데이터, "
             "움직임 상관 0.76, 50초에 다시 걷기)으로 정함")


def load_phone(name: str) -> pd.DataFrame:
    """phyphox CSV → 64Hz, mg, 라벨 붙은 표."""
    raw = pd.read_csv(PHONE / f"{name}.csv")
    t = raw.iloc[:, 0].to_numpy(dtype=float)
    xyz = raw.iloc[:, 1:4].to_numpy(dtype=float) * 1000 / G
    grid = np.arange(t[0], t[-1], 1 / FS)
    out = pd.DataFrame({"t": np.round(grid - grid[0], 4)})
    for i, axis in enumerate("xyz"):
        out[axis] = np.interp(grid, t, xyz[:, i])
    label = np.ones(len(out), dtype=int)
    for start, y, _ in SEGMENTS[name]:
        label[out["t"].to_numpy() >= start] = y
    out["label"] = label
    # 앞뒤 TRIM초: 폰을 주머니에 넣고 빼는 움직임이라 버린다. 시각(t)은 녹화 기준 그대로 둔다(라벨 메모와 맞게)
    keep = (out["t"] >= TRIM) & (out["t"] <= out["t"].iloc[-1] - TRIM)
    return out[keep].reset_index(drop=True)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    for name in SEGMENTS:
        df = load_phone(name)
        df.to_csv(PHONE / f"{name}_64hz.csv", index=False, float_format="%.2f")
        mag = np.linalg.norm(df[["x", "y", "z"]].to_numpy(), axis=1)
        print(f"{name:6s} {df['t'].iloc[-1]:5.1f}초, {len(df)}샘플, |a| 중앙값 {np.median(mag):.0f}mg, "
              f"동결 라벨 {(df['label'] == 2).mean():.0%}")


if __name__ == "__main__":
    main()
