# AI 사용 기록 (AI-use statement)

> 수업 요구(15주차 제출): **사용한 도구, 가장 중요한 프롬프트 5개, AI가 틀린 것 1개와 어떻게 발견했는지.**
> 매주 계속 추가하고, 15주차에 아래 "최종 진술서" 칸을 채운다.

## 1. 사용한 도구
| 도구 | 용도 |
|---|---|
| Claude Code (VS Code 확장, 모델: Claude Opus) | 주제 구상, 일정 계획, 문서 초안(Problem card, 설계, 이메일), 데이터 탐색 코드, 다이어그램 코드, Git 설정, 이후 모델·엣지·에이전트·대시보드 코드, 시연 영상 편집 스크립트, 발표 슬라이드 채우기 |
| Gemini | Milestone 2 시스템 다이어그램 (교수님이 준 프롬프트를 채워서 생성 → matplotlib 다이어그램과 대조해 틀린 곳을 고친 뒤 제출) |
| Claude API (제품 안, `src/llm_agent.py`) | 개발 도구가 아니라 **시스템의 한 부분**. 세션이 끝난 뒤 결정 로그 요약만 읽고 임계값을 조정 (11/30부터 Opus → Sonnet 5.5, 교수님 피드백: 비용) |

**규칙**
- 공개 데이터셋(Daphnet)만 사용한다. 실제 개인 정보나 건강 데이터는 AI에 넣지 않는다.
- 이름과 학번 같은 개인 정보는 AI가 만든 파일에 넣지 않고, 메일 작성 창에서 직접 넣었다.
- AI가 만든 코드는 실행해서 결과를 확인하고, 설명할 수 있는지 스스로 점검한다.

---

## 2. 사용 기록

### 11주차
| 날짜 | 한 일 | 내가 한 요청 (요약) | AI 결과 | 내가 확인하거나 바꾼 것 |
|---|---|---|---|---|
| 11/11 | 주제 정하기 | 수업 자료 기반 주제 추천, 슬라이드 13 예시와 겹치지 않게 | 낙상 감지를 먼저 제안 → 거절 → Daphnet 보행동결 주제 "StepCue" 제안 | 슬라이드 13 예시와 똑같은 주제(낙상)는 빼달라고 요구 |
| 11/11 | 5주 계획 | 주차별 할 일 정리 | todo.md, Problem card 초안, 이메일 초안 | 교수님이 말로 안내한 5주 기준으로 맞춤 |
| 11/13 | 데이터 다운로드·탐색 | 11주차 시작 | 데이터 다운로드, `src/explore.py`, 그래프 3개 | 그래프를 직접 보고 확인. 짧은 동결은 걷는 신호와 비슷해 놓치기 쉬움을 발견 |
| 11/13 | 에이전트 검증 방법 | "공개 데이터로 에이전트를 어떻게 학습하고 테스트한다는 거야" | 학습은 감지 모델만, 에이전트는 규칙. **템포 밴딧은 녹화 데이터로 검증 불가**라는 문제를 인정 | 템포 방식을 "개인 걸음 속도 + 강화 시 변경"으로 바꾸고 밴딧 제외 |
| 11/13 | 문서 정리 | Problem card와 design.md 정리, README 명령어 4개 이하 | Problem card(무엇·왜)와 design.md(어떻게) 분리, 성공 기준 추가 | 성공 기준 숫자는 12~13주차 결과 보고 조정하기로 함 |
| 11/13 | Git | 저장소 만드는 법, 연결 | `.gitignore`, 커밋, GitHub push | 수업 자료(슬라이드)는 저작물이라 저장소에서 제외 |
| 11/13 | 이메일 점검 | 교수님 공지 캡처를 주고 "요구 내용이 다 들어갔는지 확인" | 누락 항목(Team Name)과 잘못된 마감일 발견, 공지 순서대로 재작성 | 이메일은 직접 발송 |
| 11/13 | 시스템 다이어그램 | 다이어그램 생성 | `scripts/make_diagram.py`로 PNG/SVG, 슬라이드 12 프롬프트 채운 버전 | 그림을 보고 배지가 제목을 가리는 문제 수정 |

### 12주차
| 날짜 | 한 일 | 내가 한 요청 (요약) | AI 결과 | 내가 확인하거나 바꾼 것 |
|---|---|---|---|---|
| 11/17 | 특징 추출 | "12주차 시작하자" | `src/features.py` (2초 윈도우, Freeze Index 등 10개), 공통 로더 `src/data.py` | 센서 축 방향이 환자마다 달라 3축 크기를 쓰기로 함. 동결/정상 윈도우의 특징 중앙값 차이 확인 |
| 11/17 | 베이스라인·모델 | (같은 요청) | `src/train.py`: LOSO로 Freeze Index 임계값 vs RandomForest 비교 | 처음 결과에서 오탐 10분당 22회, 모델 1.8MB → 임계값별 표를 만들어 0.8 선택, 트리 수·깊이를 줄여 437KB. **감지율 80%와 오탐 1회 이하를 모델만으로는 동시에 못 맞춤**을 확인 |
| 11/17 | 걸음 속도 | (같은 요청) | `src/cadence.py` | 계획한 "피크 간격"이 한 걸음/한 보폭으로 섞이는 걸 데이터로 확인 → 자기상관으로 변경. 환자별 95~130걸음/분 |
| 11/17 | 다운로드·시뮬레이터 | (같은 요청) | `scripts/download_data.py`, `src/simulator.py` | 임시 폴더로 다시 받아 기존 파일과 같은지 비교. 실시간 재생 20초 = 실제 20.0초 확인 |

### 13주차
| 날짜 | 한 일 | 내가 한 요청 (요약) | AI 결과 | 내가 확인하거나 바꾼 것 |
|---|---|---|---|---|
| 11/22 | MQTT 파이프라인 | 13주차 시작 | `src/broker.py`, 시뮬레이터 발행(`--mqtt`), `src/edge_node.py` | 22초 재생이 실제 22.0초인지, 센서→판단 지연(3~4ms)을 직접 재서 확인. Mosquitto와 파이썬 브로커 둘 다 동작 확인 |
| 11/22 | 실험 B: 개인 보정 | "개인 보정으로 오탐을 줄일 수 있는지 먼저 검증" | `src/calibrate.py`, 6개 규칙 비교 | 6개 모두 고정 0.8보다 나쁨 → **효과 없음으로 기록하고 접음**. 오탐은 사람이 아니라 상황 문제라는 결론 |
| 11/22 | ONNX 변환 | 엣지 지표 측정 | 437KB → 70KB, 4만 윈도우 판단 100% 일치 | 변환 전후 판단이 같은지 전체 윈도우로 비교한 뒤 엣지에 적용 |
| 11/22 | 엣지 vs 클라우드 | 지연 비교 실험 | `src/cloud_latency.py`: 지연 200~800ms 경로 | 3초 이하 짧은 동결에서 큐 도착 53% → 29% → "실시간 판단은 엣지, LLM은 클라우드" 설계 근거로 사용 |

### 14주차
| 날짜 | 한 일 | 내가 한 요청 (요약) | AI 결과 | 내가 확인하거나 바꾼 것 |
|---|---|---|---|---|
| 11/25 | 빠른 층 에이전트 | "다음 단계 시작하자" | `src/agent.py` 상태 머신, 엣지 노드에 연결, `src/agent_eval.py`로 "직전 5초 걷는 중" 조건 평가 | 조건을 켜면 감지율 80.6% → 49.8%. 동결 직전과 오탐 직전의 걷기 비율이 같다(58% vs 60%)는 표를 보고 **조건을 빼기로 직접 결정** |
| 11/28 | 느린 층 LLM 에이전트 | "llm_agent.py 시작하자" | `src/llm_agent.py` (도구 6개, 자율 범위는 코드로 강제) | 재생해 보니 0.8 → 0.85만으로 감지율 80.6% → 51.5% → "재생 감지율 5%p 넘게 떨어지면 자율 적용 금지" 안전장치 추가 |
| 11/28 | 시나리오 ①~③ | "시나리오부터 먼저 하자" | `scenarios/run_scenarios.py` | ① 통과 기준을 "감지 → 큐 < 1초"로 **직접 결정**. ② 구간이 앞의 동결에 걸려 실패 → 구간 수정 |
| 11/28 | 걸음 속도 151bpm | "순서대로 실행하자" | 151은 탐색 범위 경계값, 140 이상의 77%가 동결 주변 떨림 | 고치는 방법 3가지가 효과 없음 → 템포 80~130bpm 제한 |
| 11/28 | 시나리오 ④ (실제 Claude API) | (같은 요청) | LLM이 0.81 자율 적용, 잘못된 큐 16 → 13회 | LLM 메모가 이미 실패한 "걷기 조건"을 다시 제안 → 시스템 프롬프트에 실패한 방법 목록 추가 |
| 11/25 | 실행 테스트 | (같은 요청) | MQTT로 S01 재생 → 큐 시작·중지·보호자 알림 확인 | 화면에서 "10분 안에 3회" 보호자 알림이 큐마다 반복되는 것을 발견 → 10분에 한 번으로 수정 (S04·S10 알림 3.6 → 0.7회) |
| 11/29 | README 명령 4개 | "README는 명령 5개 미만" | `run_demo.py`가 브로커·엣지·대시보드·재생을 한 번에 켬 | 새로 복제한 폴더에서 4개 명령을 그대로 실행 → 데이터 압축의 긴 PDF 이름이 윈도우 경로 제한에 걸리는 오류 발견 → 센서 데이터만 풀도록 수정 |
| 11/30 | 교수님 피드백 반영 | "Opus 말고 Sonnet 쓰라고 하셨어" | LLM 에이전트 모델 변경 | 시나리오 ④를 Sonnet으로 다시 실행해서 같은 결론(0.81)인지 확인 |
| 11/30 | 소리·허벅지 모델 | 노트북 스피커로 큐 소리, 휴대폰 시연 준비 | `src/cue_player.py`, 허벅지 1개 모델 | 허벅지 모델은 시나리오 ③(행동 안 함)에서 실패 → **고치지 않고 "센서 1개의 한계"로 발표하기로 결정** |

### 15주차
| 날짜 | 한 일 | 내가 한 요청 (요약) | AI 결과 | 내가 확인하거나 바꾼 것 |
|---|---|---|---|---|
| 12/2~3 | Milestone 2 다이어그램 | 교수님 프롬프트로 Gemini 다이어그램 | (Claude) 프롬프트를 코드에 맞게 갱신, 정확한 기준 그림 수정 | Gemini 그림을 기준 그림과 대조해서 틀린 곳을 고친 뒤 제출 |
| 12/3 | 휴대폰 데이터 | 내가 phyphox로 녹화한 파일 4개 전달 | `scripts/import_phone.py`, `check_phone.py`, `run_demo.py --phone` | AI가 정한 데모 구간(서기·떨기 시각)이 실제와 달라서 정정 (아래 후보 I) |
| 12/9 | 시연 영상 | "녹화하는 방법 알려줘", "영상 작업해줘" | 화면 녹화 + 실험 영상을 소리로 시각 맞춰 60초 영상 | 영상 장면을 보다가 대시보드 버그(후보 J)와 한국어 화면 문제 발견 → 대시보드를 영어로 바꾸고 다시 녹화 |
| 12/9 | 발표 슬라이드 | "슬라이드 만들어줘" (교수님 템플릿) | `scripts/make_slides.py`로 템플릿 채움 | 문제의 근거 숫자(47%, Macht 2007)는 PubMed에서 논문 확인. 이름·학번과 GitHub 링크는 직접 넣음 |
| 12/11 | 3~5분 전체 영상 | "3~5분 영상 만들자" (설명은 영어 자막, 녹화는 AI가) | 터미널·LLM 에이전트 출력을 영어로 바꿈, 시나리오 ②③④를 다시 실행하며 터미널 출력과 대시보드(헤드리스 Chrome)를 기록, `scripts/make_full_video.py`로 4분 24초 영상 | 바꾼 뒤 시나리오 ①~③ 통과, ④(실제 API)도 같은 결론 0.80→0.81·잘못된 큐 16→13 확인. 결정 로그 줄이 잘려 "reason"이 안 보이는 것, 추론 시간 0.02 ms와 다이어그램 0.08 ms 차이(특징 포함 여부)를 장면 확인 중 발견해 고침 |

---

## 3. 중요한 프롬프트 후보 (15주차에 5개 고르기)
1. **"공개데이터로 에이전트를 어떻게 학습하고 어떻게 테스트한다는거야"**
   → 계획의 약점(템포 밴딧은 검증 불가)을 드러낸 질문. 설계를 바꾸는 계기가 됨.
2. **"너가 쓴 이메일에 내가 보낸 이미지에서 요구하는 내용을 다 포함하고 있는지 확인해줘"**
   → AI 결과물을 원본 요구사항과 대조하게 해서 누락과 마감일 오류를 잡음.
3. **"큐 템포를 어떻게 조정할 수 있는지 다시 한번 더 설명해줘"**
   → 어떤 부분이 실제 데이터로 검증 가능한지 구분하게 됨.
4. (11/11) 슬라이드 예시와 겹치지 않는 주제를 요구한 프롬프트
   → 그대로 따라 하지 않고 나만의 주제를 정하게 됨.
5. **"개인 보정으로 오탐을 줄일 수 있는지 먼저 검증하자"** (11/22, 요약)
   → 그럴듯한 개선안을 바로 넣지 않고 실험으로 먼저 확인하게 함. 결과는 "효과 없음"이었고, 그대로 기록하고 접음.
6. (후보) **"Opus 말고 Sonnet 쓰라고 하셨어"** (11/30) → 교수님 피드백을 반영하고, 바꾼 뒤 같은 결론이 나오는지 다시 실행해서 확인.

---

## 4. AI가 틀린 것 후보 (15주차에 1개 고르기)
| # | AI가 틀린 것 | 어떻게 발견했나 | 결과 |
|---|---|---|---|
| **A** | 계획 단계에서 **"템포별 회복 시간을 학습해 다음 템포를 고른다(밴딧)"**를 핵심 기능으로 제안했다. 하지만 녹화된 데이터 속 환자는 우리 큐를 듣지 못하므로, 템포에 따라 회복 시간이 달라지는 걸 **검증할 방법이 없었다.** | "공개 데이터로 에이전트를 어떻게 테스트하냐"고 직접 물어봤을 때 드러남 | 밴딧을 빼고, 실제 데이터로 계산할 수 있는 "개인 걸음 속도 기반 템포"로 교체 |
| B | 이메일 마감을 **"월요일(11/16) 수업 전"**으로 적었다. 실제 공지는 **11/15(일) 23:59**였고, 필수 항목인 **Team Name**도 빠져 있었다. | 교수님 공지 원문을 AI에게 주고 하나씩 대조시킴 | 마감일과 항목을 고쳐서 기한 안에 발송 |
| C | README 조건 "under 5 commands"를 "5개 이하"로 적었다(정확히는 5개 미만 = 4개 이하). | 원문 문장 뜻을 물어봤을 때 AI가 스스로 정정 | 목표를 4개 이하로 변경 |
| D | design.md에 Freeze Index를 "3~8Hz **대비** 0.5~3Hz 에너지 비"로 적어 분자·분모가 거꾸로 읽혔다(맞는 정의: 3~8Hz ÷ 0.5~3Hz). | 12주차에 실제 코드를 짤 때 정의와 대조 | design.md 수정 |
| F | 설계 단계에서 오탐을 줄이는 방법으로 **"직전 5초 동안 걷고 있지 않았으면 일부러 멈춘 것이니 큐를 켜지 않는다"**를 제안했다. 그럴듯했지만 Daphnet에서는 동결도 걷기 시작·방향 전환 때 많이 생겨서, **진짜 동결도 똑같이 걸러졌다**(감지율 80.6% → 49.8%). | 14주차에 조건이 있을 때와 없을 때를 같은 데이터로 비교하고, 동결 직전·오탐 직전의 걷기 비율을 나란히 계산 | 조건을 빼고 결과를 기록. 오탐 줄이기는 피드백 학습으로 넘김 |
| G | 임계값 0.81의 효과를 **"S04 큐 10분당 4.93 → 0.42회(91% 감소)"**라고 보고하고 design.md·todo.md에도 적었다. 시험 스크립트가 결과의 "마지막 칸"을 출력했는데 그 칸은 S04 큐가 아니라 **보호자 알림** 숫자였다. 실제는 4.93 → 3.19회(35% 감소). | 시나리오 ④에서 실제 Claude가 같은 도구를 불렀을 때 3.19가 나와서 앞뒤가 안 맞음을 발견 | 문서 수정. 결과를 위치(마지막 칸)가 아니라 이름으로 꺼내야 한다는 교훈 |
| H | (제품 안의 LLM) 시나리오 ④에서 Claude 에이전트가 메모에 "걷는 중 오탐에는 보행 게이트를 검토"라고 남겼다. 14주차에 이미 시험해서 실패한 방법이다. | 결과 문서의 메모를 읽다가 발견 | LLM은 지난 실험을 모름 → 시스템 프롬프트에 "이미 실패한 방법" 목록 추가 |
| E | 모델을 `n_jobs=-1`(멀티코어)로 저장해서, 실시간처럼 윈도우 1개씩 예측하면 **19ms**가 걸려 목표(10ms)를 넘었다. | 시뮬레이터에서 윈도우마다 추론 시간을 출력해 봄 | 1코어로 바꿔 1.5ms. 배치 평가 속도와 실시간 속도는 다르다는 교훈 |
| I | 휴대폰 데모의 구간 시각(서기 33초, 떨기 36초부터)을 정했는데 실제보다 늦었다. 걷기 리듬 값은 2초 윈도우라 늦게 바뀌는데 그걸 기준으로 삼았다. 실제는 서기 25초, 떨기 35~50초. | 내가 직접 한 동작과 맞지 않아서 지적 → 가속도 크기와 실험 영상을 나란히 놓고 다시 확인 | 구간 시각 정정. 정답 구간은 모델 출력이 아니라 독립된 근거(영상)로 정해야 한다는 교훈 |
| J | 허벅지 1개 모드를 만들면서 엣지는 임계값 0.75를 쓰는데, 대시보드는 설정 파일의 0.8을 그대로 그렸다(그래프의 빨간 선과 숫자가 틀림). | 시연 영상 장면을 보다가 결정 로그의 "임계값 0.75"와 화면의 0.8이 다른 것을 발견 | 엣지가 보낸 값을 표시하도록 수정 후 다시 녹화 |

> 최종 선택: **A** (발표 슬라이드 3과 같음). 설계 자체를 바꾼 사례이고, "AI가 그럴듯하게 제안해도 데이터로 검증할 수 있는지 따져봐야 한다"는 교훈이 분명하다.

---

## 5. Final AI-use statement (English, for submission)

**Tools**
- **Claude Code** (VS Code extension, Claude Opus): planning, drafting documents, and writing most of the code (feature extraction, model training, MQTT edge node, both agent layers, dashboard, test scenarios, video and slide scripts).
- **Gemini**: the Milestone 2 system diagram, made with the professor's prompt and then corrected against a reference diagram drawn from the code.
- **Claude API inside the product** (`src/llm_agent.py`, Claude Sonnet 5.5): part of the system, not a development tool. After a session it reads only summaries of the decision log, tests a new threshold by replay, and applies small changes or asks a human to approve.

**Five key prompts** (quoted or summarised from Korean)
1. "How can you train and test the agent with only public data?" This exposed that a tempo-learning bandit could never be tested on recordings, and the design changed.
2. "Check whether your email includes everything the professor's notice asks for." Comparing the draft with the original notice caught a missing item and a wrong deadline.
3. "Explain again how the cue tempo can be adjusted." This separated what the data can verify (personal walking pace) from what it cannot (whether a tempo helps recovery).
4. "Suggest topics that do not copy the examples on the course slide." This led to my own topic instead of the fall-detection example.
5. "Before adding personal calibration, test whether it actually reduces false cues." The experiment showed no benefit, so it was recorded and dropped.

**One thing the AI got wrong, and how I caught it**
In planning, Claude proposed a bandit that learns which metronome tempo shortens each freeze, as the core "agentic" feature. When I asked how we would test it on public data, it became clear that we could not: the patients in a recording never hear our cue, so their recovery time cannot depend on our tempo. I removed the bandit and set the tempo from the person's own walking pace, which the data can measure. Lesson: a plausible AI suggestion still needs a way to be tested.

**What I did and what I gave to the AI**
- *I decided:* the topic and user; which ideas to keep or drop after each experiment (personal calibration, the "walking before" condition, the thigh-only model's limits); the pass criteria for the scenarios; the switch to Sonnet after the professor's feedback; the autonomy limits for the LLM agent.
- *I did by hand:* the phone recordings and experiment video, spotting that the AI's demo time labels did not match what I had done, screen recordings, the email, portal submissions, and personal details (name, ID, links).
- *The AI wrote, and I checked by running:* the code and first drafts of documents. I ran every experiment and scenario myself, compared the numbers with the documents, and fixed mismatches (see candidates B–J above).
- *Data rule:* the AI tools saw only the public Daphnet dataset, my own phone accelerometer recording, and my experiment video (filmed from behind, no face). No one else's data and no health records were given to any AI tool; the videos are not in the repository.
