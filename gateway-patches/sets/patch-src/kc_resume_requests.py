"""Set AC (_kc_resume_requests_v1): wake Slack threads the stall detector found.

The app's zero-token stall detector (``backend/stall_watch.py``, cron entry
``backend/stall_watch.py:run``) appends a request for every thread
whose agent stopped halfway (mode ``resume`` only; in the default ``dry`` mode it
just tells the owner). A cron cannot message a live channel session and the
gateway drops bot messages, so the wake-up happens here, inside the gateway, on
the same path Set AA uses after a restart: a synthetic ``[auto-resume]`` message
from the owner through ``events._route_message``, which applies every admission
and access gate a typed message gets.

This module owns only the SELECTION rules (pure, unit-tested) and a small poll
loop. Limits, all deliberate:

  * a request older than STALE_SECS is ignored (the thread has moved on);
  * a backend failure is never resumed (it would repeat the failure);
  * one wake per thread per COOLDOWN_SECS, at most DAILY_CAP per 24 hours (a
    request may carry its channel's own ``cap``, clamped to 1..10);
  * at most MAX_PER_PASS threads per poll, so a bad detector cannot flood Slack.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

POLL_SECS = 30.0
STALE_SECS = 2 * 3600
COOLDOWN_SECS = 60 * 60
DAILY_CAP = 3
MAX_PER_PASS = 3
LEDGER_KEEP_SECS = 3 * 86400
RESUMABLE = ("ended_on_tool", "unanswered_user", "unfinished_text")
# Situations the detector may label a request with. "stall" keeps the old
# reasons; "pipeline" and "choice" carry their own prompt in ``text``. Anything
# else (or no situation) behaves exactly as before this field existed.
SITUATIONS = ("stall", "pipeline", "choice")
TEXT_PREFIX = "[auto-resume]"
TEXT_MAX = 2000
CAP_MIN, CAP_MAX = 1, 10
RESUME_TEXT = (
    "[auto-resume] Phát hiện luồng này đứng im khi việc chưa xong. Hãy xem lại trạng thái "
    "thực tế (git, PR, file, tiến trình), rồi tiếp tục phần còn dang dở. Nếu thật ra đã "
    "xong, chỉ cần nói ngắn là đã xong."
)


def _crew_home() -> Path:
    return Path(os.environ.get("KIROCREW_HOME") or Path.home() / ".kiro" / "crew")


def _parse(at: Any) -> float:
    try:
        ts = datetime.fromisoformat(str(at))
    except ValueError:
        return 0.0
    return (ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)).timestamp()


def prune_ledger(ledger: dict, now: float) -> None:
    for thread in list(ledger):
        ledger[thread] = [t for t in ledger[thread] if now - t < LEDGER_KEEP_SECS]
        if not ledger[thread]:
            del ledger[thread]


def request_text(r: dict) -> str:
    """The prompt to send: the request's own ``text`` when it is a well-formed
    [auto-resume] message for a known situation, else the fixed RESUME_TEXT."""
    text = r.get("text")
    if (
        r.get("situation") in SITUATIONS
        and isinstance(text, str)
        and text.startswith(TEXT_PREFIX)
        and len(text) <= TEXT_MAX
    ):
        return text
    return RESUME_TEXT


def request_cap(r: dict) -> int:
    """The per-24h cap for this thread: the request's ``cap`` clamped to 1..10
    (a bool or any non-int is ignored), else DAILY_CAP."""
    cap = r.get("cap")
    if isinstance(cap, int) and not isinstance(cap, bool):
        return max(CAP_MIN, min(CAP_MAX, cap))
    return DAILY_CAP


def _resumable(r: dict) -> bool:
    reason = r.get("reason")
    if reason == "backend_error":
        return False
    if reason in RESUMABLE:
        return True
    # pipeline / choice requests are not stalls, so their reason is the
    # situation's own; they are resumable only with a valid own prompt.
    return r.get("situation") in ("pipeline", "choice") and request_text(r) != RESUME_TEXT


def select_requests(requests: list[dict], ledger: dict, now: float, resuming: set) -> list[tuple[str, str, str]]:
    """The (thread_ts, channel, text) triples to wake now; records the picks in *ledger*."""
    chosen: list[tuple[str, str, str]] = []
    seen: set[str] = set()
    for r in requests:
        thread, channel = str(r.get("thread_ts") or ""), str(r.get("channel") or "")
        if not thread or not channel or thread in seen:
            continue
        if not _resumable(r) or thread in resuming:
            continue
        if now - _parse(r.get("at")) > STALE_SECS:
            continue
        history = [t for t in ledger.get(thread, []) if now - t < 86400]
        if history and now - max(history) < COOLDOWN_SECS:
            continue
        if len(history) >= request_cap(r):
            continue
        seen.add(thread)
        chosen.append((thread, channel, request_text(r)))
        if len(chosen) >= MAX_PER_PASS:
            break
    for thread, _, _ in chosen:
        ledger.setdefault(thread, []).append(now)
    return chosen


def _load(path: Path, default: Any) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _save(path: Path, data: Any) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    os.chmod(tmp, 0o600)
    os.replace(tmp, path)


async def poll_once(orch: Any, seen_cache: Any) -> int:
    """One pass: wake the selected threads. Returns how many were woken."""
    home = _crew_home()
    requests_path, ledger_path = home / "resume-requests.json", home / "resume-ledger.json"
    requests = _load(requests_path, [])
    if not requests:
        return 0
    ledger = _load(ledger_path, {})
    prune_ledger(ledger, time.time())
    try:
        from kiro_crew import _kc_restart_resume as aa
    except Exception:  # noqa: BLE001 - Set AA absent: nothing to route through
        logger.warning("Set AC: Set AA module missing; requests left in place")
        return 0
    chosen = select_requests(requests, ledger, time.time(), set(getattr(aa, "_resuming", set())))
    # The file is consumed either way: a request not chosen is stale, capped or
    # a duplicate, and the detector re-reports a thread that is still stuck.
    _save(requests_path, [])
    _save(ledger_path, ledger)
    woken = 0
    for thread, channel, text in chosen:
        try:
            ok = await aa._route_resume(
                orch,
                seen_cache,
                f"slack:{thread}",
                channel,
                thread,
                "",
                text,
                notice="♻️ _Luồng này đứng im khi việc chưa xong — đang tự tiếp tục…_",
            )
            woken += 1 if ok else 0
            logger.warning("Set AC: woke %s/%s (%s)", channel, thread, "ok" if ok else "not routed")
        except Exception:  # noqa: BLE001
            logger.warning("Set AC: resume of %s failed", thread, exc_info=True)
    return woken


async def loop(orch: Any, seen_cache: Any) -> None:
    """Poll forever; never raises."""
    while True:
        try:
            await poll_once(orch, seen_cache)
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001
            logger.warning("Set AC: poll failed", exc_info=True)
        try:
            from kiro_crew import _kc_dispatch  # optional companion module; absent here, so ImportError

            await _kc_dispatch.poll_once(orch, seen_cache)
        except asyncio.CancelledError:
            raise
        except ImportError:
            pass
        except Exception:  # noqa: BLE001
            logger.warning("Set AD: poll failed", exc_info=True)
        await asyncio.sleep(POLL_SECS)
