"""3~5분 전체 시스템 영상 만들기 (교수님께 이메일로 제출, 자막은 영어).

입력 (video/, 저장소에는 올리지 않음)
  scenario2.mp4, phone_demo.mp4, experiment.mp4   60초 영상과 같은 녹화 (scripts/make_demo_video.py 참고)
  cap/s2, cap/s3, cap/s4                           12-11 기록: 명령을 실제로 실행하면서
      lines.json  = 터미널 출력 각 줄과 그 줄이 나온 시각(실행 후 초)
      frames/     = 대시보드 화면 (헤드리스 Chrome으로 0.25초마다 캡처, s3만)
      s2: run_demo.py --scenario 2 / s3: run_demo.py --scenario 3 / s4: scenarios\\scenario4_feedback.py (Claude API)
  터미널 장면은 이 기록을 그 시각 그대로 터미널 모양으로 그린 것 (출력 내용은 실제 그대로, 긴 줄만 자름)
출력: video/stepcue_full_system.mp4 (1920x1080)

실행: .venv\\Scripts\\python.exe scripts\\make_full_video.py
"""
import json
import shutil
import subprocess
import sys
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_demo_video as M                       # noqa: E402  (자막, 라벨, ffmpeg 실행, 휴대폰 장면을 같이 씀)

ROOT = M.ROOT
VID = M.VID
CAP = VID / "cap"
TMP = VID / "_tmp_full"
M.TMP = TMP                                       # M의 함수들이 쓰는 임시 폴더도 여기로
W, H, FPS = 1920, 1080, 30
BG = "0x111827"
YELLOW = "0xFBBF24"
ENC = ["-r", str(FPS), "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p",
       "-c:a", "aac", "-ar", "48000", "-ac", "2"]
SILENT = ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
MONO = "C:/Windows/Fonts/consola.ttf"


def ff(args):
    M.ff(args)


def lines_of(name):
    return json.loads((CAP / name / "lines.json").read_text(encoding="utf-8"))


def title_bar(text):
    return M.label(text, 30, 14, 34, YELLOW)


# ---------- 터미널 그리기 ----------
def line_color(text):
    s = text.lstrip()
    if s.startswith(">>>"):
        return (250, 204, 21)
    if s.startswith("O "):
        return (74, 222, 128)
    if s.startswith("X "):
        return (248, 113, 113)
    if s.startswith("tool:"):
        return (103, 232, 249)
    if s.startswith("→"):
        return (148, 163, 184)
    if s.startswith("[") or s.startswith("LLM"):
        return (255, 255, 255)
    return (209, 213, 219)


def render_terminal(out, w, h, dur, events, size=24, header=None):
    """events = [(나타나는 시각, 글, 종류)]. 종류 "cmd"는 프롬프트 뒤에 1.2초 동안 타자 치듯 나온다.
    화면에 다 안 들어가면 위로 밀린다(진짜 터미널처럼). 긴 JSON 줄은 한 줄로 자르고, 문장은 줄바꿈."""
    font = ImageFont.truetype(MONO, size)
    cw = font.getlength("M")
    lh = int(size * 1.32)
    top = 46 if header else 14
    cols = int((w - 36) / cw)
    rows = (h - top - 10) // lh
    events = sorted(events, key=lambda e: e[0])

    def visible(t):
        out_lines = []
        for t0, text, kind in events:
            if t0 > t:
                break
            if kind == "cmd":
                k = len(text) if t >= t0 + 1.2 else int(len(text) * (t - t0) / 1.2)
                out_lines.append(("PS stepcue> ", text[:k] + ("▌" if k < len(text) else ""), "cmd"))
                continue
            s = text.rstrip()
            if s.lstrip().startswith(("→", "tool:", "t=")) or len(s) <= cols:
                out_lines.append(("", s if len(s) <= cols else s[:cols - 1] + "…", ""))
            else:
                ind = len(s) - len(s.lstrip())
                for part in textwrap.wrap(s, cols, subsequent_indent=" " * ind):
                    out_lines.append(("", part, ""))
        return out_lines[-rows:]

    p = subprocess.Popen([M.FF, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
                          "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", str(out)],
                         stdin=subprocess.PIPE, cwd=TMP)
    last_key, buf = None, None
    for i in range(int(dur * FPS)):
        t = i / FPS
        vis = visible(t)
        key = tuple(vis)
        if key != last_key:
            img = Image.new("RGB", (w, h), (12, 12, 12))
            d = ImageDraw.Draw(img)
            if header:
                d.rectangle([0, 0, w, 36], fill=(38, 38, 38))
                d.text((14, 6), header, font=ImageFont.truetype(MONO, 20), fill=(200, 200, 200))
            y = top
            for prompt, text, kind in vis:
                x = 18
                if prompt:
                    d.text((x, y), prompt, font=font, fill=(163, 230, 53))
                    x += font.getlength(prompt)
                    d.text((x, y), text, font=font, fill=(255, 255, 255))
                else:
                    d.text((x, y), text, font=font, fill=line_color(text))
                y += lh
            buf, last_key = img.tobytes(), key
        p.stdin.write(buf)
    p.stdin.close()
    p.wait()


def remap(lines, points):
    """기록 시각 → 영상 시각 (점 사이는 직선으로). 구간마다 빠르게/느리게 보여 줄 때."""
    def f(t):
        for (a0, b0), (a1, b1) in zip(points, points[1:]):
            if t <= a1:
                return b0 + (max(t, a0) - a0) * (b1 - b0) / (a1 - a0)
        return points[-1][1] + (t - points[-1][0])
    return [(f(x["t"]), x["text"], "") for x in lines]


# ---------- 장면 ----------
def card(out, dur, items, head=None):
    """items = [(글, y, 크기, 색, 글꼴)] 가운데 정렬 카드."""
    vf = [title_bar(head)] if head else []
    vf += [M.label(t, "(w-text_w)/2", y, s, c, font) for t, y, s, c, font in items]
    ff(["-f", "lavfi", "-i", f"color=c={BG}:s={W}x{H}:r={FPS}:d={dur}", *SILENT, "-t", str(dur),
        "-vf", ",".join(vf), *ENC, out])


def scene_title(out):
    card(out, 7, [("StepCue", 300, 110, YELLOW, "font.ttf"),
                  ("An edge AI agent for freezing of gait in Parkinson's disease", 460, 48, "white", "font.ttf"),
                  ("IoT course project  ·  full system video", 560, 36, "0xD1D5DB", "font_r.ttf"),
                  ("Dataset-based demo (Daphnet recordings + my own phone test). Not a medical device.", 760, 30,
                   "0x9CA3AF", "font_r.ttf")])


def scene_problem(out):
    rows = ["Freezing of gait (FoG): the feet suddenly feel glued to the floor, a common cause of falls",
            "47% of 6,620 people with Parkinson's reported it (Macht et al., 2007)",
            "A rhythmic cue such as a metronome is a known way to help restart walking",
            "Goal: detect a freeze and start a cue within 1 s, at the person's own walking pace",
            "So the decision runs on the edge (no cloud round-trip), and it must know when NOT to cue"]
    items = [(r, 230 + i * 120, 38, "white" if i < 3 else "0xFDE68A", "font_r.ttf") for i, r in enumerate(rows)]
    card(out, 16, items, head="1  The problem")


def scene_system(out):
    s, ox, oy = 0.8, 154, 80                       # 다이어그램 2016x1165 → 1613x932
    boxes = [(47, 113, 382, 903), (480, 113, 1040, 903), (1137, 113, 1635, 903), (1733, 113, 1975, 903),
             (660, 950, 1580, 1130)]
    times = [(0, 5), (5, 10.5), (10.5, 16), (16, 19.5), (19.5, 25)]
    cues = [(0, 5, "Wearable (simulated): Daphnet recordings replayed at 64 Hz over MQTT"),
            (5, 10.5, "Edge node: 2 s windows → 10 features → RandomForest (ONNX, 70 KB). Raw data stays here"),
            (10.5, 16, "Fast agent (< 1 s, works offline): cue at own cadence, escalate, alert, or do nothing"),
            (16, 19.5, "Outputs: metronome sound, caregiver alert, dashboard with every decision"),
            (19.5, 25, "Slow agent (Claude API, after a session): tunes the threshold from \"wrong cue\" feedback")]
    draw = [f"drawbox=x={ox + int(x0 * s) - 4}:y={oy + int(y0 * s) - 4}:w={int((x1 - x0) * s) + 8}:"
            f"h={int((y1 - y0) * s) + 8}:color=0xF59E0B:t=6:enable='between(t,{a},{b})'"
            for (x0, y0, x1, y1), (a, b) in zip(boxes, times)]
    dur = 25
    filt = (f"color=c={BG}:s={W}x{H}:r={FPS}:d={dur}[bg];[0:v]scale={int(2016 * s)}:-2[d];"
            f"[bg][d]overlay={ox}:{oy}," + ",".join([title_bar("2  System"), *draw,
                                                     *M.captions(cues, 36, "h-64")]) + "[v]")
    ff(["-loop", "1", "-i", str(ROOT / "docs" / "figures" / "system_diagram.png"), *SILENT,
        "-filter_complex", filt, "-map", "[v]", "-map", "1:a", "-t", str(dur), *ENC, out])


def scene_howto(out):
    cmds = ["python -m venv .venv", ".venv\\Scripts\\pip install -r requirements.txt",
            ".venv\\Scripts\\python scripts\\download_data.py", ".venv\\Scripts\\python run_demo.py"]
    items = [("Run it: 4 commands from the README (Windows PowerShell)", 190, 42, "white", "font.ttf")]
    items += [(c, 320 + i * 80, 36, "0xA3E635" if i == 3 else "0xD1D5DB", "mono.ttf") for i, c in enumerate(cmds)]
    items += [("first three: one-time setup", 660, 30, "0x9CA3AF", "font_r.ttf"),
              ("last one starts everything: MQTT broker, edge node + agent, dashboard, real-time replay", 720, 32,
               "0xFDE68A", "font_r.ttf")]
    card("h1.mp4", 9, items, head="3  How to run")

    # 실제 실행 기록(s2)의 시작 부분: 프롬프트에 명령 → 출력은 기록 시각 그대로 (+1.5초)
    lines = [x for x in lines_of("s2") if x["t"] < 16.5]
    ev = [(0.2, ".venv\\Scripts\\python run_demo.py", "cmd")] + [(x["t"] + 1.5, x["text"], "") for x in lines]
    dur = 18
    render_terminal("h_term.mp4", 1800, 900, dur, ev, size=26, header="Windows PowerShell  —  stepcue")
    cues = [(0, 3.5, "One command starts the whole system"),
            (3.5, 7.5, "Broker → edge node + fast agent → Streamlit dashboard"),
            (7.5, dur, "Then a recorded patient clip is replayed in real time (64 Hz) to the edge over MQTT")]
    filt = (f"color=c={BG}:s={W}x{H}:r={FPS}:d={dur}[bg];[bg][0:v]overlay=60:80,"
            + ",".join([title_bar("3  How to run"), *M.captions(cues, 36, "h-64")]) + "[v]")
    ff(["-i", "h_term.mp4", *SILENT, "-filter_complex", filt, "-map", "[v]", "-map", "1:a", "-t", str(dur),
        *ENC, "h2.mp4"])
    concat(["h1.mp4", "h2.mp4"], out)


STRIP_W, STRIP_H, DASH_H = 1560, 118, 813        # 대시보드 1560x813 + 아래 터미널 띠


def scene_patient(out):
    """시나리오 ②: 기존 화면 녹화(소리 포함) + 같은 시나리오를 다시 실행한 터미널 출력(행동 줄)을 큐 시각에 맞춤."""
    pre, dur = 8.0, 26.0
    s = M.SCEN_CUE - pre
    lines = lines_of("s2")
    t_cue = next(x["t"] for x in lines if "CUE START" in x["text"])
    ev = [(x["t"] - t_cue + pre, x["text"], "") for x in lines]
    render_terminal("p_term.mp4", STRIP_W, STRIP_H, dur, ev, size=22)
    c = lambda k: round(pre + k, 2)
    cues = [(0, c(0), "Patient S02 (Daphnet) replayed in real time  →  MQTT  →  edge model"),
            (c(0), c(3.5), "Freeze detected (probability ≥ 0.8)  →  metronome cue at 126 bpm (own cadence)"),
            (c(3.5), c(10.5), "Not recovered after 3.5 s  →  slower tempo 113 bpm + vibration"),
            (c(10.5), c(13.5), "Freeze longer than 10 s  →  caregiver alert"),
            (c(13.5), dur, "Walking again  →  cue stopped. Each action is printed with its reason")]
    x0 = (W - STRIP_W) // 2
    filt = ";".join([
        f"[0:v]{M.CROP_PATIENT},scale={STRIP_W}:{DASH_H},setsar=1[d]",
        f"color=c={BG}:s={W}x{H}:r={FPS}:d={dur}[bg]",
        f"[bg][d]overlay={x0}:68[a]",
        f"[a][1:v]overlay={x0}:{68 + DASH_H + 6}," + ",".join(
            [title_bar("4  Patient data: freeze → cue → escalate → caregiver alert"),
             *M.captions(cues, 34, "h-58")]) + "[v]"])
    ff(["-ss", str(s), "-t", str(dur), "-i", str(VID / "scenario2.mp4"), "-i", "p_term.mp4",
        "-filter_complex", filt, "-map", "[v]", "-map", "0:a", "-af", M.GAIN, *ENC, out])


def scene_no_action(out):
    """시나리오 ③: 헤드리스 Chrome 캡처 + 같은 실행의 터미널 출력 (같은 시계), 1.5배속."""
    d = CAP / "s3"
    frames = json.loads((d / "frames.json").read_text(encoding="utf-8"))
    lst = [f"file '{frames[0]['file']}'", f"duration {frames[0]['t']:.3f}"]
    for a, b in zip(frames, frames[1:]):
        lst += [f"file '{a['file']}'", f"duration {b['t'] - a['t']:.3f}"]
    lst += [f"file '{frames[-1]['file']}'"]
    (d / "frames" / "list.txt").write_text("\n".join(lst) + "\n", encoding="utf-8")
    r = subprocess.run([M.FF, "-v", "error", "-y", "-f", "concat", "-i", "list.txt", "-vf", f"fps={FPS}",
                        "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", str(TMP / "s3_dash.mp4")],
                       cwd=d / "frames", capture_output=True, text=True, encoding="utf-8", errors="ignore")
    if r.returncode:
        raise SystemExit(r.stderr)
    start, end, speed = 10.0, 72.5, 1.5
    dur = round((end - start) / speed, 2)
    ev = [((x["t"] - start) / speed, x["text"], "") for x in lines_of("s3")]
    render_terminal("n_term.mp4", STRIP_W, STRIP_H, dur, ev, size=22)
    cues = [(0, 4, "A person WITHOUT freezing (S04) stopping and starting  ·  60 s replay at 1.5× speed"),
            (4, 14, "Probability climbs to 0.78: close to the 0.8 threshold, but below it"),
            (14, 29, "The agent does nothing, and logs why: \"no action … below threshold → not a freeze\""),
            (29, dur, "Whole clip: 0 cues, 34 no_action records, each with its reason")]
    x0 = (W - STRIP_W) // 2
    filt = ";".join([
        f"[0:v]trim={start}:{end},setpts=(PTS-STARTPTS)/{speed},crop={STRIP_W}:{DASH_H}:330:95[d]",
        f"color=c={BG}:s={W}x{H}:r={FPS}:d={dur}[bg]",
        f"[bg][d]overlay={x0}:68[a]",
        f"[a][1:v]overlay={x0}:{68 + DASH_H + 6}," + ",".join(
            [title_bar("5  Knowing when NOT to act"), *M.captions(cues, 34, "h-58")]) + "[v]"])
    ff(["-i", "s3_dash.mp4", "-i", "n_term.mp4", *SILENT, "-filter_complex", filt, "-map", "[v]", "-map", "2:a",
        "-t", str(dur), *ENC, out])


def scene_llm(out):
    """시나리오 ④: 실제 실행(Claude API) 터미널. 재생 구간은 빠르게, LLM 설명은 읽을 시간만큼 느리게."""
    lines = lines_of("s4")
    t_llm = next(x["t"] for x in lines if x["text"].startswith("LLM agent"))
    t_tool = next(x["t"] for x in lines if "tool:" in x["text"])
    t_status = next(x["t"] for x in lines if x["text"].startswith("LLM status"))
    t_run2 = next(x["t"] for x in lines if x["text"].startswith("[Run 2]"))
    t_end = lines[-1]["t"]
    pts = [(0, 2.0), (t_llm, 3.0), (t_tool, 8.0), (t_status, 8.0 + (t_status - t_tool)), (t_run2, 46.0),
           (t_end, 47.0)]
    ev = [(0.2, ".venv\\Scripts\\python scenarios\\scenario4_feedback.py --approve", "cmd")] + remap(lines, pts)
    dur = 54
    render_terminal("l_term.mp4", 1800, 900, dur, ev, size=21, header="Windows PowerShell  —  stepcue")
    a_set = 8.0 + (t_status - t_tool)
    cues = [(0, 6, "Run 1: a person without FoG (S04, 51 min) → 16 cues, all marked \"wrong cue\" (virtual user)"),
            (6, a_set - 4, "Claude (Sonnet) gets log summaries + feedback only (never raw data) and calls tools"),
            (a_set - 4, a_set, "It replays 5 thresholds, then applies a small change by itself: 0.80 → 0.81"),
            (a_set, 46, "Why: wrong cues sit just above 0.80; 0.82 would lose 6.8 pp of detection (limit 5 pp)"),
            (46, dur, "Run 2: wrong cues 16 → 13  ·  the two FoG clips still pass. Bigger changes need human approval")]
    filt = (f"color=c={BG}:s={W}x{H}:r={FPS}:d={dur}[bg];[bg][0:v]overlay=60:80,"
            + ",".join([title_bar("6  Learning from feedback: the slow LLM agent"), *M.captions(cues, 34, "h-64")])
            + "[v]")
    ff(["-i", "l_term.mp4", *SILENT, "-filter_complex", filt, "-map", "[v]", "-map", "1:a", "-t", str(dur),
        *ENC, out])


def scene_output(out):
    """결정 로그 파일(실제 내용) + 결과 카드."""
    recs = [json.loads(x) for x in (ROOT / "logs" / "decisions.jsonl").read_text(encoding="utf-8").splitlines()]
    acts = [r for r in recs if r.get("source") == "S02R01" and r["action"] != "no_action"][-4:]
    keep = ["t", "action", "bpm", "vibrate", "prob_avg", "threshold", "walking", "cadence", "reason"]
    ev = [(0.2, "Get-Content logs\\decisions.jsonl -Tail 4", "cmd")]
    ev += [(1.8 + 0.15 * i, json.dumps({k: r[k] for k in keep if k in r}, ensure_ascii=False) + " ", "")
           for i, r in enumerate(acts)]
    for i in range(len(ev) - 1, 1, -1):                # 기록 사이에 빈 줄
        ev.insert(i, (ev[i][0] - 0.01, "", ""))
    dur = 13
    render_terminal("o_term.mp4", 1800, 900, dur, ev, size=26, header="Windows PowerShell  —  stepcue")
    cues = [(0, dur, "Final output: every decision is logged with its inputs and reason (logs/decisions.jsonl)")]
    filt = (f"color=c={BG}:s={W}x{H}:r={FPS}:d={dur}[bg];[bg][0:v]overlay=60:80,"
            + ",".join([title_bar("8  Final output"), *M.captions(cues, 34, "h-64")]) + "[v]")
    ff(["-i", "o_term.mp4", *SILENT, "-filter_complex", filt, "-map", "[v]", "-map", "1:a", "-t", str(dur),
        *ENC, "o1.mp4"])

    rows = [("FoG episode detection (leave-one-subject-out, 10 people)", "80.6%, median 0.91 s after onset"),
            ("Model size / inference per window (ONNX)", "70 KB / 0.02 ms (0.08 ms with features)"),
            ("Sensor → decision, live over MQTT", "2–4 ms"),
            ("Edge vs. simulated cloud (+800 ms)", "short-freeze cues in time 53% → 29%"),
            ("Test scenarios 1–4 (cue, escalate + alert, no action, feedback)", "all pass"),
            ("False cues, people without FoG", "4.5 per 10 min (target ≤ 1: NOT met)")]
    items = [("Results", 120, 56, YELLOW, "font.ttf")]
    for i, (k, v) in enumerate(rows):
        y = 250 + i * 95
        items += [(k, y, 32, "0xD1D5DB", "font_r.ttf"), (v, y + 40, 34, "0xF87171" if "NOT" in v else "white",
                                                         "font.ttf")]
    card("o2.mp4", 12, items, head="8  Final output")
    concat(["o1.mp4", "o2.mp4"], out)


def scene_end(out):
    lim = ["10 people from one public dataset; the \"wearable\" is a replay",
           "False cues still above target; the LLM tuning was checked on the same recording (optimistic)",
           "Phone test: a healthy person mimicking a freeze, one sensor, short false cues",
           "Recorded patients cannot hear the cue, so its effect on recovery is not tested"]
    items = [("Limitations", 150, 52, YELLOW, "font.ttf")]
    items += [(t, 260 + i * 80, 34, "white", "font_r.ttf") for i, t in enumerate(lim)]
    items += [("Next: test with real users and a wearable device, and reduce false cues", 640, 36, "0xFDE68A",
               "font_r.ttf"),
              ("StepCue", 800, 64, YELLOW, "font.ttf"),
              ("github.com/bean0422ii-arch/stepcue", 890, 36, "0xD1D5DB", "mono.ttf")]
    card(out, 14, items)


def concat(parts, out):
    (TMP / "cat.txt").write_text("".join(f"file '{p}'\n" for p in parts), encoding="utf-8")
    ff(["-f", "concat", "-safe", "0", "-i", "cat.txt", "-c", "copy", out])


def main():
    TMP.mkdir(exist_ok=True)
    shutil.copy("C:/Windows/Fonts/segoeuib.ttf", TMP / "font.ttf")
    shutil.copy("C:/Windows/Fonts/segoeui.ttf", TMP / "font_r.ttf")
    shutil.copy(MONO, TMP / "mono.ttf")
    only = sys.argv[1:]                                 # 장면 이름을 주면 그것만 다시 만듦 (확인용)
    scenes = [("01_title", scene_title), ("02_problem", scene_problem), ("03_system", scene_system),
              ("04_howto", scene_howto), ("05_patient", scene_patient), ("06_noaction", scene_no_action),
              ("07_llm", scene_llm),
              ("08_phone", lambda o: M.segment_phone(o, "7  My phone test (healthy person mimicking a freeze)")),
              ("09_output", scene_output), ("10_end", scene_end)]
    for name, fn in scenes:
        if not only or name in only:
            print("장면", name, flush=True)
            fn(f"{name}.mp4")
    if only:
        return
    (TMP / "list.txt").write_text("".join(f"file '{n}.mp4'\n" for n, _ in scenes), encoding="utf-8")
    out = VID / "stepcue_full_system.mp4"
    # 장면마다 인코딩 설정은 같지만 휴대폰 장면(M)의 오디오·화질 설정이 달라서 한 번 다시 인코딩
    ff(["-f", "concat", "-safe", "0", "-i", "list.txt", *ENC, "-movflags", "+faststart", str(out)])
    print("완성:", out)


if __name__ == "__main__":
    main()
