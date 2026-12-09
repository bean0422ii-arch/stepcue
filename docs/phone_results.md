# 스마트폰 녹화 확인 (허벅지 1개 모델)

건강한 사람 1명이 아이폰을 바지 앞주머니(허벅지 위치)에 넣고 phyphox로 녹화. 동결은 **흉내**(제자리에서 발을 잘게 떨기)라서 실제 환자 동결과 다르다. 성능 검증이 아니라 "폰 데이터가 시스템을 끝까지 통과하는지" 확인용. Daphnet 결과와 섞지 않는다.

변환: `scripts/import_phone.py` (m/s² → mg, 약 100Hz → 64Hz). 재생: `scripts/check_phone.py` (실제 엣지 노드 `--sensor thigh` + 에이전트 코드, 결정 로그 `scenarios/logs/phone_*.jsonl`)

## walk (임계값 0.75)

기대: 큐 0회

| 구간 | 평균 확률 최대 | 평균 확률 평균 | 임계값 넘은 윈도우 | 걸음 속도 중앙값(bpm) |
|---|---|---|---|---|
| 3~67초 평소처럼 걷기 1분, 방향 전환 2번 | 0.60 | 0.32 | 0/125 | 105 |

행동 0개, no_action 2개

- (큐 없음)

## stand (임계값 0.75)

기대: 큐 0회

| 구간 | 평균 확률 최대 | 평균 확률 평균 | 임계값 넘은 윈도우 | 걸음 속도 중앙값(bpm) |
|---|---|---|---|---|
| 3~33초 가만히 서 있기 30초 | 0.85 | 0.46 | 5/56 | - |

행동 4개, no_action 10개

- 5.0초 `cue_start`: FoG probability 0.849 ≥ 0.75 → metronome 100 bpm (default, cadence not known yet)
- 7.0초 `cue_stop`: probability below threshold for 2 windows → recovered (cue lasted 2.0 s)
- 11.0초 `cue_start`: FoG probability 0.828 ≥ 0.75 → metronome 100 bpm (default, cadence not known yet)
- 12.5초 `cue_stop`: probability below threshold for 2 windows → recovered (cue lasted 1.5 s)

## freeze (임계값 0.75)

기대: 큐 시작 (흉내 동결 감지)

| 구간 | 평균 확률 최대 | 평균 확률 평균 | 임계값 넘은 윈도우 | 걸음 속도 중앙값(bpm) |
|---|---|---|---|---|
| 3~32초 제자리에서 발을 잘게 떨기 30초 (모방 동결) | 0.87 | 0.85 | 55/55 | 105 |

행동 3개, no_action 0개

- 5.0초 `cue_start`: FoG probability 0.855 ≥ 0.75 → metronome 100 bpm (default, cadence not known yet)
- 8.5초 `cue_escalate`: not recovered 3.5 s after cue start → tempo lowered to 90% + vibration
- 15.5초 `notify_caregiver`: freeze has lasted 10 s → fall risk, caregiver alerted

## demo (임계값 0.75)

기대: 35~50초 떨기에서만 큐, 다른 구간은 0회

demo 라벨: 계획(걷기 0, 서기 20, 떨기 30~45초)보다 처음 걷기가 5초 길었다. 실제 시각은 모델 출력이 아니라 폰 가속도의 흔들림 크기(25.0초에 멈춤, 35.0초에 떨림 시작)와 함께 찍은 실험 영상(영상 + 3.2초 = 데이터, 움직임 상관 0.76, 50초에 다시 걷기)으로 정함

| 구간 | 평균 확률 최대 | 평균 확률 평균 | 임계값 넘은 윈도우 | 걸음 속도 중앙값(bpm) |
|---|---|---|---|---|
| 3~25초 걷기 | 0.77 | 0.37 | 1/41 | 97 |
| 25~35초 서기 | 0.82 | 0.34 | 1/20 | 91 |
| 35~50초 떨기 (모방 동결) | 0.86 | 0.81 | 27/30 | - |
| 50~70초 다시 걷기 | 0.86 | 0.50 | 5/39 | 90 |

행동 9개, no_action 6개

- 5.0초 `cue_start`: FoG probability 0.766 ≥ 0.75 → metronome 100 bpm (default, cadence not known yet)
- 6.0초 `cue_stop`: probability below threshold for 2 windows → recovered (cue lasted 1.0 s)
- 26.5초 `cue_start`: FoG probability 0.823 ≥ 0.75 → metronome 91 bpm (personal cadence)
- 27.5초 `cue_stop`: probability below threshold for 2 windows → recovered (cue lasted 1.0 s)
- 37.0초 `cue_start`: FoG probability 0.852 ≥ 0.75 → metronome 91 bpm (personal cadence)
- 37.0초 `notify_caregiver`: 3 cues in the last 10 min → frequent freezing, caregiver alerted
- 40.5초 `cue_escalate`: not recovered 3.5 s after cue start → tempo lowered to 90% + vibration
- 52.0초 `cue_stop`: probability below threshold for 2 windows → recovered (cue lasted 15.0 s)
- 68.5초 `cue_start`: FoG probability 0.819 ≥ 0.75 → metronome 90 bpm (personal cadence)
