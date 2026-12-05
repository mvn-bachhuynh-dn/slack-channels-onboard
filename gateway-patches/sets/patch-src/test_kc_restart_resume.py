import asyncio, importlib.util, json, os, sys, tempfile, time, types

home = tempfile.mkdtemp()
os.environ["KIROCREW_HOME"] = home
spec = importlib.util.spec_from_file_location(
    "rr", os.path.join(os.path.dirname(os.path.abspath(__file__)), "kc_restart_resume.py"))
rr = importlib.util.module_from_spec(spec); spec.loader.exec_module(rr)

# fake kiro_crew.shutdown_event + slack.events + team_ids
kc = types.ModuleType("kiro_crew")
class Ev:
    flag = False
    def is_set(self): return self.flag
kc.shutdown_event = Ev()
sys.modules["kiro_crew"] = kc
routed = []
ev = types.ModuleType("kiro_crew.slack.events")
async def _route_message(orch, event, seen, is_mention=False):
    routed.append((event, is_mention))
ev._route_message = _route_message
slackpkg = types.ModuleType("kiro_crew.slack"); slackpkg.events = ev
sys.modules["kiro_crew.slack"] = slackpkg; sys.modules["kiro_crew.slack.events"] = ev
kc.slack = slackpkg
tid = types.ModuleType("kiro_crew.slack.team_ids"); tid.slack_team_id_for = lambda c: "T1"
sys.modules["kiro_crew.slack.team_ids"] = tid

def led(): return json.loads(open(os.path.join(home, "kc-restart-resume.json")).read())
ok = lambda c, m: print(("PASS " if c else "FAIL ") + m) or (c or sys.exit(1))

# 1. normal turn: begin -> end removes entry
rr.turn_begin("slack:1.1", "C1", "1.1", "U1", "hello")
ok("slack:1.1" in led()["turns"], "turn recorded on begin")
rr.turn_end("slack:1.1", types.SimpleNamespace(_closing=False))
ok("slack:1.1" not in led()["turns"], "normal end clears turn")

# 2. shutdown during turn keeps entry
rr.turn_begin("slack:2.2", "C2", "2.2", "U2", "deploy it")
rr.turn_end("slack:2.2", types.SimpleNamespace(_closing=True))
ok("slack:2.2" in led()["turns"], "shutdown end keeps turn")

# 3. background launched during a turn survives that turn's normal end
rr.turn_begin("slack:3.3", "C3", "3.3", "U3", "watch ci")
time.sleep(0.01)
rr.note_background("slack:3.3", "C3", "background command")
rr.turn_end("slack:3.3", types.SimpleNamespace(_closing=False))
ok("slack:3.3" in led()["background"], "bg launched in turn survives turn end")
# a LATER finished turn settles it
rr.turn_begin("slack:3.3", "C3", "3.3", "U3", "next")
rr.turn_end("slack:3.3", types.SimpleNamespace(_closing=False))
ok("slack:3.3" not in led()["background"], "later finished turn settles old bg")
rr.note_background("slack:3.3", "C3", "background command")

# 4. status indicator: set -> clear; set then shutdown keeps
rr.note_status("C4", "4.4", "is working")
rr.note_status("C4", "4.4", "is working")  # no-op rewrite
ok("status|C4|4.4" in led()["indicators"], "status recorded")
rr.note_status("C4", "4.4", "")
ok("status|C4|4.4" not in led()["indicators"], "status cleared")
rr.note_status("C5", "5.5", "is working")
kc.shutdown_event.flag = True
rr.note_status("C5", "5.5", "")
ok("status|C5|5.5" in led()["indicators"], "status kept when cleared during shutdown")
rr.note_stream_start("C6", "6.6", "6.7")
kc.shutdown_event.flag = False

# 5. a resumed turn interrupted again is not resumed again
rr._resuming.add("slack:7.7")
rr.turn_begin("slack:7.7", "C7", "7.7", "U7", "x")
ok(led()["turns"]["slack:7.7"]["resumed"] is True, "auto-resume turn flagged")
rr._resuming.clear()

# 6. boot: clears indicators, resumes turn 2.2 and bg 3.3, skips 7.7
class Slack:
    def __init__(s): s.calls = []
    async def set_thread_status(s, c, t, st): s.calls.append(("status", c, t, st))
    async def stop_stream(s, c, ts): s.calls.append(("stop", c, ts)); return True
    async def post_message(s, c, text, t): s.calls.append(("post", c, t))
orch = types.SimpleNamespace(slack=Slack(), _owner_id="UOWN", dashboard_state=None)
rr.BOOT_DELAY_SECS = 0
asyncio.run(rr._boot(orch, object()))
calls = orch.slack.calls
ok(("status", "C5", "5.5", "") in calls, "boot clears stuck status")
ok(("stop", "C6", "6.7") in calls, "boot stops stuck stream")
users = {e["thread_ts"]: (e["user"], e["text"][:13], m) for e, m in routed}
ok("2.2" in users and users["2.2"][0] == "U2" and users["2.2"][2] is True, "turn resumed as original user via intake")
ok("3.3" in users and users["3.3"][0] == "UOWN", "bg resumed (owner as sender)")
ok("7.7" not in users, "re-interrupted auto-resume not resumed again")
ok(all(t.startswith("[auto-resume]") for _, t, _ in users.values()), "resume text labelled")
ok(led()["turns"] == {} and led()["indicators"] == {}, "ledger reset after boot")

# 7. second boot right after: cooldown blocks a repeat
rr.turn_begin("slack:2.2", "C2", "2.2", "U2", "deploy it")
rr.turn_end("slack:2.2", types.SimpleNamespace(_closing=True))
routed.clear()
asyncio.run(rr._boot(orch, object()))
ok(not routed, "cooldown prevents crash-loop re-resume")
# 8. turn error -> resumed once, labelled, as original user; second error not retried
rr.ERROR_RESUME_DELAY_SECS = 0
rr._orch, rr._seen = orch, object()
routed.clear(); orch.slack.calls.clear()
async def _err_flow():
    rr.turn_failed("slack:9.9", "C9", "9.9", "U9", "fix the bug", RuntimeError("boom"))
    await asyncio.gather(*list(rr._tasks))
asyncio.run(_err_flow())
ok(len(routed) == 1 and routed[0][0]["user"] == "U9" and routed[0][0]["text"].startswith("[auto-resume]"),
   "errored turn auto-resumed once as original user")
ok("RuntimeError" in routed[0][0]["text"] and any(c[0] == "post" for c in orch.slack.calls),
   "error kind in prompt + notice posted")
routed.clear()
async def _err_again():
    rr.turn_failed("slack:9.9", "C9", "9.9", "U9", "[auto-resume] x", RuntimeError("boom"))
    rr.turn_failed("slack:9.9", "C9", "9.9", "U9", "fix the bug", RuntimeError("boom"))
    await asyncio.gather(*list(rr._tasks))
asyncio.run(_err_again())
ok(not routed, "failed auto-resume / repeat error within cooldown not retried")
kc.shutdown_event.flag = True
rr.turn_failed("slack:10.1", "C9", "10.1", "U9", "x", RuntimeError("boom"))
ok(not rr._tasks, "no error-resume while shutting down")
kc.shutdown_event.flag = False
print("ALL PASS")
