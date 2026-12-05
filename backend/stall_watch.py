"""Stall watch -- code-based cron, no LLM, one job for the whole gateway.

Finds Slack threads whose agent stopped and says so, and (in ``resume`` mode) asks the
gateway to send one ``[auto-resume]`` message per thread. It reads only the per-thread
transcripts the gateway already keeps (``<home>/sessions/slack_<thread_ts>.jsonl``),
``session_map.json`` (thread -> channel) and the per-channel policy file
``channel-autocontinue.json`` written by the app page, so a quiet fleet costs nothing.

A thread is a CANDIDATE when its newest meaningful record is older than the channel's
``idle_minutes`` (and younger than MAX_AGE_HOURS) and one of these holds:

  situation ``stall``
    * ``ended_on_tool``   -- the last record is a tool call with no final answer;
    * ``unanswered_user`` -- the last record is a user message nobody answered;
    * ``unfinished_text`` -- the agent's last message says the work is unfinished and
      does not ask the user anything;
  situation ``pipeline``
    * ``pipeline_wait``   -- the agent's last message says it waits on CI, a pipeline, a
      deploy or a build, and asks the user nothing;
  situation ``choice``
    * ``unanswered_choice`` -- the agent's last message ends with a question or shows an
      ``[OPTIONS ...]`` card and the user has not answered. A question mark in the middle
      of a message does not count, a closing question does (a finished answer that ends
      "Bạn cần gì thêm không?" is a choice: it is off by default and its prompt never
      decides anything irreversible);
  never resumed
    * ``backend_error``   -- a quota or login failure: a resume would only repeat it.

A candidate is written to ``resume-requests.json`` only when its channel's policy allows
it (``enabled`` and the toggle of its situation) and the thread has been idle for the
channel's ``idle_minutes``. Each request carries its own prompt ``text`` and the channel's
``daily_cap`` as ``cap``; the gateway side (Set AC) applies its own cooldown and limits.

Mode is read from ``<home>/stall-watch.mode``: ``dry`` (default, also when the file is
missing) only DMs the owner the candidates; ``resume`` also writes the requests.

A keyword rule cannot know whether work is DONE, so a candidate is a hint: a wrongly
resumed thread costs one short agent turn, never an action.

This file runs as a cron script and cannot import its siblings; the policy defaults and
clamps below mirror ``core.DEFAULT_AUTOCONTINUE`` and a test keeps them in step.
"""

from __future__ import annotations

import contextlib
import json
import os
import re
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from kiro_crew.cron_script import Skip

MAX_AGE_HOURS = 24
TAIL_RECORDS = 60
MAX_REPORT_LINES = 12
MAX_QUEUED = 200
_IGNORED_ROLES = {"notice"}

DEFAULT_POLICY: dict[str, Any] = {
    "enabled": True,
    "stall": True,
    "pipeline": True,
    "choice": False,
    "idle_minutes": 25,
    "daily_cap": 3,
}
_BOOLS = ("enabled", "stall", "pipeline", "choice")
_INT_RANGES = {"idle_minutes": (5, 240), "daily_cap": (1, 10)}

SITUATION = {
    "ended_on_tool": "stall",
    "unanswered_user": "stall",
    "unfinished_text": "stall",
    "pipeline_wait": "pipeline",
    "unanswered_choice": "choice",
}

# Prompt texts (Vietnamese, like the gateway's own RESUME_TEXT). Each starts with the
# '[auto-resume]' marker the gateway requires before it sends a request's own text.
STALL_TEXT = (
    "[auto-resume] Phát hiện luồng này đứng im khi việc chưa xong. Hãy xem lại trạng thái "
    "thực tế (git, PR, file, tiến trình), rồi tiếp tục phần còn dang dở. Nếu thật ra đã "
    "xong, chỉ cần nói ngắn là đã xong."
)
PIPELINE_TEXT = (
    "[auto-resume] Lần cuối bạn báo đang chờ CI, pipeline, deploy hoặc build và chưa có ai "
    "trả lời. Hãy đọc trạng thái thực tế ngay bây giờ (gh pr checks, gh run view, log deploy), "
    "báo kết quả ngắn gọn, rồi tiếp tục phần việc còn lại. Nếu vẫn đang chạy, nói rõ đang ở "
    "bước nào rồi dừng, đừng chờ vòng lặp. Không tự merge hay deploy production nếu người "
    "dùng chưa cho phép."
)
CHOICE_TEXT = (
    "[auto-resume] Câu hỏi hoặc các phương án bạn đưa ra chưa được trả lời. Hãy chọn phương án "
    "bạn đã khuyến nghị (hoặc phương án an toàn, dễ đảo ngược nhất) và tiếp tục. TUYỆT ĐỐI "
    "không tự quyết thay người dùng bất cứ điều gì về: merge hoặc deploy lên production, xoá "
    "dữ liệu, chi tiền, thông tin xác thực (credential, token, mật khẩu), force-push, gửi tin "
    "nhắn hay email ra ngoài, cấp quyền truy cập, hay hành động không thể hoàn tác. Với các "
    "việc đó hãy dừng lại và chờ người dùng trả lời."
)
TEXT_BY_SITUATION = {"stall": STALL_TEXT, "pipeline": PIPELINE_TEXT, "choice": CHOICE_TEXT}

_UNFINISHED = re.compile(
    r"chưa\s+(hoàn\s*tất|xong|làm|kiểm|mở|merge|deploy)|đang\s+(làm|sửa|chạy|chờ|viết|kiểm|bổ\s*sung)|"
    r"tiếp\s+tục|sẽ\s+(làm|tiếp|sửa|chạy)|còn\s+(lại|thiếu|việc)|in\s+progress|not\s+(yet\s+)?(done|finished)|"
    r"\bTODO\b|next\s+step",
    re.IGNORECASE,
)

_BACKEND_ERROR = re.compile(
    r"^\s*(API Error|Failed to authenticate|You've hit your .{0,20}limit|This turn was cut off)|"
    r"cut off here by a transport/backend failure",
    re.IGNORECASE,
)

# Waiting on a pipeline: a wait word and a pipeline word on the same line, in either
# order; "is running" only counts right after the pipeline word ("deploy is running"),
# so "Đã deploy xong, app đang chạy ổn" is not a wait.
_TARGET = r"(?:\b(?-i:CI|CD)\b|pipeline|workflow|github\s+actions|\bchecks?\b|\bbuild\b|\bdeploy(?:ment)?\b|\bactions\b)"
_WAIT = (
    r"(?:đang\s+chờ|chờ|đợi|chưa\s+(?:xong|xanh|pass)|waiting|awaiting|pending|queued|"
    r"in\s+progress|not\s+(?:yet\s+)?(?:finished|done|green))"
)
_RUNNING = r"(?:đang\s+chạy|(?:is|are)\s+(?:still\s+)?running|still\s+running)"
_PIPELINE_WAIT = re.compile(
    rf"{_WAIT}[^\n]{{0,60}}{_TARGET}|{_TARGET}[^\n]{{0,60}}{_WAIT}|{_TARGET}(?:\s+\w+){{0,2}}\s+{_RUNNING}",
    re.IGNORECASE,
)


# A line that negates the wait or says the pipeline already finished is not a wait.
_PIPELINE_DONE = re.compile(
    r"không\s+(?:còn|phải|cần|chờ|đợi)|(?:no|not)\s+(?:longer|more|waiting|pending)|no\s+pending|"
    r"(?:won't|will\s+not|don't|do\s+not)\s+wait|đã\s+(?:xong|xanh|pass|merge|chạy\s+xong)|"
    r"\b(?:passed|succeeded|all\s+green|merged)\b",
    re.IGNORECASE,
)


def crew_home() -> Path:
    return Path(os.environ.get("KIROCREW_HOME") or Path.home() / ".kiro" / "crew")


# ---------------------------------------------------------------- policy


def normalize_policy(raw: Any) -> dict[str, Any]:
    """The six policy fields over the defaults; anything invalid is dropped, ints clamped."""
    out = dict(DEFAULT_POLICY)
    if not isinstance(raw, dict):
        return out
    for key in _BOOLS:
        if isinstance(raw.get(key), bool):
            out[key] = raw[key]
    for key, (low, high) in _INT_RANGES.items():
        value = raw.get(key)
        if isinstance(value, int) and not isinstance(value, bool):
            out[key] = max(low, min(value, high))
    return out


def policy_for(doc: Any, channel: str) -> dict[str, Any]:
    chans = doc.get("channels") if isinstance(doc, dict) else None
    entry = chans.get(channel) if isinstance(chans, dict) and channel else None
    return normalize_policy(entry)


def allows(policy: dict[str, Any], reason: str, idle: float) -> bool:
    """Whether *policy* lets a thread in *reason* that has been idle *idle* minutes be resumed."""
    situation = SITUATION.get(reason)
    if situation is None or not policy["enabled"] or not policy[situation]:
        return False
    return idle >= policy["idle_minutes"]


# ------------------------------------------------------------- detection


def resumable(reason: str) -> bool:
    """Only real unfinished work is worth a resume; a backend failure would just repeat."""
    return reason in SITUATION


def _parse_ts(value: Any) -> datetime | None:
    try:
        ts = datetime.fromisoformat(str(value))
    except ValueError:
        return None
    return ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)


def _meaningful(records: list[dict]) -> list[dict]:
    return [r for r in records if r.get("role") not in _IGNORED_ROLES and _parse_ts(r.get("ts"))]


def _waits_for_user(text: str) -> bool:
    body = (text or "").strip()
    return "[OPTIONS" in body or body.endswith("?") or "?\n" in body.split("[OPTIONS")[0][-200:]


def waits_on_pipeline(text: str) -> bool:
    return any(
        _PIPELINE_WAIT.search(line) and not _PIPELINE_DONE.search(line)
        for line in (text or "").splitlines()
    )


def idle_minutes(records: list[dict], now: datetime) -> float | None:
    live = _meaningful(records)
    if not live:
        return None
    return (now - _parse_ts(live[-1]["ts"])).total_seconds() / 60.0


def classify_thread(records: list[dict], now: datetime) -> str | None:
    """Why *records* look stopped, or ``None`` when the thread is fine.

    Only the age ceiling is applied here; the per-channel idle threshold is the
    policy's (see :func:`allows`).
    """
    live = _meaningful(records)
    idle = idle_minutes(records, now)
    if not live or idle is None or idle < 0 or idle > MAX_AGE_HOURS * 60:
        return None
    last = live[-1]
    role = last.get("role")
    if role == "tool":
        return "ended_on_tool"
    if role == "user":
        return "unanswered_user"
    if role == "assistant":
        text = str(last.get("content") or "")
        if _BACKEND_ERROR.search(text):
            return "backend_error"
        if _waits_for_user(text):
            return "unanswered_choice"
        if waits_on_pipeline(text):
            return "pipeline_wait"
        return "unfinished_text" if _UNFINISHED.search(text) else None
    return None


def new_candidates(
    threads: dict[str, list[dict]],
    channels: dict[str, str],
    policies: Any,
    state: dict,
    now: datetime,
) -> list[dict]:
    """Threads to report, not reported since the thread last moved.

    ``{"thread_ts", "channel", "reason", "idle", "policy"}`` per candidate. A thread the
    policy does not allow yet is left unflagged, so it is picked up when it has idled
    long enough (or the channel is switched on) while it is still inside the age window.
    ``backend_error`` is reported once its idle threshold passes but is never resumed.
    """
    found: list[dict] = []
    flagged: dict[str, str] = state.setdefault("flagged", {})
    for thread_ts, records in threads.items():
        reason = classify_thread(records, now)
        idle = idle_minutes(records, now)
        if reason is None or idle is None:
            continue
        channel = channels.get(thread_ts, "")
        policy = policy_for(policies, channel)
        if reason == "backend_error":
            if idle < policy["idle_minutes"]:
                continue
        elif not allows(policy, reason, idle):
            continue
        stamp = _meaningful(records)[-1]["ts"]
        if flagged.get(thread_ts) == stamp:
            continue
        flagged[thread_ts] = stamp
        found.append(
            {"thread_ts": thread_ts, "channel": channel, "reason": reason, "idle": int(idle), "policy": policy}
        )
    return found


def build_request(candidate: dict, now: datetime) -> dict | None:
    """The ``resume-requests.json`` entry for *candidate*, or ``None`` when it is not resumable."""
    reason = candidate["reason"]
    situation = SITUATION.get(reason)
    if situation is None or not candidate["channel"]:
        return None
    return {
        "thread_ts": candidate["thread_ts"],
        "channel": candidate["channel"],
        "reason": reason,
        "situation": situation,
        "text": TEXT_BY_SITUATION[situation],
        "cap": candidate["policy"]["daily_cap"],
        "at": now.isoformat(),
    }


_REASON_TEXT = {
    "ended_on_tool": "dừng giữa chừng sau một lệnh công cụ",
    "unanswered_user": "tin của bạn chưa được trả lời",
    "unfinished_text": "agent báo chưa xong rồi im lặng",
    "pipeline_wait": "agent đang chờ CI/pipeline/deploy rồi im lặng",
    "unanswered_choice": "câu hỏi hoặc lựa chọn của agent chưa được trả lời",
    "backend_error": "lượt bị cắt do lỗi backend (hạn mức hoặc đăng nhập), resume không giúp được",
}


def format_line(thread_ts: str, channel: str, reason: str, cwd: str, idle_minutes: int) -> str:
    where = f"<#{channel}>" if channel else "kênh không rõ"
    project = Path(cwd).name if cwd else "?"
    return f"• {where} (`{project}`, thread `{thread_ts}`): {_REASON_TEXT.get(reason, reason)}, im {idle_minutes} phút"


def read_mode(path: Path) -> str:
    try:
        mode = path.read_text(encoding="utf-8").strip()
    except OSError:
        return "dry"
    return mode if mode in ("dry", "resume") else "dry"


def build_report(mode: str, lines: list[str]) -> str:
    head = "*Stall watch* (chế độ `%s`): %d thread có vẻ đứng im" % (mode, len(lines))
    tail = "" if mode == "resume" else "\n_Chạy khô: chưa đánh thức ai. Dùng để chỉnh ngưỡng._"
    shown = lines[:MAX_REPORT_LINES]
    if len(lines) > MAX_REPORT_LINES:
        shown.append(f"… và {len(lines) - MAX_REPORT_LINES} thread nữa")
    return "\n".join([head, *shown]) + tail


# -------------------------------------------------------------------- io


def _read_tail(path: Path) -> list[dict]:
    try:
        lines = path.read_text(encoding="utf-8").splitlines()[-TAIL_RECORDS:]
    except OSError:
        return []
    out: list[dict] = []
    for line in lines:
        if not line.startswith("{"):
            continue
        try:
            out.append(json.loads(line))
        except ValueError:
            continue
    return out


def _load_json(path: Path, default: Any) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _write_json(path: Path, doc: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=f".{path.name}.", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(doc, fh, ensure_ascii=False)
        os.replace(tmp, path)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(tmp)
        raise


def run(ctx: Any) -> None:
    home = crew_home()
    now = datetime.now(timezone.utc)
    cutoff = time.time() - MAX_AGE_HOURS * 3600
    threads: dict[str, list[dict]] = {}
    try:
        files = [p for p in (home / "sessions").glob("slack_*.jsonl") if p.stat().st_mtime >= cutoff]
    except OSError:
        raise Skip()
    for path in files:
        threads[path.stem[len("slack_"):]] = _read_tail(path)

    session_map = _load_json(home / "session_map.json", {})
    if not isinstance(session_map, dict):
        session_map = {}
    channels = {
        ts: str((session_map.get(f"slack:{ts}") or {}).get("slack_channel_id") or "") for ts in threads
    }
    policies = _load_json(home / "channel-autocontinue.json", {})  # read every run: UI edits apply at once

    state_file = home / "stall_watch" / "state.json"
    state = _load_json(state_file, {})
    found = new_candidates(threads, channels, policies, state, now)
    _write_json(state_file, state)
    if not found:
        raise Skip()

    mode = read_mode(home / "stall-watch.mode")
    lines: list[str] = []
    requests: list[dict] = []
    for cand in found:
        entry = session_map.get(f"slack:{cand['thread_ts']}") or {}
        lines.append(format_line(cand["thread_ts"], cand["channel"], cand["reason"], str(entry.get("cwd") or ""), cand["idle"]))
        request = build_request(cand, now)
        if request is not None:
            requests.append(request)

    if mode == "resume" and requests:
        requests_file = home / "resume-requests.json"
        queued = _load_json(requests_file, [])
        if not isinstance(queued, list):
            queued = []
        queued.extend(requests)
        _write_json(requests_file, queued[-MAX_QUEUED:])
    ctx.notify(build_report(mode, lines))
