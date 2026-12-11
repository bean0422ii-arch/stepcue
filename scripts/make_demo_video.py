"""60초 이하 시연 영상 만들기 (발표 슬라이드 2에 넣는 용도).

입력 (video/, 저장소에는 올리지 않음):
  scenario2.mp4   run_demo.py --scenario 2 화면 녹화 (시스템 소리 포함)
  phone_demo.mp4  run_demo.py --phone demo 화면 녹화
  experiment.mp4  휴대폰 실험을 찍은 영상 (뒤에서 촬영)
출력: video/stepcue_demo_60s.mp4 (1920x1080, 자막은 영어)

시각 맞추기 (메트로놈 소리 위치로 확인):
  phone_demo 녹화 시각 = 데이터 시각 + 11.33초 (큐 5.0/26.5/37.0/68.5초 → 소리 16.35/37.84/48.31/79.8초)
  실험 영상 시각 = 데이터 시각 - 3.2초 (가속도와 영상 움직임 상관 0.76)
  scenario2 녹화: 큐 시작 소리 22.4초 (데이터 943.985초). 강화 +3.5, 알림 +10.5, 중지 +12.5초
  다시 녹화하면 이 숫자들과 CROP만 바꾸면 된다.

실행: .venv\\Scripts\\python.exe scripts\\make_demo_video.py
"""
import shutil
import subprocess
from pathlib import Path

import imageio_ffmpeg

ROOT = Path(__file__).resolve().parents[1]
VID = ROOT / "video"
TMP = VID / "_tmp"
FF = imageio_ffmpeg.get_ffmpeg_exe()
W, H = 1920, 1080
GAIN = "volume=5"            # 녹화 소리가 작아서(최대 0.12) 키움

# 대시보드에서 쓸 영역 (녹화 해상도 기준, 브라우저 주소창·옆 메뉴·작업 표시줄 제외)
CROP_PATIENT = "crop=1880:980:550:270"
CROP_PHONE = "crop=1880:1080:550:270"     # 보호자 알림 줄이 생겨서 더 길게

SCEN_CUE = 22.4              # scenario2 녹화에서 큐 시작 소리
PHONE_OFFSET = 11.33         # 녹화 = 데이터 + 11.33
EXP_OFFSET = -3.2            # 실험 영상 = 데이터 - 3.2


def ff(args):
    r = subprocess.run([FF, "-v", "error", "-y", *args], cwd=TMP, capture_output=True, text=True,
                       encoding="utf-8", errors="ignore")
    if r.returncode:
        raise SystemExit(r.stderr)


def captions(cues, size=40, y="h-62", color="white"):
    """cues = [(시작, 끝, 문장)] → drawtext 필터들. 문장은 파일로 넘겨서 특수문자 문제를 피함."""
    out = []
    for i, (a, b, text) in enumerate(cues):
        name = f"cap_{abs(hash((a, b, text)))}.txt"
        (TMP / name).write_text(text, encoding="utf-8")
        out.append(f"drawtext=expansion=none:fontfile=font.ttf:textfile={name}:fontsize={size}:fontcolor={color}"
                   f":x=(w-text_w)/2:y={y}:enable='gte(t,{a})*lt(t,{b})'")
    return out


def label(text, x, y, size=30, color="white", font="font.ttf"):
    name = f"lab_{abs(hash((text, x, y)))}.txt"
    (TMP / name).write_text(text, encoding="utf-8")
    return f"drawtext=expansion=none:fontfile={font}:textfile={name}:fontsize={size}:fontcolor={color}:x={x}:y={y}"


def segment_patient(out):
    """① 환자 데이터 ②: 큐 6초 전부터 23.5초 (큐 +0, 강화 +3.5, 알림 +10.5, 중지 +12.5초).
    알림 줄이 생길 때 대시보드가 약 2초 늦게 그려져서, 중지 자막은 화면이 바뀌는 +13.5초부터."""
    s, d = SCEN_CUE - 6.0, 23.5
    c = lambda k: round(6.0 + k, 2)           # 큐 시작 기준 k초 → 이 구간 안의 시각
    cues = [
        (0, c(0), "Patient data (Daphnet S02) replayed in real time  →  MQTT  →  edge model"),
        (c(0), c(3.5), "Freeze detected (probability ≥ 0.8)  →  metronome cue 126 bpm"),
        (c(3.5), c(10.5), "Not recovered after 3.5 s  →  slower tempo 113 bpm + vibration"),
        (c(10.5), c(13.5), "Freeze longer than 10 s  →  caregiver alert"),
        (c(13.5), d, "Walking again  →  cue stopped"),
    ]
    vf = ",".join([
        CROP_PATIENT, f"scale=-2:930", f"pad={W}:{H}:(ow-iw)/2:65:color=0x111827", "setsar=1",
        label("1  Patient data (Daphnet dataset)", 30, 14, 34, "0xFBBF24"),
        *captions(cues),
    ])
    ff(["-ss", str(s), "-t", str(d), "-i", str(VID / "scenario2.mp4"), "-vf", vf,
        "-af", GAIN, "-r", "30", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-ar", "48000",
        "-ac", "2", out])


def segment_phone(out, title="2  My phone test (healthy person mimicking a freeze)"):
    """② 내 휴대폰 실험: 데이터 28~56초. 서기 25~35, 떨기 35~50, 걷기 50~.
    큐 37.0, 강화 40.5, 중지 52.0 (데이터 시각)."""
    a, d = 28.0, 28.0
    c = lambda t: round(t - a, 2)              # 데이터 시각 → 이 구간 안의 시각
    cues = [
        (0, c(35.0), "My own test: phone in trouser pocket (phyphox)  →  replayed through StepCue"),
        (c(35.0), c(37.0), "Mimicked freeze: trembling in place"),
        (c(37.0), c(40.5), "Detected  →  metronome cue  (+ caregiver alert: 3rd cue in 10 min)"),
        (c(40.5), c(52.0), "Still frozen  →  slower tempo 82 bpm + vibration"),
        (c(52.0), d, "Walking again  →  cue stopped 2 s later"),
    ]
    filt = ";".join([
        f"[0:v]{CROP_PHONE},scale=1330:-2,setsar=1[dash]",
        "[1:v]scale=-2:900,setsar=1,format=yuv420p[exp]",
        f"color=c=0x111827:s={W}x{H}:r=30:d={d}[bg]",
        "[bg][exp]overlay=40:85[t1]",
        "[t1][dash]overlay=570:150:shortest=1[t2]",
        "[t2]" + ",".join([
            label(title, 30, 14, 34, "0xFBBF24"),
            label("Experiment video", 40, 52, 26, "0x9CA3AF"),
            label("StepCue dashboard (live)", 570, 112, 26, "0x9CA3AF"),
            *captions(cues),
        ]) + "[v]",
    ])
    ff(["-ss", str(a + PHONE_OFFSET), "-t", str(d), "-i", str(VID / "phone_demo.mp4"),
        "-ss", str(a + EXP_OFFSET), "-t", str(d), "-i", str(VID / "experiment.mp4"),
        "-filter_complex", filt, "-map", "[v]", "-map", "0:a", "-af", GAIN,
        "-r", "30", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-ar", "48000", "-ac", "2", out])


def segment_end(out, d=4.0):
    lines = [
        ("Sensor → edge decision in 2–4 ms, works offline", 380, 44, "white"),
        ("Only summaries go to the cloud LLM agent (threshold tuning, human approval)", 470, 34, "0xD1D5DB"),
        ("Every decision is logged with its reason", 540, 34, "0xD1D5DB"),
    ]
    vf = ",".join([label("StepCue", "(w-text_w)/2", 250, 80, "0xFBBF24")] +
                  [label(t, "(w-text_w)/2", y, s, col) for t, y, s, col in lines])
    ff(["-f", "lavfi", "-i", f"color=c=0x111827:s={W}x{H}:r=30:d={d}",
        "-f", "lavfi", "-i", f"anullsrc=r=48000:cl=stereo", "-t", str(d),
        "-vf", vf, "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", out])


def main():
    TMP.mkdir(exist_ok=True)
    shutil.copy("C:/Windows/Fonts/segoeuib.ttf", TMP / "font.ttf")
    segment_patient("a.mp4")
    segment_phone("b.mp4")
    segment_end("c.mp4")
    (TMP / "list.txt").write_text("file 'a.mp4'\nfile 'b.mp4'\nfile 'c.mp4'\n", encoding="utf-8")
    out = VID / "stepcue_demo_60s.mp4"
    ff(["-f", "concat", "-safe", "0", "-i", "list.txt", "-c", "copy", "-movflags", "+faststart", str(out)])
    shutil.rmtree(TMP)
    print("완성:", out)


if __name__ == "__main__":
    main()
