# 테스트 시나리오 결과 (①~③)

만든 명령: `.venv\Scripts\python.exe scenarios\run_scenarios.py` · 실행 2026-12-09 15:26 · 임계값 0.8 · 결정 로그 전체는 [logs/](logs/)

실제 엣지 코드(특징 추출 → ONNX 추론 → 상태 머신)로 녹화 구간을 재생했다. MQTT 없이 한 프로세스에서 최대 속도로 돌려서 결과가 항상 같다. 엣지 모델은 10명 전체로 학습했으므로 이 구간들은 학습에 쓴 데이터다. 새 사람에 대한 성능은 LOSO 결과([agent_results.md](../docs/agent_results.md))를 본다.

| 시나리오 | 구간 | 결과 |
|---|---|---|
| ① 동결 → 큐 → 회복 → 중지 | S05 R01 686~713초 | **통과** |
| ② 긴 동결 → 큐 강화 → 보호자 알림 | S02 R01 936~964초 | **통과** |
| ③ 동결 없는 사람이 걷다 서기 반복 → 행동하지 않음 | S04 R01 1345~1405초 | **통과** |

## ① 동결 → 큐 → 회복 → 중지

2.5초짜리 짧은 동결. 앞에서 걷던 걸음 속도로 동결 중에 큐가 켜지고, 걷기가 회복되면 강화 없이 꺼져야 한다.

- 구간: S05 R01 686~713초
- 기대 행동: `cue_start` → `cue_stop` (강화·알림 없음)
- 동결 구간(레이블): 701.2~703.6초 (2.5초)
- 최대 확률(3윈도우 평균): 0.839 (임계값 0.8)
- 기록된 행동: cue_start → cue_stop
- `no_action` 기록: 15회
- 걷기 ↔ 멈춤 전환: 4회 (걷는 중 윈도우 27%)
- 감지 → 큐 (처리 시간): 2.14 ms
- 동결 시작 → 큐 (참고): 0.83 초

| 통과 기준 | 결과 | 측정 |
|---|---|---|
| 큐가 동결 중에 켜짐 | 통과 | t=702.0초 |
| 감지 → 큐 < 1초 | 통과 | 2.14 ms |
| 회복 뒤 큐 중지 | 통과 | 동결 끝 -0.1초 |
| 강화·알림 없음 | 통과 | 없음 |

**결정 로그** (no_action 제외)

| t(초) | 행동 | 확률 | 걷기 | 정답 | 이유 |
|---|---|---|---|---|---|
| 702.0 | `cue_start` 130bpm | 0.839 | X | 동결 | FoG probability 0.839 ≥ 0.8 → metronome 130 bpm (personal cadence) |
| 703.5 | `cue_stop` | 0.693 | O | 동결 | probability below threshold for 2 windows → recovered (cue lasted 1.5 s) |

전체 기록: [logs/1_short_fog.jsonl](logs/1_short_fog.jsonl)

실시간 데모 (브로커, 엣지 노드, 대시보드를 먼저 실행): `.venv\Scripts\python.exe src\simulator.py --subject S05 --run R01 --start 686 --duration 27 --mqtt`

## ② 긴 동결 → 큐 강화 → 보호자 알림

14초짜리 긴 동결. 3초 안에 회복이 없으면 템포를 90%로 낮추고 진동을 더하고, 10초가 넘으면 보호자에게 알려야 한다.

- 구간: S02 R01 936~964초
- 기대 행동: `cue_start` → `cue_escalate`(템포 90%, 진동) → `notify_caregiver` (동결이 끝나기 전에)
- 동결 구간(레이블): 941.8~956.0초 (14.2초)
- 최대 확률(3윈도우 평균): 0.879 (임계값 0.8)
- 기록된 행동: cue_start → cue_escalate → notify_caregiver → cue_stop
- `no_action` 기록: 1회
- 걷기 ↔ 멈춤 전환: 5회 (걷는 중 윈도우 32%)
- 감지 → 큐 (처리 시간): 1.88 ms
- 동결 시작 → 큐 (참고): 2.17 초

| 통과 기준 | 결과 | 측정 |
|---|---|---|
| 큐가 동결 중에 켜짐 | 통과 | t=944.0초 |
| 감지 → 큐 < 1초 | 통과 | 1.88 ms |
| 3초 뒤 강화 (템포 90%, 진동) | 통과 | 큐 후 3.5초, 126 → 113bpm |
| 동결 중 보호자 알림 | 통과 | 큐 후 10.5초 (동결 끝 -1.5초) |
| 순서: 시작 → 강화 → 알림 | 통과 | cue_start → cue_escalate → notify_caregiver |

**결정 로그** (no_action 제외)

| t(초) | 행동 | 확률 | 걷기 | 정답 | 이유 |
|---|---|---|---|---|---|
| 944.0 | `cue_start` 126bpm | 0.865 | O | 동결 | FoG probability 0.865 ≥ 0.8 → metronome 126 bpm (personal cadence) |
| 947.5 | `cue_escalate` 113bpm +진동 | 0.879 | X | 동결 | not recovered 3.5 s after cue start → tempo lowered to 90% + vibration |
| 954.5 | `notify_caregiver` | 0.835 | X | 동결 | freeze has lasted 10 s → fall risk, caregiver alerted |
| 956.5 | `cue_stop` | 0.663 | X | 정상 | probability below threshold for 2 windows → recovered (cue lasted 12.5 s) |

전체 기록: [logs/2_long_fog.jsonl](logs/2_long_fog.jsonl)

실시간 데모 (브로커, 엣지 노드, 대시보드를 먼저 실행): `.venv\Scripts\python.exe src\simulator.py --subject S02 --run R01 --start 936 --duration 28 --mqtt`

## ③ 동결 없는 사람이 걷다 서기 반복 → 행동하지 않음

동결이 없는 S04가 60초 동안 걷다 서기를 반복한다. 확률이 임계값 근처까지 오르지만 넘지 않으므로 큐를 켜지 않고, "왜 행동하지 않았는지"를 기록해야 한다.

- 구간: S04 R01 1345~1405초
- 기대 행동: `no_action`만 (이유 기록), `cue_start` 0회
- 동결 구간(레이블): 없음
- 최대 확률(3윈도우 평균): 0.797 (임계값 0.8)
- 기록된 행동: 없음
- `no_action` 기록: 34회
- 걷기 ↔ 멈춤 전환: 10회 (걷는 중 윈도우 46%)

| 통과 기준 | 결과 | 측정 |
|---|---|---|
| `cue_start` 0회 | 통과 | 0회 |
| 확률이 올랐을 때 `no_action`과 이유 기록 | 통과 | 34회 |

**결정 로그** (no_action 중 처음 4개 + 확률이 가장 높았던 2개)

| t(초) | 행동 | 확률 | 걷기 | 정답 | 이유 |
|---|---|---|---|---|---|
| 1351.5 | `no_action` | 0.722 | O | 정상 | probability rose to 0.722 but is below threshold 0.8 → not a freeze, no action |
| 1352.0 | `no_action` | 0.771 | O | 정상 | probability rose to 0.771 but is below threshold 0.8 → not a freeze, no action |
| 1352.5 | `no_action` | 0.735 | O | 정상 | probability rose to 0.735 but is below threshold 0.8 → not a freeze, no action |
| 1353.0 | `no_action` | 0.660 | O | 정상 | probability rose to 0.660 but is below threshold 0.8 → not a freeze, no action |
| 1378.5 | `no_action` | 0.797 | O | 정상 | probability rose to 0.797 but is below threshold 0.8 → not a freeze, no action |
| 1399.5 | `no_action` | 0.792 | X | 정상 | probability rose to 0.792 but is below threshold 0.8 → not a freeze, no action |

전체 기록: [logs/3_no_action.jsonl](logs/3_no_action.jsonl)

실시간 데모 (브로커, 엣지 노드, 대시보드를 먼저 실행): `.venv\Scripts\python.exe src\simulator.py --subject S04 --run R01 --start 1345 --duration 60 --mqtt`
