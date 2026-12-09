# StepCue

**An edge AI agent that detects freezing of gait (FoG) in Parkinson's disease and starts a rhythmic metronome cue within a second, tuned to the person's own walking pace, and knows when *not* to act.**

IoT course project (Fall 2026). Runs entirely on a laptop: recorded wearable data (Daphnet, 3 accelerometers, 64 Hz) is replayed in real time over MQTT to an edge node, which decides what to do. An LLM agent (Claude API) reviews each session afterwards and tunes the personal threshold from the user's "wrong cue" feedback.

![System diagram](docs/figures/system_diagram.png)

## Run it (4 commands, Windows PowerShell)

Needs Python 3.10+ (tested on 3.13). No MQTT broker install needed: one is started automatically if port 1883 is free.

```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python scripts\download_data.py
.venv\Scripts\python run_demo.py
```

The last command starts the broker, the edge node + agent, and the dashboard, opens http://localhost:8501, and replays a 28-second clip in which a 14 s freeze leads to a cue, then an escalated cue, then a caregiver alert. The agent's actions also print in the terminal. Press **Ctrl+C** to stop everything.

- Other clips: `run_demo.py --scenario 1` (short freeze → cue → stop) or `--scenario 3` (no-FoG person stopping and starting, the agent should do nothing)
- The cue plays as a metronome on the laptop speaker (`src/cue_player.py`, Windows); add `--no-sound` to turn it off
- `--sensor thigh` uses a one-sensor model (thigh only, like a phone in a trouser pocket): `models/rf_thigh.onnx`, results in [docs/thigh_model_results.md](docs/thigh_model_results.md)
- `--phone demo` replays my own smartphone recording (phyphox, phone in front trouser pocket, a healthy person *mimicking* a freeze by trembling in place) through the same system with the thigh model. The recording is not in the repository (personal data); with your own phyphox "Acceleration with g" CSVs in `data/raw/phone/`, run `scripts\import_phone.py` first. Results: [docs/phone_results.md](docs/phone_results.md)
- If `python` opens the Microsoft Store, use `py -m venv .venv` for the first command
- macOS/Linux: replace `.venv\Scripts\` with `.venv/bin/`

## How it works

| Layer | Where / when | What it does |
|---|---|---|
| Wearable (simulated) | `src/simulator.py` | Replays Daphnet at 64 Hz to `stepcue/imu` |
| Edge node | `src/edge_node.py`, every 0.5 s | 2 s window → 10 features → RandomForest (ONNX, 70 KB) → 3-window mean FoG probability; walking rhythm and cadence from the last 10 s of ankle data. **Raw IMU never leaves the edge** |
| Fast agent | `src/agent.py`, inside the edge process, < 1 s, works offline | State machine: probability ≥ threshold → cue at personal cadence (80–130 bpm); no recovery in 3 s → 90% tempo + vibration; 10 s, or 3 cues in 10 min → caregiver alert; near-threshold windows logged as `no_action` with a reason |
| Slow agent | `src/llm_agent.py`, after a session, Claude API | Reads log summaries and "wrong cue" feedback (never raw IMU), replays candidate thresholds, then applies a small change itself or asks for human approval on the dashboard; keeps notes for next time |
| Dashboard | `dashboard/app.py` (Streamlit) | Live probability, cue/alerts, decision log, "Wrong cue" button, approval buttons, threshold change history |

Autonomy limits are enforced in code, not only in the prompt: the slow agent may change the threshold by itself only within 0.6–0.9, by at most 0.05, and only if replayed detection drops by no more than 5 percentage points. Anything else needs a human click. With no API key or no network, it keeps the current threshold and the edge keeps working.

## Results

| What | Result | Source |
|---|---|---|
| FoG episode detection (leave-one-subject-out, 10 people) | 80.6%, median 0.91 s after onset | [docs/agent_results.md](docs/agent_results.md) |
| Model size / inference per window | 70 KB / 0.02 ms (ONNX) | [docs/edge_metrics.md](docs/edge_metrics.md) |
| Sensor → decision, live over MQTT | 2–4 ms | [docs/edge_metrics.md](docs/edge_metrics.md) |
| Edge vs. simulated cloud (+800 ms) | onset → cue 1.06 s → 1.85 s; cue arrives during short (≤ 3 s) freezes 53% → 29% | [docs/cloud_latency.md](docs/cloud_latency.md) |
| False cues, people without FoG | 4.5 per 10 min with a fixed threshold (target ≤ 1, **not met**) | [docs/agent_results.md](docs/agent_results.md) |
| Feedback learning (scenario ④) | LLM raised threshold 0.80 → 0.81 on its own; wrong cues 16 → 13 per 51 min; FoG clips still pass | [scenarios/4_feedback/results.md](scenarios/4_feedback/results.md) |

Two rule-based ideas to cut false cues failed and were dropped, with the evidence kept: personal thresholds from the first minutes ([docs/calibration_results.md](docs/calibration_results.md)) and "cue only if walking in the last 5 s" ([docs/agent_results.md](docs/agent_results.md)).

## Test scenarios (agent decision logs)

| # | Clip | Expected | Result |
|---|---|---|---|
| ① | S05, 2.5 s freeze | cue → stop | Pass: detection → cue 1.5 ms, 130 bpm |
| ② | S02, 14.2 s freeze | cue → escalate → caregiver alert | Pass: escalate at 3.5 s, alert at 10.5 s |
| ③ | S04 (no FoG), 60 s of stop-and-go | **no action** | Pass: max probability 0.797, 34 `no_action` entries, 0 cues |
| ④ | S04 replayed twice + feedback | LLM tunes threshold, fewer wrong cues | Pass (uses the Claude API) |

```powershell
.venv\Scripts\python scenarios\run_scenarios.py          # ①–③, a few seconds → scenarios/results.md
.venv\Scripts\python scenarios\scenario4_feedback.py     # ④, needs ANTHROPIC_API_KEY (about $0.2)
```

## Limitations

- **Data:** 10 people from one public dataset; the "wearable" is a replay. Clips in the scenarios were also in the edge model's training data, so they check the agent's actions; performance on new people comes from the leave-one-subject-out numbers.
- **False cues:** still above target. Scenario ④ tunes and checks on the same recording of the same person, so its improvement is optimistic.
- **Smartphone:** in a live-style replay of a phone recording, the mimicked freeze was caught about 2 s after it began (one 2 s window) and the cue stopped 2 s after walking resumed, but the thigh model gave short false cues while standing still and walking (the phone's rest noise is stronger than the Daphnet sensor's, so stillness looks like a small tremble). A mimicked freeze is not a real one.
- **Cue effect:** recorded patients cannot hear our cue, so whether a tempo helps recovery cannot be tested; tempo is set from the person's cadence instead.

## Repository

```
run_demo.py   one-command demo
src/          simulator, edge_node, agent (fast layer), llm_agent (slow layer), features, train, cadence, broker, records
dashboard/    Streamlit app
scenarios/    test scenarios ①–④ with their decision logs
docs/         problem card, design, results, AI-use statement
models/       rf.onnx (used by the edge), rf.pkl
config/       user.json (threshold, read live by the edge)
```

Rebuild the model from scratch (optional, a few minutes): `.venv\Scripts\python src\train.py` then `.venv\Scripts\python src\export_onnx.py`.

Documents: [problem card](docs/problem_card.md) · [design](docs/design.md) · [AI-use statement](docs/ai_use.md) · [progress log](todo.md) (the docs are in Korean)
