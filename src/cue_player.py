"""15주차: 환자 기기 역할 - 노트북 스피커로 메트로놈 큐를 실제 소리로 낸다.

`stepcue/action`을 구독해서 에이전트의 행동을 소리로 바꾼다 (다이어그램의 Outputs → Patient).
  cue_start          메트로놈 시작: bpm 템포로 높은 "틱" (1000 Hz, 60 ms)
  cue_escalate       템포를 낮춘 값으로 바꾸고, 진동 대신 낮고 긴 "웅" 소리 (500 Hz, 120 ms)
  cue_stop           메트로놈 멈춤
  notify_caregiver   보호자 알림음 3번 (메트로놈과 별도로 한 번만)

원시 센서 데이터는 받지 않는다. 엣지에서 나온 "행동" 메시지만 받는다.
나중에 폰에서 울리게 하려면 이 프로그램만 폰 쪽으로 옮기면 된다(같은 토픽 구독).

실행: .venv\\Scripts\\python.exe src\\cue_player.py   (브로커 먼저 실행, Ctrl+C로 종료)
      run_demo.py가 자동으로 같이 켠다 (--no-sound로 끄기)
Windows 전용(winsound, 표준 라이브러리).
"""
import json
import threading
import time
import winsound

from mqtt_common import TOPIC_ACTION, connect

TICK = (1000, 60)           # 보통 큐: 주파수 Hz, 길이 ms
BUZZ = (500, 120)           # 강화 큐: 진동을 소리로 표현
ALERT = [(1500, 150), (1100, 150), (1500, 250)]


class CuePlayer:
    def __init__(self):
        self.bpm = None                     # None이면 꺼짐
        self.vibrate = False
        self.lock = threading.Lock()
        threading.Thread(target=self._loop, daemon=True).start()

    def _loop(self):
        while True:
            with self.lock:
                bpm, vib = self.bpm, self.vibrate
            if not bpm:
                time.sleep(0.05)
                continue
            t0 = time.perf_counter()
            winsound.Beep(*(BUZZ if vib else TICK))          # 소리가 끝날 때까지 기다림
            time.sleep(max(0.0, 60 / bpm - (time.perf_counter() - t0)))

    def on_action(self, a: dict):
        act = a.get("action")
        with self.lock:
            if act in ("cue_start", "cue_escalate"):
                self.bpm, self.vibrate = a.get("bpm") or self.bpm, bool(a.get("vibrate"))
            elif act == "cue_stop":
                self.bpm, self.vibrate = None, False
        if act == "notify_caregiver":
            threading.Thread(target=lambda: [winsound.Beep(*b) for b in ALERT], daemon=True).start()
        if act in ("cue_start", "cue_escalate", "cue_stop", "notify_caregiver"):
            state = f"{self.bpm}bpm{' +진동' if self.vibrate else ''}" if self.bpm else "꺼짐"
            print(f"[소리] {act:<17} → 메트로놈 {state}", flush=True)


def main():
    player = CuePlayer()
    client = connect("cue-player")
    client.on_message = lambda cl, ud, msg: player.on_action(json.loads(msg.payload))
    client.subscribe(TOPIC_ACTION)
    print(f"큐 플레이어 실행 중: {TOPIC_ACTION} 구독 (Ctrl+C로 종료)", flush=True)
    try:
        while True:
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        client.disconnect()
        client.loop_stop()


if __name__ == "__main__":
    main()
