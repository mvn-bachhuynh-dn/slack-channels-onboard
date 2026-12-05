"""Proof for Set AC's selection rules: which stall requests actually wake a thread.

    python3 gateway-patches/sets/patch-src/test_kc_resume_requests.py
"""
import importlib.util
import os
import sys
import time

spec = importlib.util.spec_from_file_location(
    "rr", os.path.join(os.path.dirname(os.path.abspath(__file__)), "kc_resume_requests.py"))
rr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rr)

NOW = 1_800_000_000.0
def iso(seconds_ago):
    return time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime(NOW - seconds_ago))
def req(thread="1.1", channel="C1", reason="unfinished_text", age=300, **extra):
    return {"thread_ts": thread, "channel": channel, "reason": reason, "at": iso(age), **extra}

fails = 0
def ok(cond, msg):
    global fails
    print(("PASS " if cond else "FAIL ") + msg)
    fails += 0 if cond else 1

def pick(requests, ledger=None, resuming=()):
    ledger = {} if ledger is None else ledger
    return rr.select_requests(requests, ledger, NOW, set(resuming)), ledger

chosen, ledger = pick([req()])
ok(chosen == [("1.1", "C1", rr.RESUME_TEXT)], "a fresh, resumable request is chosen")
ok(len(ledger.get("1.1", [])) == 1, "the pick is recorded in the ledger")

chosen, _ = pick([req(reason="backend_error")])
ok(chosen == [], "a backend failure is never resumed, whatever the file says")

chosen, _ = pick([req(age=3 * 3600)])
ok(chosen == [], "a request older than two hours is stale")

chosen, _ = pick([req(), req(), req()])
ok(chosen == [("1.1", "C1", rr.RESUME_TEXT)], "the same thread asked three times wakes once")

chosen, _ = pick([req(channel="")])
ok(chosen == [], "a request with no channel cannot be routed")

chosen, _ = pick([req()], ledger={"1.1": [NOW - 30 * 60]})
ok(chosen == [], "cooldown: resumed 30 minutes ago -> not again")

chosen, _ = pick([req()], ledger={"1.1": [NOW - 70 * 60]})
ok(chosen == [("1.1", "C1", rr.RESUME_TEXT)], "cooldown over (70 minutes) -> allowed")

chosen, _ = pick([req()], ledger={"1.1": [NOW - 23 * 3600, NOW - 22 * 3600, NOW - 21 * 3600]})
ok(chosen == [], "daily cap: three resumes in 24h -> stop")

chosen, _ = pick([req()], ledger={"1.1": [NOW - 25 * 3600, NOW - 26 * 3600, NOW - 27 * 3600]})
ok(chosen == [("1.1", "C1", rr.RESUME_TEXT)], "resumes older than 24h do not count toward the cap")

chosen, _ = pick([req(thread=f"{i}.0") for i in range(10)])
ok(len(chosen) == rr.MAX_PER_PASS, "never more than MAX_PER_PASS threads per pass")

chosen, _ = pick([req()], resuming={"1.1"})
ok(chosen == [], "a thread that is mid auto-resume is skipped")

chosen, ledger = pick([req(thread="a.1"), req(thread="b.1", reason="ended_on_tool")])
ok(sorted(t for t, _, _ in chosen) == ["a.1", "b.1"], "different threads are independent")

ledger = {"old": [NOW - 10 * 86400], "new": [NOW - 60]}
rr.prune_ledger(ledger, NOW)
ok("old" not in ledger and "new" in ledger, "the ledger forgets threads idle for days")

PT = "[auto-resume] Đọc trạng thái CI live rồi báo kết quả và tiếp tục."
ledger3 = {"1.1": [NOW - 23 * 3600, NOW - 22 * 3600, NOW - 21 * 3600]}

chosen, _ = pick([req(situation="pipeline", text=PT, reason="pipeline")])
ok(chosen == [("1.1", "C1", PT)], "a pipeline request sends its own text")

chosen, _ = pick([req(situation="choice", text=PT, reason="choice")])
ok(chosen == [("1.1", "C1", PT)], "a choice request sends its own text")

chosen, _ = pick([req(situation="stall", text=PT)])
ok(chosen == [("1.1", "C1", PT)], "a stall request may carry its own text too")

chosen, _ = pick([req(text=PT)])
ok(chosen[0][2] == rr.RESUME_TEXT, "text without a situation keeps the fixed text")

chosen, _ = pick([req(situation="weird", text=PT)])
ok(chosen[0][2] == rr.RESUME_TEXT, "an unknown situation keeps the fixed text")

chosen, _ = pick([req(situation="stall", text="no prefix here")])
ok(chosen[0][2] == rr.RESUME_TEXT, "text not starting with [auto-resume] is ignored")

chosen, _ = pick([req(situation="stall", text=123)])
ok(chosen[0][2] == rr.RESUME_TEXT, "non-string text is ignored")

chosen, _ = pick([req(situation="stall", text="[auto-resume] " + "x" * 3000)])
ok(chosen[0][2] == rr.RESUME_TEXT, "an oversized text is ignored")

chosen, _ = pick([req(reason="pipeline", situation="pipeline")])
ok(chosen == [], "a pipeline request without its own text is not resumable")

chosen, _ = pick([req(reason="pipeline", situation="weird", text=PT)])
ok(chosen == [], "an unknown situation with a non-stall reason is not resumable")

chosen, _ = pick([req(reason="backend_error", situation="pipeline", text=PT)])
ok(chosen == [], "backend_error is never resumed, even with a situation and text")

chosen, _ = pick([req(cap=5)], ledger=dict(ledger3))
ok(len(chosen) == 1, "cap 5: three resumes in 24h still allowed")

chosen, _ = pick([req(cap=1)], ledger={"1.1": [NOW - 2 * 3600]})
ok(chosen == [], "cap 1: one resume in 24h -> stop")

chosen, _ = pick([req(cap=0)], ledger={"1.1": [NOW - 2 * 3600]})
ok(chosen == [], "cap below 1 clamps to 1")

chosen, _ = pick([req(cap=99)], ledger={"1.1": [NOW - (2 + i) * 3600 for i in range(9)]})
ok(len(chosen) == 1, "cap above 10 clamps to 10 (nine resumes allowed, tenth ok)")

chosen, _ = pick([req(cap=99)], ledger={"1.1": [NOW - (2 + i) * 3600 for i in range(10)]})
ok(chosen == [], "cap 99 clamps to 10: ten resumes in 24h -> stop")

for bad in (True, "5", 2.5, None, [1]):
    chosen, _ = pick([req(cap=bad)], ledger=dict(ledger3))
    ok(chosen == [], f"bad cap {bad!r} falls back to DAILY_CAP")

chosen, _ = pick([req(cap=True)], ledger={"1.1": [NOW - 2 * 3600]})
ok(len(chosen) == 1, "cap True is not read as 1")

print("ALL PASS" if not fails else f"{fails} FAILED")
sys.exit(1 if fails else 0)
