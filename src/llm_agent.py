"""14주차: 느린 층 LLM 보정 에이전트 (Claude API 도구 호출). 세션이 끝난 뒤 실행하고, 실시간 경로에는 없다.

하는 일
  1. 결정 로그 요약과 "잘못된 큐였어요" 피드백을 읽고, 이 사용자에게 잘못된 큐가 생기는 상황을 찾는다.
  2. 임계값을 바꾸면 어떻게 되는지 저장된 확률로 미리 재생해 본다(simulate_threshold).
  3. 작은 변경은 스스로 적용하고(set_threshold), 큰 변경은 대시보드에 승인을 요청한다(request_approval).
  4. 찾은 패턴을 config/user_memory.json에 메모해 두고, 다음 실행 때 먼저 읽는다.

보내는 것: 로그 요약과 피드백 기록만. 원시 가속도는 보내지 않는다.
자율 범위(코드로 강제, 프롬프트만 믿지 않음):
  - 0.6~0.9 안에서, 이번 실행 시작 값과 0.05 이내 → 스스로 적용 (변경 기록표에 "자율 적용")
  - 단, 재생해 본 동결 감지율이 현재보다 5%p 넘게 떨어지면 작은 변경이라도 스스로 적용하지 않음
    (0.8 → 0.85만으로 감지율이 80.6% → 51.5%로 떨어져서 넣은 안전장치)
  - 그보다 큰 변경이나 범위 밖 → 승인 요청만 가능. 0.5~0.95 밖은 승인 요청도 거부
API 키가 없거나 네트워크가 끊기면 아무것도 바꾸지 않는다(현재 임계값 유지). 엣지 동작에는 영향이 없다.

실행:     .venv\\Scripts\\python.exe src\\llm_agent.py
도구 확인: .venv\\Scripts\\python.exe src\\llm_agent.py --check   (LLM 없이 도구 결과만 출력)
"""
import argparse
import json
import statistics
import sys
import time
from collections import Counter

import anthropic

from agent_eval import evaluate, run_agent, window_rhythm
from calibrate import loso_scores
from data import ROOT
from records import (APPROVAL_PATH, CHANGES_PATH, CONFIG_PATH, DECISIONS_PATH, FEEDBACK_PATH, LOGS, append_jsonl,
                     apply_threshold, read_json, read_jsonl, write_json, write_jsonl)
from train import label_episodes

MODEL = "claude-sonnet-5-5"                  # 짧은 기록 요약만 보내므로 Opus 대신 Sonnet (11-30 교수님 피드백: 비용)
MEMORY_PATH = ROOT / "config" / "user_memory.json"
RUNS_PATH = LOGS / "llm_runs.jsonl"          # LLM 실행 1회 = 1줄 (도구 호출, 최종 설명, 결과)
AUTO_RANGE = (0.6, 0.9)                      # 이 안에서만 스스로 적용
AUTO_STEP = 0.05                             # 이번 실행 시작 값에서 이만큼까지만 스스로 바꿈
MAX_DETECT_DROP = 5.0                        # %p: 재생 감지율이 이보다 더 떨어지면 자율 적용 금지
HARD_RANGE = (0.5, 0.95)                     # 승인 요청도 이 밖은 거부
DETECT_KEY = "fog_episode_detection_pct"     # simulate_threshold 결과의 감지율(%) 이름
DELAY_KEY = "median_detection_delay_s"
MAX_TURNS = 15                               # 도구 호출 왕복 최대 횟수
MAX_NOTES = 20                               # 메모는 최근 20개만 유지

# 12-11: 교수님께 보내는 영상·기록이 영어라서 지시문과 도구 결과도 영어로 바꿈 (내용은 한국어판과 같음)
SYSTEM = f"""You are the "slow layer" tuning agent of StepCue, an assistive device for freezing of gait (FoG) in Parkinson's disease.
The device's fast layer (an edge rule-based state machine) starts a metronome cue when the 3-window mean FoG probability
is at or above the threshold. After a session ends, you read the records, tune the threshold for this user, and keep notes on patterns.

Principles
- Missing a real freeze (fall risk) is worse than a wrong cue (annoyance). Do not give up much detection to cut false cues.
- Do not change anything without evidence. With little feedback (e.g. 2 records or fewer) or no clear pattern, keeping the threshold is the right decision.
- Before changing the threshold, always replay both the current and the new value with simulate_threshold and compare.
- Look at prob_avg in the feedback records (the probability when the cue started). If wrong cues cluster just above the
  threshold, raising it a little helps; if they also happen at high probabilities, the threshold cannot fix them (note that).
- Autonomy: you may apply a change yourself with set_threshold only if it stays within {AUTO_RANGE[0]}-{AUTO_RANGE[1]}, is within
  {AUTO_STEP} of this run's starting value, and replayed FoG detection does not drop by more than {MAX_DETECT_DROP:.0f} percentage points.
  For anything else, ask a human with request_approval (always state the detection loss in the reason).
- Save the pattern you found, the change you tried and its result with update_memory, briefly. Your next run reads these notes first.
- The replay uses leave-one-subject-out probabilities from the Daphnet recordings, so it cannot reproduce the feedback situations themselves.
- These were already tested and failed, so do not propose them again: (1) "cue only if walking in the last 5 s" - detection 80.6% ->
  49.8%, and the walking share before freezes and before false cues was the same (58% vs 60%). (2) per-person thresholds set from
  the first few minutes - all 6 rules were worse than a fixed 0.8.

Write every reason and note in English, short, with numbers. In your final answer, summarise in 3-5 sentences what you looked at and what you decided."""


def _fmt(wall: float | None) -> str | None:
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(wall)) if wall else None


def _stats(xs: list) -> dict | None:
    xs = [x for x in xs if x is not None]
    if not xs:
        return None
    return {"n": len(xs), "min": round(min(xs), 3), "median": round(statistics.median(xs), 3), "max": round(max(xs), 3)}


# ---------- 세션 나누기 ----------
def sessions(decisions: list[dict]) -> list[dict]:
    """결정 로그를 세션(재생 1회)으로 나눈다: 이름(source)이 바뀌거나 데이터 시간이 뒤로 가면 새 세션."""
    out, cur, prev_t = [], None, None
    for d in decisions:
        t = d.get("t")
        if cur is None or d.get("source") != cur["source"] or (t is not None and prev_t is not None and t < prev_t - 1):
            cur, prev_t = {"source": d.get("source"), "recs": []}, None
            out.append(cur)
        cur["recs"].append(d)
        if t is not None:
            prev_t = t
    for s in out:
        s["wall_start"], s["wall_end"] = s["recs"][0]["wall"], s["recs"][-1]["wall"]
    return out


def feedback_in(sess: dict, feedback: list[dict]) -> list[dict]:
    """세션 중(끝나고 60초 안 포함)에 들어온 피드백."""
    return [f for f in feedback if sess["wall_start"] - 1 <= f["wall"] <= sess["wall_end"] + 60]


def current_subject() -> str | None:
    ss = sessions(read_jsonl(DECISIONS_PATH))
    return ss[-1]["source"][:3] if ss and ss[-1]["source"] else None


# ---------- 도구 ----------
def get_log_summary(last_n: int = 3) -> dict:
    """최근 세션들의 결정 로그 요약. 정답 레이블(truth)은 평가용이라 넣지 않는다."""
    feedback = read_jsonl(FEEDBACK_PATH)
    ss = sessions(read_jsonl(DECISIONS_PATH))
    rows = []
    for i, s in enumerate(ss[-max(1, last_n):], start=max(1, len(ss) - last_n + 1)):
        recs = s["recs"]
        ts = [r["t"] for r in recs if r.get("t") is not None]
        starts = [r for r in recs if r["action"] == "cue_start"]
        durs, open_t = [], None
        for r in recs:
            if r["action"] == "cue_start":
                open_t = r["t"]
            elif r["action"] == "cue_stop" and open_t is not None and r.get("t") is not None:
                durs.append(r["t"] - open_t)
                open_t = None
        rows.append({
            "session": i, "source": s["source"], "start": _fmt(s["wall_start"]),
            "logged_data_time_s": [round(min(ts), 1), round(max(ts), 1)] if ts else None,
            "thresholds_used": sorted({r["threshold"] for r in recs if r.get("threshold") is not None}),
            "action_counts": dict(Counter(r["action"] for r in recs)),
            "cue_start_prob": _stats([r.get("prob_avg") for r in starts]),
            "cue_start_walking_share": round(sum(bool(r.get("walking")) for r in starts) / len(starts), 2)
            if starts else None,
            "cue_start_rhythm": _stats([r.get("rhythm") for r in starts]),
            "cue_duration_s": _stats(durs),
            "no_action_prob": _stats([r.get("prob_avg") for r in recs if r["action"] == "no_action"]),
            "wrong_cue_feedback": len(feedback_in(s, feedback))})
    return {"total_sessions": len(ss), "sessions": rows,
            "note": "no_action = probability was at least (threshold - 0.2) but below the threshold, so the agent did nothing"}


def get_feedback() -> dict:
    """"잘못된 큐였어요" 기록 전체와 그때의 상황. 큐가 켜진 순간의 값이다."""
    fb = read_jsonl(FEEDBACK_PATH)
    keys = ["source", "t_cue", "prob_avg", "threshold", "walking", "rhythm", "cadence", "bpm",
            "prev_action", "since_prev_s", "by", "note"]
    recs = [{"time": _fmt(f["wall"]), **{k: f.get(k) for k in keys}} for f in fb[-60:]]
    return {"count": len(fb), "shown": len(recs), "records": recs,
            "prob_avg": _stats([f.get("prob_avg") for f in fb]),
            "walking_share": round(sum(bool(f.get("walking")) for f in fb) / len(fb), 2) if fb else None,
            "by_threshold": dict(Counter(str(f.get("threshold")) for f in fb))}


_replay = {}


def simulate_threshold(threshold: float) -> dict:
    """저장된 LOSO 확률(Daphnet 10명)을 빠른 층 에이전트로 다시 재생해서 그 임계값의 결과를 계산한다."""
    threshold = round(float(threshold), 3)
    if threshold in _replay:
        return _replay[threshold]
    if "w" not in _replay:
        w = loso_scores().merge(window_rhythm(), on=["subject", "run", "t_end"], how="left", validate="1:1")
        _replay["w"] = w.sort_values(["subject", "run", "t_end"]).reset_index(drop=True)
        _replay["eps"] = label_episodes()
    w, eps = _replay["w"], _replay["eps"]
    cue_on, acts = run_agent(w, require_walking=False, threshold=threshold)
    m = evaluate(w, eps, cue_on, acts)
    res = {"threshold": threshold,
           DETECT_KEY: round(m["에피소드 감지율"] * 100, 1),
           DELAY_KEY: round(m["감지 지연 중앙값(초)"], 2),
           "no_fog_people_S04_S10_cues_per_10min": round(m["S04·S10 오탐(10분당)"], 2),
           "no_fog_people_caregiver_alerts_per_10min": round(m["S04·S10 보호자 알림(10분당)"], 2)}
    subj = current_subject()
    if subj and subj in set(w.subject):
        minutes = (w.subject == subj).sum() * 0.5 / 60
        n = ((acts.subject == subj) & (acts.action == "cue_start")).sum()
        res[f"this_user_{subj}_cues_per_10min"] = round(n / minutes * 10, 2)
    _replay[threshold] = res
    return res


def _expected(threshold: float) -> dict | None:
    """기록표의 "예상 효과"는 LLM이 쓴 숫자가 아니라 실제 재생 결과를 넣는다."""
    r = _replay.get(round(float(threshold), 3))
    return {k: v for k, v in r.items() if k != "threshold"} if r else None


class Tools:
    """LLM이 부르는 도구. 자율 범위는 여기서 강제한다."""

    def __init__(self):
        self.start_thr = read_json(CONFIG_PATH)["threshold"]
        self.calls = []

    def set_threshold(self, threshold: float, reason: str) -> dict:
        thr = round(float(threshold), 3)
        if not (AUTO_RANGE[0] <= thr <= AUTO_RANGE[1]) or abs(thr - self.start_thr) > AUTO_STEP + 1e-9:
            raise ValueError(f"Outside autonomy: only {AUTO_RANGE[0]}-{AUTO_RANGE[1]} and within {AUTO_STEP} of the "
                             f"starting value {self.start_thr} can be applied directly. Use request_approval.")
        if thr not in _replay:
            raise ValueError("Replay this value with simulate_threshold first.")
        drop = simulate_threshold(self.start_thr)[DETECT_KEY] - _replay[thr][DETECT_KEY]
        if drop > MAX_DETECT_DROP:
            raise ValueError(f"Replayed detection drops by {drop:.1f} pp (allowed {MAX_DETECT_DROP:.0f} pp). "
                             "You cannot apply this yourself; ask a human with request_approval.")
        rec = apply_threshold(thr, reason, "자율 적용", _expected(thr))
        return {"applied": True, "from": rec["from"], "to": rec["to"]}

    def request_approval(self, threshold: float, reason: str) -> dict:
        thr = round(float(threshold), 3)
        if not (HARD_RANGE[0] <= thr <= HARD_RANGE[1]):
            raise ValueError(f"For safety, thresholds outside {HARD_RANGE[0]}-{HARD_RANGE[1]} cannot be requested.")
        old = read_json(APPROVAL_PATH)
        if old and old.get("status") == "pending":
            raise ValueError(f"A request is already waiting for approval ({old['from']} -> {old['to']}).")
        if thr not in _replay:
            raise ValueError("Replay this value with simulate_threshold first.")
        req = {"wall": round(time.time(), 3), "from": read_json(CONFIG_PATH)["threshold"], "to": thr,
               "reason": reason, "expected": _expected(thr), "status": "pending"}
        write_json(APPROVAL_PATH, req)
        return {"requested": True, "message": "Approval request posted on the dashboard. It is applied only if a human approves."}

    def update_memory(self, note: str) -> dict:
        mem = read_json(MEMORY_PATH) or {"notes": []}
        mem["notes"] = (mem["notes"] + [{"time": _fmt(time.time()), "note": note}])[-MAX_NOTES:]
        write_json(MEMORY_PATH, mem)
        return {"saved": True, "notes": len(mem["notes"])}

    def run(self, name: str, args: dict) -> dict:
        fn = {"get_log_summary": get_log_summary, "get_feedback": get_feedback,
              "simulate_threshold": simulate_threshold, "set_threshold": self.set_threshold,
              "request_approval": self.request_approval, "update_memory": self.update_memory}[name]
        return fn(**args)


def _tool(name, desc, props):
    return {"name": name, "description": desc, "strict": True,
            "input_schema": {"type": "object", "properties": props, "required": list(props),
                             "additionalProperties": False}}


_THR = {"type": "number", "description": "New threshold on the 3-window mean FoG probability, e.g. 0.85"}
_REASON = {"type": "string", "description": "Why (feedback pattern and replay numbers), in English"}
TOOLS = [
    _tool("get_log_summary", "Summary of recent sessions' decision logs: action counts, probability and walking share when "
          "cues started, cue durations, wrong-cue feedback per session.",
          {"last_n": {"type": "integer", "description": "How many recent sessions (usually 3)"}}),
    _tool("get_feedback", "All \"wrong cue\" feedback. Each record has the probability when that cue started, the threshold "
          "then, walking or not, walking rhythm, cadence and the previous action.", {}),
    _tool("simulate_threshold", "Replays the stored probabilities of the Daphnet recordings (10 people) with this threshold and "
          "computes FoG detection, detection delay, cues for people without FoG, and cues on this user's recording. "
          "Takes about 10 s.", {"threshold": _THR}),
    _tool("set_threshold", f"Applies a threshold now. Only within {AUTO_RANGE[0]}-{AUTO_RANGE[1]} and within {AUTO_STEP} of "
          f"this run's starting value, and the value must have been replayed with simulate_threshold first.",
          {"threshold": _THR, "reason": _REASON}),
    _tool("request_approval", "Posts a threshold change beyond the autonomy limits on the dashboard for a human to approve. "
          "The value must have been replayed with simulate_threshold first.", {"threshold": _THR, "reason": _REASON}),
    _tool("update_memory", "Saves a pattern or decision about this user. It is read first on the next run.",
          {"note": {"type": "string", "description": "One or two sentences, in English"}}),
]


# ---------- 변경 후 실제 효과 ----------
def fill_after():
    """적용된 변경의 "적용 후 효과" 칸을 채운다: 변경 뒤 첫 세션의 큐 횟수와 잘못된 큐 피드백 수.
    LLM이 아니라 코드가 센다(숫자를 지어내지 않게)."""
    changes = read_jsonl(CHANGES_PATH)
    ss, fb = sessions(read_jsonl(DECISIONS_PATH)), read_jsonl(FEEDBACK_PATH)
    dirty = False
    for c in changes:
        if not c.get("applied") or c.get("after") is not None:
            continue
        nxt = next((s for s in ss if s["wall_start"] > c["wall"]), None)
        if nxt is None:
            continue
        cues = sum(r["action"] == "cue_start" for r in nxt["recs"])
        c["after"] = {"session": nxt["source"], "start": _fmt(nxt["wall_start"]),
                      "cues": cues, "wrong_cues": len(feedback_in(nxt, fb))}
        dirty = True
    if dirty:
        write_jsonl(CHANGES_PATH, changes)


def opening_message() -> str:
    """첫 메시지: 현재 설정, 이전 메모, 변경 기록, 승인 요청 결과. 자세한 기록은 도구로 읽게 한다."""
    cfg = read_json(CONFIG_PATH)
    mem = read_json(MEMORY_PATH) or {"notes": []}
    changes = [{"time": _fmt(c["wall"]), **{k: c.get(k) for k in ["from", "to", "approval", "applied", "after",
                                                                   "reason"]}}
               for c in read_jsonl(CHANGES_PATH)[-5:]]
    appr = read_json(APPROVAL_PATH)
    parts = [f"Current settings: {json.dumps(cfg, ensure_ascii=False)}",
             "Notes from earlier runs:\n" + ("\n".join(f"- [{n['time']}] {n['note']}" for n in mem["notes"]) or "(none)"),
             "Recent threshold changes (after = actual result of the first session after the change):\n"
             + ("\n".join(json.dumps(c, ensure_ascii=False) for c in changes) or "(none)")]
    if appr:
        parts.append(f"Last approval request: {appr['from']} -> {appr['to']}, status = {appr['status']}")
    parts.append("Read the records and decide whether to change this user's threshold.")
    return "\n\n".join(parts)


# ---------- 실행 ----------
def run(max_turns: int = MAX_TURNS) -> dict:
    fill_after()
    tools = Tools()
    log = {"wall": round(time.time(), 3), "model": MODEL, "start_threshold": tools.start_thr, "tool_calls": [],
           "status": None, "final_text": None, "usage": {"input": 0, "output": 0}}
    messages = [{"role": "user", "content": opening_message()}]
    try:
        client = anthropic.Anthropic()
        for _ in range(max_turns):
            resp = client.beta.messages.create(
                model=MODEL, max_tokens=16000, system=SYSTEM, tools=TOOLS, messages=messages,
                output_config={"effort": "high"},
                betas=["server-side-fallback-2026-07-01"], fallbacks="default")   # 거절 시 다른 모델로 자동 재시도
            log["usage"]["input"] += resp.usage.input_tokens
            log["usage"]["output"] += resp.usage.output_tokens
            if resp.stop_reason == "refusal":
                log["status"] = "refusal"
                break
            messages.append({"role": "assistant", "content": resp.content})
            uses = [b for b in resp.content if b.type == "tool_use"]
            if not uses:
                log["status"] = "ok"
                log["final_text"] = "\n".join(b.text for b in resp.content if b.type == "text")
                break
            results = []
            for b in uses:
                print(f"  tool: {b.name}({json.dumps(b.input, ensure_ascii=False)})", flush=True)
                try:
                    out, err = tools.run(b.name, b.input), False
                except (ValueError, TypeError, KeyError) as e:
                    out, err = {"error": str(e)}, True
                print(f"    → {json.dumps(out, ensure_ascii=False)[:300]}", flush=True)
                log["tool_calls"].append({"name": b.name, "input": b.input, "error": err,
                                          "output": out if b.name not in ("get_log_summary", "get_feedback") else
                                          "(omitted)"})
                results.append({"type": "tool_result", "tool_use_id": b.id, "is_error": err,
                                "content": json.dumps(out, ensure_ascii=False)})
            messages.append({"role": "user", "content": results})
        else:
            log["status"] = "max_turns"
    except (anthropic.AuthenticationError, anthropic.PermissionDeniedError, anthropic.APIConnectionError,
            anthropic.RateLimitError, anthropic.APIStatusError, TypeError) as e:
        # TypeError: 인증 정보가 전혀 없을 때 SDK가 내는 오류
        log["status"] = "offline"
        log["final_text"] = f"LLM unavailable, keeping the current threshold ({type(e).__name__}: {str(e)[:150]})"
    log["end_threshold"] = read_json(CONFIG_PATH)["threshold"]
    append_jsonl(RUNS_PATH, log)
    return log


def check():
    """LLM 없이 도구 결과만 출력 (API 키 없이 도구가 제대로 동작하는지 확인)."""
    fill_after()
    print("== get_log_summary ==\n" + json.dumps(get_log_summary(3), ensure_ascii=False, indent=1))
    print("== get_feedback ==\n" + json.dumps(get_feedback(), ensure_ascii=False, indent=1)[:2000])
    thr = read_json(CONFIG_PATH)["threshold"]
    for t in (thr, round(thr + AUTO_STEP, 3)):
        t0 = time.time()
        res = simulate_threshold(t)
        print(f"== simulate_threshold({t}) ({time.time() - t0:.1f} s) ==")
        print(json.dumps(res, ensure_ascii=False, indent=1))
    print("== opening message ==\n" + opening_message())


def main():
    sys.stdout.reconfigure(errors="replace")      # 윈도우 콘솔(cp949)에 없는 기호가 있어도 멈추지 않게
    ap = argparse.ArgumentParser(description="Slow-layer LLM tuning agent (run after a session)")
    ap.add_argument("--check", action="store_true", help="print tool results only, no LLM")
    ap.add_argument("--max-turns", type=int, default=MAX_TURNS)
    a = ap.parse_args()
    if a.check:
        check()
        return
    print(f"LLM agent started (model {MODEL})", flush=True)
    log = run(a.max_turns)
    print(f"\nstatus: {log['status']} · threshold {log['start_threshold']} -> {log['end_threshold']} · "
          f"tokens in {log['usage']['input']} / out {log['usage']['output']}")
    if log["final_text"]:
        print(log["final_text"])


if __name__ == "__main__":
    main()
