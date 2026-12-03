"""StepCue 시스템 다이어그램 생성.

실행: .venv\\Scripts\\python.exe scripts\\make_diagram.py
결과: docs/figures/system_diagram.png, docs/figures/system_diagram.svg
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

OUT = Path(__file__).resolve().parents[1] / "docs" / "figures"

# 파스텔 팔레트: (배경, 테두리)
WEAR = ("#E3F0FB", "#5B8DB8")
EDGE = ("#E6F4EA", "#4E9A6B")
AGENT = ("#FFF1E0", "#D08A3C")
OUTP = ("#F1E8F7", "#8E6BB0")
LLM = ("#FDF3E7", "#B5651D")
INK = "#2B2B2B"
SUB = "#5F5F5F"


def box(ax, x, y, w, h, colors, title=None, body=None, *, title_size=11,
        body_size=8.6, dashed=False, lw=1.4, radius=0.18, z=2, fill=None):
    face, edge = colors
    ax.add_patch(FancyBboxPatch((x, y), w, h,
                                boxstyle=f"round,pad=0,rounding_size={radius}",
                                fc=fill or face, ec=edge, lw=lw,
                                ls=(0, (4, 3)) if dashed else "-", zorder=z))
    if title and body:
        ax.text(x + w / 2, y + h - 0.28, title, ha="center", va="top",
                fontsize=title_size, weight="bold", color=INK, zorder=z + 1)
        ax.text(x + w / 2, y + h - 0.66, body, ha="center", va="top",
                fontsize=body_size, color=SUB, linespacing=1.35, zorder=z + 1)
    elif title:
        ax.text(x + w / 2, y + h / 2, title, ha="center", va="center",
                fontsize=title_size, weight="bold", color=INK, zorder=z + 1)


def group(ax, x, y, w, h, colors, label, cisco=None):
    face, edge = colors
    ax.add_patch(FancyBboxPatch((x, y), w, h,
                                boxstyle="round,pad=0,rounding_size=0.3",
                                fc=face, ec=edge, lw=1.8, zorder=1, alpha=0.55))
    ax.text(x + 0.2, y + h - 0.18, label, ha="left", va="top",
            fontsize=12.5, weight="bold", color=edge, zorder=2)
    if cisco:                                  # Cisco IoT 참조 모델 계층
        ax.text(x + 0.2, y + h - 0.58, cisco, ha="left", va="top",
                fontsize=8, style="italic", color=edge, zorder=2)


def arrow(ax, p, q, color=INK, label=None, label_xy=None, dashed=False,
          lw=1.6, rad=0.0, label_color=None, fs=8.6):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle="-|>", mutation_scale=14,
                                 color=color, lw=lw,
                                 ls=(0, (4, 3)) if dashed else "-",
                                 connectionstyle=f"arc3,rad={rad}", zorder=4))
    if label:
        lx, ly = label_xy or ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2 + 0.22)
        ax.text(lx, ly, label, ha="center", va="bottom", fontsize=fs,
                family="monospace", color=label_color or color, zorder=5,
                bbox=dict(fc="white", ec="none", pad=1.2))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    plt.rcParams["font.family"] = "DejaVu Sans"
    fig, ax = plt.subplots(figsize=(16, 9.2))
    ax.set_xlim(0, 16)
    ax.set_ylim(0, 9.2)
    ax.axis("off")
    fig.patch.set_facecolor("white")

    ax.text(8, 9.0, "StepCue: Edge AI Agent for Freezing-of-Gait Cueing",
            ha="center", va="center", fontsize=16, weight="bold", color=INK)
    ax.text(8, 8.63, "all links: MQTT over a local broker (Cisco L2)  ·  "
            "raw sensor data stays on the edge, only events go out",
            ha="center", va="center", fontsize=9.5, color=SUB)

    # ── 1. Wearable (simulated) ─────────────────────────────
    group(ax, 0.25, 2.0, 2.7, 6.4, WEAR, "Wearable (sim)", "Cisco L1 · physical devices")
    box(ax, 0.45, 4.9, 2.3, 2.0, WEAR, "Daphnet replay",
        "3 accelerometers\nankle · thigh · trunk\n64 Hz, 10 subjects", fill="white")
    box(ax, 0.45, 2.3, 2.3, 2.2, WEAR, "Real-time simulator",
        "recorded data\nreplayed at 64 Hz\nas if live", title_size=10,
        fill="white")
    arrow(ax, (1.6, 4.9), (1.6, 4.5))

    # ── 2. Edge node ─────────────────────────────────────────
    group(ax, 3.75, 2.0, 4.5, 6.4, EDGE, "Edge node (laptop)", "Cisco L3 · edge (fog) computing")
    box(ax, 4.05, 5.85, 3.9, 1.0, EDGE, "Windowing",
        "2 s window (128 samples) · 0.5 s hop", fill="white")
    # 왼쪽 줄: 특징 → 모델 / 오른쪽 줄: 걸음 속도 → 이벤트
    box(ax, 4.05, 4.15, 2.55, 1.4, EDGE, fill="white")
    ax.text(5.325, 4.83, r"$FI=\log\,\dfrac{P_{3-8\,Hz}}{P_{0.5-3\,Hz}}$",
            ha="center", va="center", fontsize=11, color=INK, zorder=4)
    ax.text(5.325, 4.35, "+ band power · dominant freq", ha="center",
            va="center", fontsize=8.2, color=SUB, zorder=4)
    ax.text(5.325, 5.33, "Features (10)", ha="center", va="center",
            fontsize=11, weight="bold", color=INK, zorder=4)
    box(ax, 6.75, 4.15, 1.2, 1.4, EDGE, "Cadence",
        "steps/min\nfrom last\n10 s", title_size=10, body_size=8.2, fill="white")
    box(ax, 4.05, 2.75, 2.55, 1.1, EDGE, "FoG model",
        "ONNX RandomForest, 70 KB\nmean of 3 probs ≥ 0.8", title_size=10.5,
        body_size=8.2, fill="white")
    box(ax, 6.75, 2.75, 1.2, 1.1, EDGE, "Event",
        "prob, fog,\ncadence", title_size=10, body_size=8.2, fill="white")
    arrow(ax, (5.325, 5.85), (5.325, 5.55))
    arrow(ax, (7.35, 5.85), (7.35, 5.55))
    arrow(ax, (5.325, 4.15), (5.325, 3.85))
    arrow(ax, (7.35, 4.15), (7.35, 3.85))
    arrow(ax, (6.6, 3.3), (6.75, 3.3))
    ax.text(6.95, 2.38, "0.08 ms / window\nsensor → decision 2–4 ms",
            ha="center", va="center", fontsize=8.2, color=EDGE[1], style="italic")

    # ── 3. Agent (fast layer) ────────────────────────────────
    group(ax, 9.05, 2.0, 4.0, 6.4, AGENT, "Agent: fast layer (< 1 s)",
          "Cisco L3 · in the edge process, offline")
    box(ax, 9.3, 5.75, 3.5, 1.15, AGENT, "Decision rule",
        "fog → start cue\nnear threshold (≥ 0.6) → no_action + reason",
        body_size=8.3, fill="white")
    box(ax, 9.3, 4.15, 3.5, 1.3, AGENT, "State machine",
        "IDLE → CUEING → ESCALATED\nescalate after 3 s · alert after 10 s\nor 3 cues in 10 min",
        body_size=8.3, fill="white")
    box(ax, 9.3, 2.75, 3.5, 1.1, AGENT, "Tools",
        "play_cue(bpm) · stop_cue()\nnotify_caregiver() · log_decision()", fill="white")
    arrow(ax, (11.05, 5.75), (11.05, 5.45))
    arrow(ax, (11.05, 4.15), (11.05, 3.85))
    ax.text(11.05, 2.38, "cue tempo = own cadence, 80–130 bpm\n(escalated: × 0.9 + buzz)",
            ha="center", va="center", fontsize=8.2, color=AGENT[1], style="italic")

    # ── 4. Outputs ───────────────────────────────────────────
    group(ax, 13.85, 2.0, 1.95, 6.4, OUTP, "Outputs", "Cisco L6 app\nL7 people")
    outs = [(5.7, "Patient", "metronome\n+ buzz (speaker)"),
            (4.25, "Caregiver", "alert"),
            (2.8, "Dashboard", "Streamlit\n+ decision log")]
    for y, t, b in outs:
        box(ax, 14.0, y, 1.65, 1.2, OUTP, t, b, title_size=10, body_size=8,
            fill="white")

    # ── 메인 흐름 화살표(MQTT 토픽) ──────────────────────────
    arrow(ax, (2.75, 3.4), (4.05, 6.35), label="stepcue/imu",
          label_xy=(3.35, 5.05), rad=-0.15)
    arrow(ax, (7.95, 3.3), (9.3, 6.3), label="stepcue/event",
          label_xy=(8.6, 5.05), rad=-0.15)
    for y in (6.3, 4.85, 3.4):
        arrow(ax, (12.8, 3.3), (14.0, y), rad=0.0, lw=1.3)
    ax.text(13.33, 2.95, "stepcue/\naction", ha="center", va="top",
            fontsize=8.2, family="monospace", color=INK,
            bbox=dict(fc="white", ec="none", pad=1.2), zorder=6)

    # ── 핵심 포인트(novelty) 배지 ────────────────────────────
    box(ax, 9.3, 7.05, 3.5, 0.5, ("#FFFFFF", "#C0392B"),
        "Knows when NOT to act", title_size=9.5, lw=1.6, radius=0.12, z=6)
    box(ax, 4.05, 7.05, 3.9, 0.5, ("#FFFFFF", "#4E9A6B"),
        "Raw IMU never leaves the edge", title_size=9.5, lw=1.6, radius=0.12, z=6)

    # ── 느린 층: LLM 보정 에이전트 (실시간 경로 밖) ─────────────
    box(ax, 5.2, 0.15, 7.4, 1.45, LLM,
        "Agent: slow layer — LLM calibration (Claude API, after each session)",
        "reads log summaries + \"Wrong cue\" feedback (never raw IMU) → finds patterns\n"
        "simulate_threshold() · set_threshold() · request_approval() · update_memory()\n"
        "acts alone only if change ≤ 0.05 and replayed detection drops ≤ 5 pp",
        dashed=True, title_size=10, body_size=8.4, fill="white")
    ax.text(12.75, 0.4, "Cisco L4 logs\nL5 summaries", ha="left", va="center",
            fontsize=7.8, style="italic", color=LLM[1], zorder=5)
    arrow(ax, (14.8, 2.8), (12.6, 0.95), color=LLM[1], dashed=True, rad=-0.25,
          label="decisions.jsonl\nfeedback.jsonl", label_xy=(14.35, 1.0), fs=8)
    arrow(ax, (5.6, 1.6), (5.0, 2.75), color=LLM[1], dashed=True, rad=-0.2,
          label="new threshold\n(approval if large)", label_xy=(4.4, 1.68), fs=8)

    # ── 비교용 클라우드 경로 (실제 경로 아님) ─────────────────
    box(ax, 0.25, 0.15, 3.2, 1.3, ("#F2F2F2", "#9A9A9A"),
        "Cloud baseline",
        "comparison only, not deployed\nsame model + 200–800 ms delay\ncue starts 1.06 s → 1.85 s",
        dashed=True, title_size=9.5, body_size=8.4, fill="#F7F7F7")
    arrow(ax, (1.6, 2.0), (1.6, 1.45), color="#9A9A9A", dashed=True, lw=1.3)

    for ext in ("png", "svg"):
        fig.savefig(OUT / f"system_diagram.{ext}", dpi=160, bbox_inches="tight",
                    facecolor="white")
    print("saved:", OUT / "system_diagram.png")


if __name__ == "__main__":
    main()
