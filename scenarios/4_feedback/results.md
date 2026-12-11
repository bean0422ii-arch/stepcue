# 시나리오 ④ 오탐 피드백 학습 결과

실행: `.venv\Scripts\python.exe scenarios\scenario4_feedback.py` · 2026-12-11 15:29 · 모델 `claude-sonnet-5-5` · 결과 **통과**

동결이 없는 S04 R01(51분)을 실제 엣지 코드로 두 번 재생했다. 1회차에서 가상 사용자가 "잘못된 큐였어요"를 누르고(대시보드와 같은 규칙: 큐가 켜졌다 꺼질 때까지 정답 레이블에 동결이 없으면), LLM 에이전트가 그 기록만 읽고 임계값을 정했다. 원시 가속도는 보내지 않았다.

| 통과 기준 | 결과 | 측정 |
|---|---|---|
| LLM actually ran (Claude API) | 통과 | ok |
| Threshold change recorded | 통과 | 0.8 → 0.81 |
| Fewer wrong cues in run 2 | 통과 | 16 → 13 |
| FoG clips ① ② still pass | 통과 | ① pass, ② pass |
| LOSO replay detection drop ≤ 5 pp | 통과 | 80.6% → 77.6% (-3.0 pp) |

## 1회차 → 2회차

| | 임계값 | 큐 | 잘못된 큐 | 잘못된 큐(10분당) |
|---|---|---|---|---|
| 1회차 | 0.8 | 16 | 16 | 3.14 |
| 2회차 | 0.81 | 13 | 13 | 2.55 |

1회차 잘못된 큐가 켜진 순간의 확률: [0.8, 0.804, 0.805, 0.809, 0.81, 0.81, 0.81, 0.815, 0.816, 0.824, 0.827, 0.828, 0.832, 0.832, 0.839, 0.845]

## LLM 에이전트가 한 일

상태 `ok`, 도구 호출 9번, 토큰 입력 31,717 / 출력 1,489

| # | 도구 | 입력 | 결과 |
|---|---|---|---|
| 1 | `get_log_summary` | {"last_n": 3} | (omitted) |
| 2 | `get_feedback` | {} | (omitted) |
| 3 | `simulate_threshold` | {"threshold": 0.8} | {"threshold": 0.8, "fog_episode_detection_pct": 80.6, "median_detection_delay_s": 0.91, "no_fog_people_S04_S10_cues_per_10min": 4.47, "no_fog_people_caregiver_alerts_per_10min": 0.7, "this_user_S04_cues_per_10min": 4.93} |
| 4 | `simulate_threshold` | {"threshold": 0.85} | {"threshold": 0.85, "fog_episode_detection_pct": 51.5, "median_detection_delay_s": 1.89, "no_fog_people_S04_S10_cues_per_10min": 0.98, "no_fog_people_caregiver_alerts_per_10min": 0.14, "this_user_S04_cues_per_10min": 0.0 |
| 5 | `simulate_threshold` | {"threshold": 0.82} | {"threshold": 0.82, "fog_episode_detection_pct": 73.8, "median_detection_delay_s": 1.19, "no_fog_people_S04_S10_cues_per_10min": 2.79, "no_fog_people_caregiver_alerts_per_10min": 0.42, "this_user_S04_cues_per_10min": 2.0 |
| 6 | `simulate_threshold` | {"threshold": 0.83} | {"threshold": 0.83, "fog_episode_detection_pct": 68.8, "median_detection_delay_s": 1.27, "no_fog_people_S04_S10_cues_per_10min": 2.52, "no_fog_people_caregiver_alerts_per_10min": 0.42, "this_user_S04_cues_per_10min": 2.0 |
| 7 | `simulate_threshold` | {"threshold": 0.81} | {"threshold": 0.81, "fog_episode_detection_pct": 77.6, "median_detection_delay_s": 1.05, "no_fog_people_S04_S10_cues_per_10min": 3.63, "no_fog_people_caregiver_alerts_per_10min": 0.42, "this_user_S04_cues_per_10min": 3.1 |
| 8 | `set_threshold` | {"threshold": 0.81, "reason": "16/16 wrong cues at prob 0.80-0.845 (median 0.815), just above 0.8. Replay 0.8->0.81: detection 80.6->77.6% (-3.0 pts, within 5), this user cues/10min 4.93->3.19. 0.82 loses 6.8 pts, 0.85 loses 29 pts, so not used."} | {"applied": true, "from": 0.8, "to": 0.81} |
| 9 | `update_memory` | {"note": "Session 1 (S04R01): 16/16 wrong cues at prob 0.80-0.845, 31% walking, so no walking pattern. Set threshold 0.8->0.81 (replay detection 80.6->77.6%, user cues 4.93->3.19/10min). 0.82 (-6.8 pts) and 0.85 (-29 pts) exceed the detection limit. Next run: check whether wrong cues fall and whether they now appear at higher probs (if so, the threshold cannot fix them)."} | {"saved": true, "notes": 1} |

**LLM의 마지막 설명**

> I raised the threshold from 0.80 to 0.81. All 16 wrong-cue records came from one session and clustered just above the old threshold. Their probabilities ran from 0.80 to 0.845, with a median of 0.815. Only 31% of them happened while walking, so walking state doesn't explain them.
> 
> The replay results, with 0.80 as the baseline:
> 
> | Threshold | FoG detection | This user's cues per 10 min |
> |---|---|---|
> | 0.80 | 80.6% | 4.93 |
> | 0.81 | 77.6% | 3.19 |
> | 0.82 | 73.8% | 2.03 |
> | 0.83 | 68.8% | 2.03 |
> | 0.85 | 51.5% | 0.0 |
> 
> I chose 0.81 because it is the only value that cuts this user's cues without losing more than 5 points of detection. It costs 3.0 points of detection and removes about 35% of this user's cues. 0.82 loses 6.8 points, which is over the autonomy limit, and 0.85 loses 29 points, which is too much risk of missing a real freeze.
> 
> I saved a note for the next run. It should check whether wrong cues have dropped and whether any now appear at higher probabilities, which the threshold can't fix.

**임계값 변경 기록표** (`logs/threshold_changes.jsonl`)

| 변경 | 승인 | 적용 | 예상 효과(재생) | 적용 후 효과(2회차) | 이유 |
|---|---|---|---|---|---|
| 0.8 → 0.81 | 자율 적용 | True | {"fog_episode_detection_pct": 77.6, "median_detection_delay_s": 1.05, "no_fog_people_S04_S10_cues_per_10min": 3.63, "no_fog_people_caregiver_alerts_per_10min": 0.42, "this_user_S04_cues_per_10min": 3.19} | {"session": "S04R01", "start": "2026-12-11 15:29:50", "cues": 13, "wrong_cues": 13} | 16/16 wrong cues at prob 0.80-0.845 (median 0.815), just above 0.8. Replay 0.8->0.81: detection 80.6->77.6% (-3.0 pts, within 5), this user cues/10min 4.93->3.19. 0.82 loses 6.8 pts, 0.85 loses 29 pts, so not used. |

**사용자 메모** (`config/user_memory.json`, 다음 실행 때 LLM이 먼저 읽음)

- Session 1 (S04R01): 16/16 wrong cues at prob 0.80-0.845, 31% walking, so no walking pattern. Set threshold 0.8->0.81 (replay detection 80.6->77.6%, user cues 4.93->3.19/10min). 0.82 (-6.8 pts) and 0.85 (-29 pts) exceed the detection limit. Next run: check whether wrong cues fall and whether they now appear at higher probs (if so, the threshold cannot fix them).

## 안전 확인: 동결을 놓치지 않는가

- LOSO 재생(10명, 새 사람 기준): 감지율 80.6% → 77.6%, 감지 지연 0.91 → 1.05초
- ① 동결 → 큐 → 회복 → 중지 (바뀐 임계값으로 재생): 통과 (cue_start → cue_stop)
- ② 긴 동결 → 큐 강화 → 보호자 알림 (바뀐 임계값으로 재생): 통과 (cue_start → cue_escalate → notify_caregiver → cue_stop)

## 한계

- S04 녹화로 임계값을 정하고 같은 S04 녹화로 효과를 확인했다. 실제보다 좋게 나올 수 있다.
- 엣지 모델은 S04를 포함한 10명으로 학습했다. 새 사람 기준 성능은 LOSO 재생 숫자를 본다.
- 피드백은 정답 레이블로 만든 가상 사용자다. 실제 사용자는 놓치거나 잘못 누를 수 있다.
- 임계값은 이 사용자 전용 설정이다. 동결 환자 감지율 확인은 "이 사용자에게 동결이 생기면"을 다른 환자 데이터로 대신 본 것이다.

전체 기록: [logs/](logs/), [config/](config/)
