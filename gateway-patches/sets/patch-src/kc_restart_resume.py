"""Set AA (_kc_restart_resume_v1): survive a gateway restart in the middle of work.

Two problems this closes:

1. A stuck "Stop <app>" spinner. The Slack thread status
   (``assistant.threads.setStatus``) and a ``chat.startStream`` plan stream are
   cleared only by the turn that set them. A restart (systemd stop, the loop
   watchdog's SIGALRM, OOM) ends that turn without its teardown, and nothing on
   the next boot clears them, so the thread shows the spinner forever.

2. Work that is silently dropped. A turn that was running, or background work
   the harness launched (e.g. "watch CI, 40-minute cap"), dies with the agent
   process and nobody picks it up again.

What this module does
---------------------
* Records, in one small JSON ledger under the crew home, every Slack UI
  indicator the gateway opens (thread status, plan stream), every Slack
  transport turn in flight, and every harness background launch. Each entry is
  removed by the ordinary teardown. A teardown that runs BECAUSE the gateway is
  shutting down keeps its entry: that is exactly the work to resume.
* Dashboard turns already persist their own in-flight marker; the restore path
  reports the slots whose marker outlived the process here.
* On the next boot, once Slack is connected: every leftover indicator is
  cleared, and every interrupted turn is resumed ONCE:
    - a dashboard slot through the dashboard's own Resume machinery
      (``continue_slot_turn``), which also answers a linked Slack thread;
    - a Slack thread through the LIVE intake (``events._route_message``) as a
      clearly labelled synthetic message from the user who started that turn,
      so every intake gate (allowlist, DM rule, channel roles, tool gate)
      applies exactly as it does to a typed message.
* Bounded: entries older than ``MAX_AGE_SECS`` are only cleaned up, never
  resumed; a turn that is itself an auto-resume is never auto-resumed again
  (no crash loop); at most ``MAX_RESUMES`` resumes per boot.

Best-effort throughout: every hook swallows its own errors, so the ledger can
never break a turn.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import threading
import time
from pathlib import Path
from typing import Any

logger = logging.getLogger("kiro_crew.kc_restart_resume")

MARKER = "_kc_restart_resume_v1"
RESUME_TAG = "[auto-resume]"
MAX_AGE_SECS = 2 * 3600
MAX_RESUMES = 8
BOOT_DELAY_SECS = 40.0
BACKGROUND_WINDOW_SECS = 3600
SLOT_RESUME_COOLDOWN = 1800

_lock = threading.Lock()
_boot_done = False
_orch: Any = None
_seen: Any = None
_pending_slots: dict[str, dict] = {}
# session keys whose CURRENT turn is an auto-resume (never resumed again).
_resuming: set[str] = set()
# Strong refs: the event loop holds only weak refs to tasks, so an unreferenced
# boot task can be garbage-collected mid-sleep and silently never run.
_tasks: set = set()


def _spawn(coro) -> None:
    t = asyncio.get_running_loop().create_task(coro)
    _tasks.add(t)
    t.add_done_callback(_tasks.discard)


def _path() -> Path:
    home = os.environ.get("KIROCREW_HOME") or str(Path.home() / ".kiro" / "crew")
    return Path(home) / "kc-restart-resume.json"


def _load() -> dict:
    try:
        data = json.loads(_path().read_text())
        if isinstance(data, dict):
            for k in ("indicators", "turns", "background", "slot_resumes"):
                if not isinstance(data.get(k), dict):
                    data[k] = {}
            return data
    except Exception:
        pass
    return {"indicators": {}, "turns": {}, "background": {}, "slot_resumes": {}}


def _save(data: dict) -> None:
    p = _path()
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1))
    os.chmod(tmp, 0o600)
    os.replace(tmp, p)


def _mutate(fn) -> None:
    try:
        with _lock:
            data = _load()
            fn(data)
            _save(data)
    except Exception:
        logger.debug("restart-resume ledger write failed", exc_info=True)


def _shutting_down(sessions: Any = None) -> bool:
    try:
        from kiro_crew import shutdown_event

        if shutdown_event.is_set():
            return True
    except Exception:
        pass
    try:
        if sessions is not None and getattr(sessions, "_closing", False):
            return True
    except Exception:
        pass
    return False


# ── indicators (thread status / plan stream) ───────────────────────────────

# Keys known to be on disk, so a status that is merely re-set (every tool call
# re-sets it) costs no write.
_open_status: set[str] = set()


def note_status(channel: str, thread_ts: str, status: str) -> None:
    if not channel or not thread_ts:
        return
    key = f"status|{channel}|{thread_ts}"
    if status:
        if key in _open_status:
            return
        _open_status.add(key)
        _mutate(lambda d: d["indicators"].__setitem__(
            key, {"kind": "status", "channel": channel, "thread_ts": thread_ts, "at": time.time()}))
    elif not _shutting_down():
        if key not in _open_status:
            return
        _open_status.discard(key)
        _mutate(lambda d: d["indicators"].pop(key, None))


def note_stream_start(channel: str, thread_ts: str, stream_ts: str | None) -> None:
    if not channel or not stream_ts:
        return
    key = f"stream|{channel}|{stream_ts}"
    _mutate(lambda d: d["indicators"].__setitem__(key, {
        "kind": "stream", "channel": channel, "thread_ts": thread_ts or "",
        "stream_ts": stream_ts, "at": time.time()}))


def note_stream_stop(channel: str, stream_ts: str) -> None:
    if not channel or not stream_ts or _shutting_down():
        return
    _mutate(lambda d: d["indicators"].pop(f"stream|{channel}|{stream_ts}", None))


# ── Slack transport turns ──────────────────────────────────────────────────


def turn_begin(session_key: str, channel: str, reply_ts: str, user_id: str, text: str) -> None:
    if not session_key or not channel or not reply_ts:
        return
    resumed = session_key in _resuming
    entry = {"channel": channel, "thread_ts": reply_ts, "user": user_id or "",
             "text": (text or "")[:500], "at": time.time(), "resumed": resumed}
    def _w(d):
        d["turns"][session_key] = entry
    _mutate(_w)


def turn_end(session_key: str, sessions: Any = None) -> None:
    if not session_key:
        return
    if _shutting_down(sessions):
        return  # killed by the restart: keep it for the next boot
    _resuming.discard(session_key)
    def _w(d):
        turn = d["turns"].pop(session_key, None)
        bg = d["background"].get(session_key)
        # Background work launched DURING this turn keeps running after it ends,
        # so only an older launch is considered settled by a later finished turn.
        if bg and turn and bg.get("at", 0) < turn.get("at", 0):
            d["background"].pop(session_key, None)
    _mutate(_w)


# ── harness background work ────────────────────────────────────────────────


def note_background(session_key: str | None, channel_id: str | None, desc: str) -> None:
    if not session_key or not str(session_key).startswith("slack:") or not channel_id:
        return
    _mutate(lambda d: d["background"].__setitem__(session_key, {
        "channel": channel_id, "thread_ts": str(session_key).split(":", 1)[1],
        "desc": (desc or "")[:200], "at": time.time()}))


# ── dashboard slots whose in-flight marker outlived the process ───────────


def note_interrupted_slot(slot: Any) -> None:
    try:
        key = getattr(slot, "key", None) or getattr(slot, "name", None)
        if not key:
            return
        _pending_slots[str(key)] = {"at": time.time()}
        if _boot_done and _orch is not None:
            _spawn(_resume_slots(_orch, delay=15.0))
    except Exception:
        logger.debug("note_interrupted_slot failed", exc_info=True)


# ── boot ───────────────────────────────────────────────────────────────────


def on_socket_ready(orch: Any, seen: Any) -> None:
    global _orch, _seen
    _orch, _seen = orch, seen
    try:
        _spawn(_boot(orch, seen))
    except Exception:
        logger.warning("restart-resume: could not schedule boot task", exc_info=True)


async def _clear_indicators(slack: Any, indicators: dict) -> int:
    n = 0
    for ent in indicators.values():
        try:
            if ent.get("kind") == "stream":
                await slack.stop_stream(ent["channel"], ent["stream_ts"])
            else:
                await slack.set_thread_status(ent["channel"], ent["thread_ts"], "")
            n += 1
        except Exception:
            logger.debug("restart-resume: clear failed for %s", ent, exc_info=True)
    return n


def _resume_text(kind: str, detail: str) -> str:
    if kind == "background":
        return (
            f"{RESUME_TAG} Gateway Kiro Crew vừa khởi động lại. Tác vụ nền bạn đã chạy trước đó "
            f"({detail}) đã bị dừng cùng tiến trình cũ. Hãy kiểm tra kết quả hiện tại; nếu việc "
            "đó chưa xong thì chạy lại và tiếp tục công việc dang dở. KHÔNG lặp lại thao tác đã "
            "hoàn tất (comment, PR, push, deploy đã làm)."
        )
    return (
        f"{RESUME_TAG} Gateway Kiro Crew vừa khởi động lại giữa lượt trước, nên lượt đó bị cắt "
        "ngang. Hãy xem lại trạng thái thực tế (git, PR, file, tiến trình) rồi tiếp tục phần việc "
        "còn dở của yêu cầu sau; KHÔNG lặp lại thao tác đã hoàn tất.\n\nYêu cầu gốc: "
        + (detail or "(không lưu được nội dung)")
    )


async def _route_resume(orch: Any, seen: Any, session_key: str, channel: str,
                        thread_ts: str, user: str, text: str,
                        notice: str = "♻️ _Gateway vừa khởi động lại giữa chừng — đang tự tiếp tục việc dang dở…_") -> bool:
    from kiro_crew.slack import events as _ev

    try:
        from kiro_crew.slack.team_ids import slack_team_id_for

        team = slack_team_id_for(channel)
    except Exception:
        team = ""
    if not user:
        user = getattr(orch, "_owner_id", "") or ""
    if not user:
        return False
    try:
        if orch.slack:
            await orch.slack.post_message(channel, notice, thread_ts)
    except Exception:
        logger.debug("restart-resume: notice post failed", exc_info=True)
    _resuming.add(session_key)
    event = {
        "type": "message", "user": user, "channel": channel, "text": text,
        "thread_ts": thread_ts, "ts": f"{time.time():.6f}", "team": team,
        "kc_auto_resume": True,
    }
    await _ev._route_message(orch, event, seen, is_mention=True)
    return True


# ── a turn that ended in an error (gateway kept running) ─────────────────

ERROR_RESUME_DELAY_SECS = 20.0


def turn_failed(session_key: str, channel: str, reply_ts: str, user_id: str,
                text: str, exc: BaseException) -> None:
    """Resume a Slack turn that died on an error, ONCE.

    Not resumed: a turn that is itself an auto-resume, an error while the
    gateway is shutting down (the boot path owns that), a session resumed for an
    error within ``SLOT_RESUME_COOLDOWN``, or before the boot hook wired orch.
    """
    try:
        if _orch is None or _shutting_down() or not session_key or not channel:
            return
        if session_key in _resuming or (text or "").startswith(RESUME_TAG):
            logger.warning("restart-resume: %s failed again after an auto-resume; not retrying",
                           session_key)
            return
        guard_key = f"error:{session_key}"
        with _lock:
            d = _load()
            if time.time() - d["slot_resumes"].get(guard_key, 0) < SLOT_RESUME_COOLDOWN:
                logger.warning("restart-resume: %s errored again within cooldown; not retrying",
                               session_key)
                return
            d["slot_resumes"][guard_key] = time.time()
            _save(d)
        kind = type(exc).__name__
        _spawn(_resume_after_error(session_key, channel, reply_ts, user_id, text, kind))
    except Exception:
        logger.debug("turn_failed hook failed", exc_info=True)


async def _resume_after_error(session_key: str, channel: str, thread_ts: str, user: str,
                              text: str, kind: str) -> None:
    await asyncio.sleep(ERROR_RESUME_DELAY_SECS)
    if _shutting_down():
        return
    body = (
        f"{RESUME_TAG} Lượt trước kết thúc vì lỗi ({kind}). Hãy xem lại trạng thái thực tế "
        "(git, PR, file, tiến trình) rồi tiếp tục phần việc còn dở của yêu cầu sau; KHÔNG lặp "
        "lại thao tác đã hoàn tất. Nếu lỗi lặp lại thì dừng và báo rõ lỗi.\n\nYêu cầu gốc: "
        + ((text or "")[:500] or "(không lưu được nội dung)")
    )
    try:
        await _route_resume(
            _orch, _seen, session_key, channel, thread_ts, user, body,
            notice=f"♻️ _Lượt trước bị lỗi ({kind}) — đang tự thử tiếp tục 1 lần…_",
        )
        logger.warning("restart-resume: auto-resumed %s after %s", session_key, kind)
    except Exception:
        logger.warning("restart-resume: error-resume of %s failed", session_key, exc_info=True)


async def _resume_slots(orch: Any, delay: float = 0.0) -> int:
    if delay:
        await asyncio.sleep(delay)
    state = getattr(orch, "dashboard_state", None)
    if state is None or not _pending_slots:
        return 0
    from kiro_crew.dashboard.chat_api.continue_turn import continue_slot_turn

    n = 0
    for key in list(_pending_slots):
        info = _pending_slots.pop(key)
        if time.time() - info.get("at", 0) > MAX_AGE_SECS:
            continue
        try:
            slot = state.get_slot(key)
        except Exception:
            slot = None
        if slot is None:
            continue
        # Crash-loop guard: one auto-resume per slot per SLOT_RESUME_COOLDOWN.
        with _lock:
            d = _load()
            last = d["slot_resumes"].get(key, 0)
            if time.time() - last < SLOT_RESUME_COOLDOWN:
                logger.info("restart-resume: slot %s auto-resumed %.0fs ago; not again", key,
                            time.time() - last)
                continue
            d["slot_resumes"][key] = time.time()
            d["slot_resumes"] = {k: v for k, v in d["slot_resumes"].items()
                                 if time.time() - v < MAX_AGE_SECS}
            _save(d)
        try:
            body = await continue_slot_turn(
                state, slot, directive_user_origin=True, via="kc_auto_resume",
                require_interrupted=True,
            )
            n += 1
            logger.info("restart-resume: resumed dashboard slot %s (%s)", key, body)
        except Exception as exc:
            logger.info("restart-resume: slot %s not resumed: %s", key, exc)
    return n


async def _boot(orch: Any, seen: Any) -> None:
    try:
        await _boot_inner(orch, seen)
    except Exception:
        logger.warning("restart-resume: boot failed", exc_info=True)


async def _boot_inner(orch: Any, seen: Any) -> None:
    global _boot_done
    logger.warning("restart-resume: boot scheduled (%.0fs)", BOOT_DELAY_SECS)
    await asyncio.sleep(BOOT_DELAY_SECS)
    # Set AC (_kc_resume_requests_v1): start the stall-request poller once the
    # gateway is up. Absent module = Set AC not installed, nothing to start.
    try:
        from kiro_crew import _kc_resume_requests as _rr

        _spawn(_rr.loop(orch, seen))
    except Exception:
        logger.debug("Set AC: request loop not started", exc_info=True)
    with _lock:
        data = _load()
        _save({"indicators": {}, "turns": {}, "background": {},
               "slot_resumes": data.get("slot_resumes", {})})
    slack = getattr(orch, "slack", None)
    now = time.time()
    cleared = await _clear_indicators(slack, data["indicators"]) if slack else 0
    resumed = 0
    # Slack transport turns first, then background work not covered by a turn.
    jobs: list[tuple[str, dict, str]] = []
    for sk, ent in data["turns"].items():
        jobs.append((sk, ent, "turn"))
    for sk, ent in data["background"].items():
        if sk in data["turns"]:
            continue
        if now - ent.get("at", 0) > BACKGROUND_WINDOW_SECS:
            continue
        jobs.append((sk, ent, "background"))
    for sk, ent, kind in jobs:
        if resumed >= MAX_RESUMES:
            break
        if now - ent.get("at", 0) > MAX_AGE_SECS:
            continue
        if kind == "turn" and ent.get("resumed"):
            logger.info("restart-resume: %s was itself an auto-resume; not resuming again", sk)
            continue
        if ent.get("text", "").startswith(RESUME_TAG):
            continue
        guard_key = f"{kind}:{sk}"
        if now - data["slot_resumes"].get(guard_key, 0) < SLOT_RESUME_COOLDOWN:
            logger.info("restart-resume: %s auto-resumed recently; not again", guard_key)
            continue
        _mutate(lambda d, g=guard_key: d["slot_resumes"].__setitem__(g, time.time()))
        # A linked dashboard slot is resumed by the slot path below.
        if f"slack_{ent.get('thread_ts', '')}" in _pending_slots:
            continue
        try:
            slack and await slack.set_thread_status(ent["channel"], ent["thread_ts"], "")
            text = _resume_text(kind, ent.get("desc") if kind == "background" else ent.get("text", ""))
            if await _route_resume(orch, seen, sk, ent["channel"], ent["thread_ts"],
                                   ent.get("user", ""), text):
                resumed += 1
                logger.info("restart-resume: resumed %s %s", kind, sk)
        except Exception:
            logger.warning("restart-resume: resume of %s failed", sk, exc_info=True)
    resumed += await _resume_slots(orch)
    _boot_done = True
    logger.warning(
        "restart-resume: boot done — cleared %d stuck indicator(s), resumed %d interrupted job(s)",
        cleared, resumed,
    )


# ── client wrapping ────────────────────────────────────────────────────────


def install_client_hooks() -> None:
    from kiro_crew.slack.client import RealSlackClient as C

    if getattr(C, MARKER, False):
        return
    _start, _stop, _status = C.start_stream, C.stop_stream, C.set_thread_status

    async def start_stream(self, channel, thread_ts, *a, **kw):
        ts = await _start(self, channel, thread_ts, *a, **kw)
        try:
            note_stream_start(channel, thread_ts, ts)
        except Exception:
            pass
        return ts

    async def stop_stream(self, channel, ts, *a, **kw):
        ok = await _stop(self, channel, ts, *a, **kw)
        try:
            note_stream_stop(channel, ts)
        except Exception:
            pass
        return ok

    async def set_thread_status(self, channel, thread_ts, status):
        await _status(self, channel, thread_ts, status)
        try:
            note_status(channel, thread_ts, status)
        except Exception:
            pass

    C.start_stream, C.stop_stream, C.set_thread_status = start_stream, stop_stream, set_thread_status
    setattr(C, MARKER, True)
