"""StepCue 데모를 명령 하나로 실행한다 (README 명령 4개 이내를 위해).

하는 일
  1. MQTT 브로커: 127.0.0.1:1883에 브로커가 없으면 src/broker.py를 켠다 (이미 Mosquitto가 있으면 그것을 씀)
  2. 엣지 노드 + 빠른 층 에이전트(src/edge_node.py)를 켠다
  3. 대시보드(dashboard/app.py, Streamlit)를 켜고 브라우저로 http://localhost:8501 을 연다
  (+) 큐 플레이어(src/cue_player.py): 에이전트의 큐를 노트북 스피커 메트로놈 소리로 낸다 (--no-sound로 끔)
  4. 고른 시나리오 구간을 실시간(64Hz)으로 재생한다. 에이전트의 행동은 이 창에도 출력한다
  재생이 끝나도 대시보드는 그대로 떠 있다(버튼을 눌러 볼 수 있음). Ctrl+C를 누르면 모두 끈다.

실행: .venv\\Scripts\\python.exe run_demo.py              (시나리오 ②: 긴 동결 → 큐 강화 → 보호자 알림)
      .venv\\Scripts\\python.exe run_demo.py --scenario 1  (① 짧은 동결 → 큐 → 중지)
      .venv\\Scripts\\python.exe run_demo.py --scenario 3  (③ 동결 없는 사람 → 행동하지 않음)
      .venv\\Scripts\\python.exe run_demo.py --phone demo  (15주차: 내 스마트폰 녹화, 허벅지 1개 모델로 자동 전환)
          먼저 scripts\\import_phone.py로 변환. 녹화: 걷기 → 서기 → 모방 동결(떨기) 36~52초 → 걷기
각 프로그램의 출력: logs/demo_broker.log, logs/demo_edge.log, logs/demo_dashboard.log
"""
import argparse
import json
import os
import socket
import subprocess
import sys
import time
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from mqtt_common import HOST, PORT, TOPIC_ACTION, connect   # noqa: E402

PY = sys.executable
LOGS = ROOT / "logs"
DASH_PORT = 8501
# scenarios/run_scenarios.py의 SCENARIOS와 같은 구간
SEGMENTS = {1: ("S05", "R01", 686, 27, "① 짧은 동결 → 큐 → 회복 → 중지"),
            2: ("S02", "R01", 936, 28, "② 긴 동결 → 큐 강화 → 보호자 알림"),
            3: ("S04", "R01", 1345, 60, "③ 동결 없는 사람이 걷다 서기 반복 → 행동하지 않음")}
ACTION_TEXT = {"cue_start": "큐 시작", "cue_escalate": "큐 강화", "cue_stop": "큐 중지",
               "notify_caregiver": "보호자 알림"}


def port_open(port: int) -> bool:
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex((HOST, port)) == 0


def wait_for(check, timeout: float, what: str):
    t0 = time.time()
    while time.time() - t0 < timeout:
        if check():
            return
        time.sleep(0.3)
    raise SystemExit(f"{what}이(가) {timeout:.0f}초 안에 준비되지 않았습니다. logs/demo_*.log를 확인하세요.")


def start(name: str, args: list[str]) -> subprocess.Popen:
    """백그라운드로 실행하고 출력은 logs/demo_<name>.log에 남긴다."""
    log = open(LOGS / f"demo_{name}.log", "w", encoding="utf-8")
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUNBUFFERED": "1"}
    return subprocess.Popen(args, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, env=env)


def main():
    ap = argparse.ArgumentParser(description="StepCue 데모 (브로커 + 엣지 + 대시보드 + 재생)")
    ap.add_argument("--scenario", type=int, choices=[1, 2, 3], default=2)
    ap.add_argument("--no-browser", action="store_true", help="브라우저를 자동으로 열지 않음")
    ap.add_argument("--no-sound", action="store_true", help="노트북 스피커 메트로놈(src/cue_player.py)을 켜지 않음")
    ap.add_argument("--sensor", choices=["all", "thigh"], default="all",
                    help="all: 3센서 모델(기본) / thigh: 허벅지 1개 모델 (스마트폰 시연용)")
    ap.add_argument("--phone", help="스마트폰 녹화 재생(walk, stand, freeze, demo). 허벅지 모델로 자동 전환")
    ap.add_argument("--start", type=float, default=0.0, help="--phone 재생 시작 시각(초)")
    ap.add_argument("--duration", type=float, default=0.0, help="--phone 재생 길이(초), 0이면 끝까지")
    ap.add_argument("--once", action="store_true", help="재생이 끝나면 바로 모두 종료 (시험용)")
    a = ap.parse_args()
    sys.stdout.reconfigure(errors="replace")
    if a.phone:
        a.sensor = "thigh"          # 폰 = 바지 주머니 = 허벅지 센서 1개
        if not (ROOT / "data" / "raw" / "phone" / f"{a.phone}_64hz.csv").exists():
            raise SystemExit(f"폰 녹화가 없습니다: data/raw/phone/{a.phone}_64hz.csv "
                             "(먼저 실행: .venv\\Scripts\\python.exe scripts\\import_phone.py)")
    elif not (ROOT / "data" / "raw" / "dataset_fog_release").exists():
        raise SystemExit("데이터가 없습니다. 먼저 실행: .venv\\Scripts\\python.exe scripts\\download_data.py")
    LOGS.mkdir(exist_ok=True)
    procs = []
    try:
        if port_open(PORT):
            print(f"[1/4] MQTT 브로커: {HOST}:{PORT}에 이미 실행 중인 브로커를 사용", flush=True)
        else:
            procs.append(start("broker", [PY, "src/broker.py"]))
            wait_for(lambda: port_open(PORT), 15, "MQTT 브로커")
            print(f"[1/4] MQTT 브로커 시작: {HOST}:{PORT}", flush=True)

        procs.append(start("edge", [PY, "src/edge_node.py", "--sensor", a.sensor]))
        edge_log = LOGS / "demo_edge.log"
        wait_for(lambda: "구독" in edge_log.read_text(encoding="utf-8", errors="ignore"), 60, "엣지 노드")
        model = "models/rf.onnx, 3센서" if a.sensor == "all" else "models/rf_thigh.onnx, 허벅지 1개"
        print(f"[2/4] 엣지 노드 + 에이전트 시작 (모델 {model}, 설정 config/user.json)", flush=True)
        if not a.no_sound:
            procs.append(start("sound", [PY, "src/cue_player.py"]))
            print("      큐 플레이어 시작: 노트북 스피커로 메트로놈 (끄려면 --no-sound)", flush=True)

        if port_open(DASH_PORT):
            print(f"[3/4] 대시보드가 이미 실행 중: http://localhost:{DASH_PORT}", flush=True)
        else:
            procs.append(start("dashboard", [PY, "-m", "streamlit", "run", "dashboard/app.py",
                                             "--server.headless", "true", "--server.port", str(DASH_PORT),
                                             "--server.address", "localhost",
                                             "--browser.gatherUsageStats", "false"]))
            wait_for(lambda: port_open(DASH_PORT), 60, "대시보드")
            print(f"[3/4] 대시보드 시작: http://localhost:{DASH_PORT}", flush=True)
        if not a.no_browser:
            webbrowser.open(f"http://localhost:{DASH_PORT}")
        time.sleep(4)                                   # 대시보드가 MQTT에 붙을 시간

        def on_action(client, userdata, msg):
            d = json.loads(msg.payload)
            if d["action"] in ACTION_TEXT:
                bpm = f" {d['bpm']}bpm" if d.get("bpm") else ""
                print(f"    >>> [{ACTION_TEXT[d['action']]}{bpm}{' +진동' if d.get('vibrate') else ''}] "
                      f"{d['reason']}", flush=True)
        watcher = connect("demo-watch")
        watcher.on_message = on_action
        watcher.subscribe(TOPIC_ACTION)

        if a.phone:
            print(f"[4/4] 재생: 스마트폰 녹화 {a.phone} (허벅지 1개, 실시간)", flush=True)
            sim = ["--phone", a.phone, "--start", str(a.start), "--duration", str(a.duration)]
        else:
            subj, run, st, dur, title = SEGMENTS[a.scenario]
            print(f"[4/4] 재생: {title}  ({subj} {run} {st}~{st + dur}초, 실시간)", flush=True)
            sim = ["--subject", subj, "--run", run, "--start", str(st), "--duration", str(dur)]
        subprocess.run([PY, "src/simulator.py", *sim, "--mqtt"], cwd=ROOT,
                       env={**os.environ, "PYTHONIOENCODING": "utf-8"})
        time.sleep(1.5)
        watcher.disconnect()
        watcher.loop_stop()
        if a.once:
            return
        print(f"\n재생 끝. 대시보드(http://localhost:{DASH_PORT})는 계속 떠 있습니다. "
              "Ctrl+C를 누르면 모두 종료합니다.", flush=True)
        while all(p.poll() is None for p in procs):
            time.sleep(1)
        print("백그라운드 프로그램 하나가 멈췄습니다. logs/demo_*.log를 확인하세요.")
    except KeyboardInterrupt:
        print("\n종료합니다.")
    finally:
        for p in procs:
            p.terminate()
        for p in procs:
            try:
                p.wait(timeout=5)
            except subprocess.TimeoutExpired:
                p.kill()


if __name__ == "__main__":
    main()
