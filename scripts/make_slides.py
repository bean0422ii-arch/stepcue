"""발표 슬라이드 3장 만들기: 교수님 템플릿(IoT-Project-Presentation-Template.pptx)의 [괄호]를 채운다.

- 템플릿 안내대로 채운 글자는 어두운 색으로 바꾼다. 이름·학번만 [괄호]로 남겨 두고 직접 넣는다
  (개인 정보는 저장소와 AI가 만든 파일에 넣지 않음).
- 슬라이드 2의 점선 상자 자리에 video/stepcue_demo_60s.mp4를 넣는다 (make_demo_video.py로 먼저 생성).
- 출력: presentation/StepCue_slides.pptx (저장소에는 올리지 않음)

실행: python-pptx가 필요하다 (pip install python-pptx). 프로젝트 requirements에는 넣지 않았다.
"""
import copy
import subprocess
from pathlib import Path

from pptx import Presentation
from pptx.util import Emu

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "IoT-Project-Presentation-Template.pptx"
VIDEO = ROOT / "video" / "stepcue_demo_60s.mp4"
OUT = ROOT / "presentation" / "StepCue_slides.pptx"

A = "http://schemas.openxmlformats.org/drawingml/2006/main"
DARK, BODY, MUTED, ACCENT = "1F2A37", "3A4651", "5B6670", "B85420"

TEAM = "StepCue"
TITLE = "StepCue"
FOOTER_TITLE = "Freezing-of-gait cue agent"
DATE = "14 December 2026"


# ---------- 도우미 ----------
def shape(slide, name):
    for s in slide.shapes:
        if s.name == name:
            return s
    raise KeyError(name)


def remove(slide, *names):
    for n in names:
        el = shape(slide, n)._element
        el.getparent().remove(el)


def set_color(rpr, color):
    for c in rpr.iter(f"{{{A}}}srgbClr"):
        c.set("val", color)
        for alpha in list(c):
            c.remove(alpha)


def fill(slide, name, paras, space_after=None):
    """paras = [[(글자, 굵게?, 색), ...], ...] 한 문단에 run 여러 개. 굵게=None이면 템플릿 그대로.
    템플릿 상자의 첫 문단·첫 run 서식(글꼴, 크기, 줄 간격)을 복사해서 쓴다."""
    sp = shape(slide, name)
    body = sp.text_frame._txBody
    ps = body.findall(f"{{{A}}}p")
    p_tpl = copy.deepcopy(ps[0])
    r_tpl = copy.deepcopy(p_tpl.find(f"{{{A}}}r"))
    for p in ps:
        body.remove(p)
    for runs in paras:
        p = copy.deepcopy(p_tpl)
        for r in p.findall(f"{{{A}}}r"):
            p.remove(r)
        end = p.find(f"{{{A}}}endParaRPr")
        if space_after is not None:
            ppr = p.find(f"{{{A}}}pPr")
            spc = ppr.makeelement(f"{{{A}}}spcAft", {})
            spc.append(spc.makeelement(f"{{{A}}}spcPts", {"val": str(int(space_after * 100))}))
            ppr.insert(1, spc)                       # lnSpc 다음 (스키마 순서: lnSpc, spcBef, spcAft, bu*)
        for text, bold, color in runs:
            r = copy.deepcopy(r_tpl)
            rpr = r.find(f"{{{A}}}rPr")
            if bold:
                rpr.set("b", "1")
            elif bold is False and "b" in rpr.attrib:
                del rpr.attrib["b"]
            set_color(rpr, color)
            r.find(f"{{{A}}}t").text = text
            if end is not None:
                end.addprevious(r)
            else:
                p.append(r)
        body.append(p)
    return sp


def label(lab, text, color=BODY):
    return [(lab, True, BODY), (" ", False, BODY), (text, False, color)]


def move(slide, name, dy=0, h=None):
    sp = shape(slide, name)
    sp.top = Emu(sp.top + dy)
    if h is not None:
        sp.height = Emu(h)


def footer(slide, name):
    fill(slide, name, [[("Internet of Things (IoT) · ", False, MUTED), (f"Team {TEAM}", False, MUTED),
                        (" · ", False, MUTED), (FOOTER_TITLE, False, MUTED)]])


def notes(slide, text):
    slide.notes_slide.notes_text_frame.text = text


# ---------- 슬라이드 1: 팀과 문제 ----------
def slide1(s):
    fill(s, "Text 5", [[(TITLE, None, DARK)]])
    fill(s, "Text 6", [[("Detects freezing of gait in Parkinson's on the edge and starts a metronome cue "
                         "at the person's own pace", False, BODY)]])
    fill(s, "Text 9", [label("Team name:", TEAM)])
    fill(s, "Text 10", [label("Type:", "Solo")])
    fill(s, "Text 11", [label("Members:", "[Full name · Student ID]", ACCENT)])     # 직접 입력

    fill(s, "Text 14", [
        label("Who is the user?", "A person with Parkinson's disease who walks alone at home, "
                                  "and their caregiver."),
        label("What is the problem?", "While walking, the feet suddenly feel glued to the floor "
                                      "(freezing of gait), a common cause of falls. A rhythm cue helps them "
                                      "restart, but only if it comes at once; a cue when they stopped on "
                                      "purpose is just noise."),
        label("Why it matters:", "about half of people with Parkinson's report freezing "
                                 "(47% of 6,620 patients; Macht et al., Movement Disorders, 2007)."),
    ], space_after=6)
    remove(s, "Text 15", "Text 16")
    move(s, "Text 14", h=Emu(2000000))
    for card in ("Shape 7", "Shape 12"):
        move(s, card, h=Emu(2400000))
    fill(s, "Text 17", [[("Internet of Things (IoT) · Week 15 final presentation · ", False, MUTED),
                         (DATE, False, MUTED)]])
    notes(s, "About 40 seconds.\n"
             "Hi, I'm [name]. My solo project is StepCue.\n"
             "People with Parkinson's often freeze while walking: the feet feel glued to the floor, and this "
             "is a common cause of falls. About half of patients report it.\n"
             "A metronome beat helps them start walking again, but only if it comes right away, at their own "
             "pace. And if the person just stopped on purpose, a beep is only noise, so the system must also "
             "know when not to act.\n"
             "StepCue detects the freeze on the edge device and starts the cue within a second.")


# ---------- 슬라이드 2: 시스템과 데모 ----------
def slide2(s):
    boxes = {"Text 8": "Daphnet · 64 Hz IMU", "Text 11": "stepcue/imu → event",
             "Text 14": "Random Forest, ONNX", "Text 17": "Edge rules + Claude",
             "Text 20": "Metronome + alert"}
    for n, t in boxes.items():
        fill(s, n, [[(t, False, BODY)]])

    fill(s, "Text 23", [
        label("Dataset:", "Daphnet Freezing of Gait (UCI): 10 patients, 3 accelerometers at 64 Hz, "
                          "237 freezes. Plus one phone recording of my own."),
        label("AI model in the agent:", "a rule agent on the edge decides in 2–4 ms, even offline; "
                                        "Claude Sonnet 5.5 reviews each session from log summaries."),
        label("Agent tools:", "get_log_summary, get_feedback, simulate_threshold, set_threshold, "
                              "request_approval, update_memory."),
        label("When a human decides:", "a threshold change over 0.05, outside 0.6–0.9, or one that "
                                       "lowers replay detection by more than 5 points."),
    ], space_after=5)
    remove(s, "Text 24", "Text 25", "Text 26")
    move(s, "Text 23", h=Emu(2000000))

    box = shape(s, "Shape 27")
    x, y, w, h = box.left, box.top, box.width, box.height
    remove(s, "Shape 27", "Image 10", "Text 28", "Text 29")
    poster = OUT.parent / "poster.png"
    subprocess.run([ffmpeg(), "-v", "error", "-y", "-ss", "9.5", "-i", str(VIDEO), "-frames:v", "1",
                    "-vf", "scale=1280:-2", str(poster)], check=True)
    vh = int(w * 9 / 16)                                # 16:9로 상자 안 가운데
    s.shapes.add_movie(str(VIDEO), x, y + (h - vh) // 2, w, vh,
                       poster_frame_image=str(poster), mime_type="video/mp4")
    poster.unlink()
    footer(s, "Text 30")
    notes(s, "About 90 seconds: 30 s on the pipeline, then the 55 s video.\n"
             "Data: the Daphnet dataset, three body-worn accelerometers at 64 Hz, replayed in real time. "
             "MQTT carries the raw signal to the edge node. The detector is a small Random Forest in ONNX, "
             "70 KB, under 0.1 ms per window.\n"
             "The agent has two layers. The fast layer runs on the edge: it starts the cue at the person's "
             "own walking pace, slows it and adds vibration if they don't recover in 3 seconds, alerts the "
             "caregiver after 10 seconds, and logs 'no action' with a reason when the probability is close "
             "but not enough. The slow layer is Claude Sonnet: after a session it reads only log summaries "
             "and 'wrong cue' feedback, tests a new threshold by replay, and either applies a small change "
             "or asks a human to approve.\n"
             "[Play video] First, a patient from the dataset: freeze detected, cue, slower tempo with "
             "vibration, caregiver alert, stop. Second, my own test: phone in my trouser pocket, I imitate "
             "a freeze, and the same system reacts.")


# ---------- 슬라이드 3: 결과 ----------
def slide3(s):
    grow = 160000                                      # 1행 카드를 늘린 만큼 2행을 내림
    fill(s, "Text 8", [[("80.6 %", None, DARK)]])
    fill(s, "Text 9", [[("of 237 freezes detected, median 0.91 s after onset "
                         "(leave-one-patient-out test on all 10 Daphnet patients)", False, BODY)]])
    move(s, "Text 9", h=Emu(480000))
    fill(s, "Text 12", [[("Too many false cues: 4.5 per 10 min for the two patients who never freeze "
                          "(goal: at most 1). The LLM's feedback tuning (threshold 0.80 → 0.81) cut wrong "
                          "cues only from 16 to 13. One phone sensor alone also gives short false cues "
                          "while standing still.", False, BODY)]])
    move(s, "Text 12", h=Emu(1000000))
    fill(s, "Text 15", [[("Claude proposed a tempo-learning bandit as the core feature. When I asked how "
                          "we would test it on recorded data, the answer was: we can't, because recorded "
                          "patients never hear our cue. I replaced it with a tempo set from the person's "
                          "own walking pace.", False, BODY)]])
    move(s, "Text 15", h=Emu(1000000))
    fill(s, "Text 18", [[("[Full name]", False, ACCENT), (": all parts (solo): data, model, edge node, "
                                                           "both agents, dashboard, tests", False, BODY)]])
    move(s, "Text 18", h=Emu(480000))
    remove(s, "Text 19", "Text 20")
    fill(s, "Text 21", [[("Next step:", True, DARK), (" ", False, DARK),
                         ("stream the phone live over MQTT and test with more people to bring false cues down",
                          False, DARK)]])
    for n in ("Shape 6", "Shape 10"):
        move(s, n, h=Emu(1494631 + grow))
    for n in ("Shape 13", "Shape 16"):
        move(s, n, dy=grow, h=Emu(1494631 + grow))
    for n in ("Text 14", "Text 15", "Text 17", "Text 18"):
        move(s, n, dy=grow)
    move(s, "Text 21", dy=2 * grow - 47000)
    footer(s, "Text 22")
    notes(s, "About 50 seconds.\n"
             "Result: in a leave-one-patient-out test, StepCue caught 80.6% of the 237 freezes, with a "
             "median delay of 0.91 seconds, and the edge decides in 2 to 4 ms.\n"
             "Limitation: false cues are still too frequent, 4.5 per 10 minutes for the two patients who never "
             "freeze; my goal was one. Feedback tuning helped only a little.\n"
             "What the AI got wrong: Claude suggested learning the best tempo with a bandit, but recorded "
             "patients can't hear our cue, so it could never be tested. I dropped it and used the person's "
             "own walking pace.\n"
             "I did all parts myself. Next, I want to stream the phone live and test with more people. "
             "Thank you.")


def ffmpeg():
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        return "ffmpeg"


def main():
    if not VIDEO.exists():
        raise SystemExit(f"영상이 없습니다: {VIDEO} (scripts/make_demo_video.py 먼저 실행)")
    OUT.parent.mkdir(exist_ok=True)
    prs = Presentation(TEMPLATE)
    s1, s2, s3 = prs.slides
    slide1(s1)
    slide2(s2)
    slide3(s3)
    prs.save(OUT)
    print("완성:", OUT)


if __name__ == "__main__":
    main()
