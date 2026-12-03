"""15주차: 폰 녹화 4개를 허벅지 모델 + 빠른 층 에이전트로 재생해 본다 (MQTT 없이, 최대 속도).

엣지 노드(EdgeNode, sensor="thigh")와 에이전트(Agent)는 실제 시스템과 같은 코드다.
먼저 scripts\\import_phone.py 로 64Hz 파일을 만들 것.

실행: .venv\\Scripts\\python.exe scripts\\check_phone.py   → docs/phone_results.md, scenarios/logs/phone_*.jsonl
"""
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from agent import Agent                      # noqa: E402
from edge_node import EdgeNode               # noqa: E402
from import_phone import DEMO_NOTE, SEGMENTS, load_phone  # noqa: E402

LOG_DIR = ROOT / "scenarios" / "logs"
DOC = ROOT / "docs" / "phone_results.md"
WANT = {"walk": "큐 0회", "stand": "큐 0회", "freeze": "큐 시작 (흉내 동결 감지)",
        "demo": "36~52초 떨기에서만 큐, 다른 구간은 0회"}


def run(name: str) -> dict:
    df = load_phone(name)
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    log = LOG_DIR / f"phone_{name}.jsonl"
    log.unlink(missing_ok=True)
    node, agent = EdgeNode(sensor="thigh"), Agent(log_path=log)
    agent.reset(source=f"phone_{name}")
    events, actions = [], []
    for row in df.itertuples(index=False):
        ev = node.on_sample({"t": float(row.t), "acc": [row.x, row.y, row.z], "label": int(row.label)})
        if ev is None:
            continue
        events.append(ev)
        actions += agent.step(ev)
    return {"df": df, "events": events, "actions": actions, "thr": events[0]["threshold"]}


def seg_stats(r: dict, name: str) -> list[str]:
    """구간마다 평균 확률 최대값, 임계값 넘은 윈도우 수, 걸음 속도."""
    segs = SEGMENTS[name]
    first_t, end_t = r["df"]["t"].iloc[0], r["df"]["t"].iloc[-1]
    rows = []
    for i, (start, y, text) in enumerate(segs):
        end = segs[i + 1][0] if i + 1 < len(segs) else end_t
        start = max(start, first_t)        # 앞 3초를 버렸으므로
        ev = [e for e in r["events"] if start <= e["t"] < end]
        if not ev:
            continue
        avg = [e["prob_avg"] for e in ev]
        cad = [e["cadence"] for e in ev if e["cadence"]]
        rows.append(f"| {start:.0f}~{end:.0f}초 {text} | {max(avg):.2f} | {np.mean(avg):.2f} | "
                    f"{sum(a >= r['thr'] for a in avg)}/{len(ev)} | "
                    f"{f'{int(np.median(cad))}' if cad else '-'} |")
    return rows


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    lines = ["# 스마트폰 녹화 확인 (허벅지 1개 모델)", "",
             "건강한 사람 1명이 아이폰을 바지 앞주머니(허벅지 위치)에 넣고 phyphox로 녹화. 동결은 **흉내**(제자리에서 "
             "발을 잘게 떨기)라서 실제 환자 동결과 다르다. 성능 검증이 아니라 \"폰 데이터가 시스템을 끝까지 통과하는지\" "
             "확인용. Daphnet 결과와 섞지 않는다.", "",
             "변환: `scripts/import_phone.py` (m/s² → mg, 약 100Hz → 64Hz). 재생: `scripts/check_phone.py` "
             "(실제 엣지 노드 `--sensor thigh` + 에이전트 코드, 결정 로그 `scenarios/logs/phone_*.jsonl`)", ""]
    for name in SEGMENTS:
        r = run(name)
        acts = [a for a in r["actions"] if a["action"] != "no_action"]
        n_no = sum(a["action"] == "no_action" for a in r["actions"])
        lines += [f"## {name} (임계값 {r['thr']})", "", f"기대: {WANT[name]}", "",
                  *([DEMO_NOTE, ""] if name == "demo" else []),
                  "| 구간 | 평균 확률 최대 | 평균 확률 평균 | 임계값 넘은 윈도우 | 걸음 속도 중앙값(bpm) |",
                  "|---|---|---|---|---|", *seg_stats(r, name), "",
                  f"행동 {len(acts)}개, no_action {n_no}개", ""]
        lines += [f"- {a['t']:.1f}초 `{a['action']}`: {a['reason']}" for a in acts] or ["- (큐 없음)"]
        lines.append("")
        print(f"{name}: 행동 {len(acts)}, no_action {n_no}")
        for a in acts:
            print(f"   {a['t']:6.1f}s {a['action']:17s} {a['reason']}")
    DOC.write_text("\n".join(lines), encoding="utf-8")
    print(f"-> {DOC}")


if __name__ == "__main__":
    main()
