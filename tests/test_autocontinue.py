"""Tests for per-channel auto-continue: policy, detectors, request shape, cron adoption.

The stall-watch cron script is loaded by path like the gateway loads it, with
``kiro_crew.cron_script`` stubbed when the gateway package is not importable.
"""

from __future__ import annotations

import asyncio
import importlib.util
import json
import sys
import types
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

_BACKEND = Path(__file__).resolve().parents[1] / "backend"


def _load(name: str):
    key = f"_test_autocontinue_{name}"
    spec = importlib.util.spec_from_file_location(key, _BACKEND / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[key] = mod
    spec.loader.exec_module(mod)
    return mod


try:  # the cron script imports Skip from the gateway
    import kiro_crew.cron_script  # noqa: F401
except Exception:  # noqa: BLE001
    _pkg = types.ModuleType("kiro_crew")
    _cs = types.ModuleType("kiro_crew.cron_script")

    class _Skip(Exception):
        pass

    _cs.Skip = _Skip
    _pkg.cron_script = _cs
    sys.modules.setdefault("kiro_crew", _pkg)
    sys.modules.setdefault("kiro_crew.cron_script", _cs)

core = _load("core")
hooks = _load("hooks")
ops = hooks.gateway_ops
routes = _load("routes")
sw = _load("stall_watch")
Skip = sys.modules["kiro_crew.cron_script"].Skip

NOW = datetime(2026, 12, 5, 12, 0, tzinfo=timezone.utc)


def _rec(role: str, content: str = "", minutes_ago: float = 60):
    return {"role": role, "content": content, "ts": (NOW - timedelta(minutes=minutes_ago)).isoformat()}


# ------------------------------------------------------------- policy


def test_defaults_are_the_approved_ones_and_both_copies_agree():
    assert core.DEFAULT_AUTOCONTINUE == {
        "enabled": True, "stall": True, "pipeline": True, "choice": False, "idle_minutes": 25, "daily_cap": 3,
    }
    assert sw.DEFAULT_POLICY == core.DEFAULT_AUTOCONTINUE
    assert dict(sw._INT_RANGES) == core.AUTOCONTINUE_INTS


@pytest.mark.parametrize(
    "raw",
    [
        {}, {"idle_minutes": 1, "daily_cap": 99}, {"idle_minutes": 9999, "daily_cap": 0},
        {"enabled": "yes", "idle_minutes": True, "daily_cap": 2.5}, {"choice": 1, "stall": None},
        {"enabled": False, "stall": False, "pipeline": False, "choice": True, "idle_minutes": 60, "daily_cap": 7},
        "junk", None, [1],
    ],
)
def test_lenient_parse_matches_in_both_modules(raw):
    assert sw.normalize_policy(raw) == core.normalize_autocontinue(raw)


def test_lenient_parse_clamps_and_drops_bad_types():
    p = core.normalize_autocontinue({"idle_minutes": 1, "daily_cap": 99, "enabled": "yes", "choice": True})
    assert p["idle_minutes"] == 5 and p["daily_cap"] == 10
    assert p["enabled"] is True and p["choice"] is True
    p = core.normalize_autocontinue({"idle_minutes": 10**6, "daily_cap": -4})
    assert p["idle_minutes"] == 240 and p["daily_cap"] == 1
    # bool is not an int
    assert core.normalize_autocontinue({"idle_minutes": True, "daily_cap": False}) == core.DEFAULT_AUTOCONTINUE


def test_strict_validation_for_the_api():
    assert core.validate_autocontinue({"idle_minutes": 1, "daily_cap": 50, "choice": True}) == {
        "idle_minutes": 5, "daily_cap": 10, "choice": True,
    }
    for bad in (
        {}, [], "x", None, {"nope": 1}, {"enabled": "true"}, {"enabled": 1}, {"choice": None},
        {"idle_minutes": True}, {"idle_minutes": "30"}, {"daily_cap": 2.5}, {"daily_cap": None},
    ):
        with pytest.raises(ValueError):
            core.validate_autocontinue(bad)


def test_set_autocontinue_merges_and_never_mutates_input():
    doc = {"channels": {"C1": {"choice": True, "daily_cap": 5}}}
    new = core.set_autocontinue(doc, "C1", {"idle_minutes": 60})
    assert new["channels"]["C1"] == {**core.DEFAULT_AUTOCONTINUE, "choice": True, "daily_cap": 5, "idle_minutes": 60}
    assert doc == {"channels": {"C1": {"choice": True, "daily_cap": 5}}}
    assert core.set_autocontinue(None, "C2", {"enabled": False})["channels"]["C2"]["enabled"] is False
    with pytest.raises(ValueError, match="invalid channel"):
        core.set_autocontinue({}, "D1", {"enabled": False})


def test_doc_normalization_drops_malformed_entries():
    doc = core.normalize_autocontinue_doc(
        {"channels": {"C1": {"enabled": False}, "bad id": {}, "C2": "x", 7: {}}}
    )
    assert list(doc["channels"]) == ["C1"] and doc["channels"]["C1"]["enabled"] is False
    assert core.normalize_autocontinue_doc("junk") == {"channels": {}}
    assert core.autocontinue_for(doc, "C9") == core.DEFAULT_AUTOCONTINUE


def test_channel_rows_carry_the_autocontinue_object():
    cfg = {"slack": {"channels": {"C1": {"agent": "a"}}}}
    doc = {"channels": {"C1": {"choice": True}}}
    rows = {r["id"]: r for r in core.channel_rows(cfg, [{"id": "C2", "name": "x"}], doc)}
    assert rows["C1"]["autocontinue"] == {**core.DEFAULT_AUTOCONTINUE, "choice": True}
    assert rows["C2"]["autocontinue"] == core.DEFAULT_AUTOCONTINUE
    assert core.channel_rows(cfg, [])[0]["autocontinue"] == core.DEFAULT_AUTOCONTINUE


# ----------------------------------------------------------- detectors


def test_stall_detectors():
    assert sw.classify_thread([_rec("user", "hi"), _rec("tool", "ls")], NOW) == "ended_on_tool"
    assert sw.classify_thread([_rec("assistant", "ok"), _rec("user", "làm tiếp đi")], NOW) == "unanswered_user"
    text = "Mình đã sửa xong phần API, còn lại phần test chưa làm."
    assert sw.classify_thread([_rec("assistant", text)], NOW) == "unfinished_text"
    assert sw.classify_thread([_rec("assistant", "Đã xong, đã merge và deploy.")], NOW) is None
    assert sw.classify_thread([_rec("assistant", "Next step: add tests.")], NOW) == "unfinished_text"


def test_age_window_and_ignored_notice_records():
    assert sw.classify_thread([_rec("tool", minutes_ago=25 * 60)], NOW) is None  # older than 24h
    assert sw.classify_thread([_rec("tool", minutes_ago=-5)], NOW) is None  # clock skew
    assert sw.classify_thread([], NOW) is None
    recs = [_rec("tool", minutes_ago=90), _rec("notice", "typing", minutes_ago=1)]
    assert sw.classify_thread(recs, NOW) == "ended_on_tool"
    assert sw.idle_minutes(recs, NOW) == pytest.approx(90)


@pytest.mark.parametrize(
    "text",
    [
        "Đã push PR #12. Đang chờ CI chạy xong rồi mình báo lại.",
        "Mình đợi pipeline deploy staging hoàn tất.",
        "Build vẫn chưa xong, CI đang pending.",
        "Waiting for CI to finish on the PR.",
        "GitHub Actions checks are still pending.",
        "The deploy is running, I will check back.",
        "Pipeline đang chạy, chờ kết quả.",
    ],
)
def test_pipeline_detector_positive(text):
    assert sw.classify_thread([_rec("assistant", text)], NOW) == "pipeline_wait"


# "app đang chạy" still trips the legacy keyword rule behind ``unfinished_text`` (kept as it
# was): the point here is that it is never labelled as a pipeline wait.
@pytest.mark.parametrize(
    "text",
    [
        "Đã deploy xong, app đang chạy ổn định.",
        "CI xanh hết, PR đã merge.",
        "Mình đã sửa lỗi build và chạy lại test, tất cả pass.",
        "Cảm ơn bạn, mình đợi bạn xem lại nhé.",
        "The tests all pass and the work is complete.",
        "Server is running on port 3000.",
        "Xong. Đã merge, build pass (không còn pending check).",
        "Đã xong. Checks passed, workflow đã chạy xong, không còn đang chờ.",
        "Pipeline đã xanh. Tôi sẽ không chờ thêm.",
    ],
)
def test_pipeline_detector_negative(text):
    assert not sw.waits_on_pipeline(text)
    assert sw.classify_thread([_rec("assistant", text)], NOW) != "pipeline_wait"


def test_pipeline_wait_that_asks_the_user_something_is_a_choice_not_a_pipeline():
    text = "Đang chờ CI. Bạn có muốn mình merge ngay khi xanh không?"
    assert sw.classify_thread([_rec("assistant", text)], NOW) == "unanswered_choice"


def test_choice_detector_options_card_and_closing_question():
    card = "Có hai hướng:\n[OPTIONS: Giữ nguyên | Viết lại | recommended=2]"
    assert sw.classify_thread([_rec("assistant", card)], NOW) == "unanswered_choice"
    assert sw.classify_thread([_rec("assistant", "Mình làm A hay B?")], NOW) == "unanswered_choice"
    # a question right before the card, with text after it
    both = "Bạn chọn hướng nào?\n[OPTIONS: A | B]"
    assert sw.classify_thread([_rec("assistant", both)], NOW) == "unanswered_choice"


def test_choice_false_positive_rules_are_consistent_with_the_spec():
    # A finished answer that CLOSES with a question mark is a choice (spec: "question mark");
    # it is off by default and its prompt decides nothing irreversible.
    closing = "Đã xong phần báo cáo. Bạn cần mình bổ sung gì thêm không?"
    assert sw.classify_thread([_rec("assistant", closing)], NOW) == "unanswered_choice"
    # A question mark in the middle of a finished answer is NOT a choice.
    middle = "Tại sao lỗi xảy ra? Vì cache cũ. Mình đã xoá cache và mọi thứ chạy lại bình thường."
    assert sw.classify_thread([_rec("assistant", middle)], NOW) is None
    # ... and a code sample ending in a ternary does not count either when text follows.
    code = "Dùng `a ? b : c` ở dòng 12.\nĐã sửa xong và test pass."
    assert sw.classify_thread([_rec("assistant", code)], NOW) is None


def test_backend_error_is_detected_but_never_resumable():
    err = "API Error: 529 overloaded"
    assert sw.classify_thread([_rec("assistant", err)], NOW) == "backend_error"
    assert sw.classify_thread([_rec("assistant", "You've hit your org limit")], NOW) == "backend_error"
    assert not sw.resumable("backend_error")
    assert sw.build_request(
        {"thread_ts": "1.1", "channel": "C1", "reason": "backend_error", "idle": 90, "policy": sw.normalize_policy({})},
        NOW,
    ) is None


# ------------------------------------------------------ policy filtering


def _threads(**by_reason):
    out = {}
    for ts, recs in by_reason.items():
        out[ts] = recs
    return out


def test_policy_filtering_by_enabled_toggle_and_idle():
    pol = {"channels": {"C1": {"enabled": False}, "C2": {"stall": False}, "C3": {"idle_minutes": 120}, "C4": {"choice": True}}}
    stall = [_rec("tool", minutes_ago=60)]
    choice = [_rec("assistant", "A hay B?", minutes_ago=60)]
    pipe = [_rec("assistant", "Đang chờ CI.", minutes_ago=60)]
    for channel, recs, expected in [
        ("C1", stall, False), ("C2", stall, False), ("C2", pipe, True), ("C3", stall, False),
        ("C0", stall, True), ("C0", choice, False), ("C4", choice, True), ("", stall, True),
    ]:
        found = sw.new_candidates({"1.1": recs}, {"1.1": channel}, pol, {}, NOW)
        assert bool(found) is expected, (channel, recs)


def test_idle_threshold_default_is_25_and_per_channel_overrides():
    young = [_rec("tool", minutes_ago=20)]
    old = [_rec("tool", minutes_ago=30)]
    assert sw.new_candidates({"1": young}, {"1": "C1"}, {}, {}, NOW) == []
    assert len(sw.new_candidates({"1": old}, {"1": "C1"}, {}, {}, NOW)) == 1
    pol = {"channels": {"C1": {"idle_minutes": 5}}}
    assert len(sw.new_candidates({"1": young}, {"1": "C1"}, pol, {}, NOW)) == 1


def test_not_yet_allowed_thread_is_not_flagged_and_is_picked_up_later():
    state: dict = {}
    pol = {"channels": {"C1": {"idle_minutes": 60}}}
    early = {"1": [_rec("tool", minutes_ago=40)]}
    assert sw.new_candidates(early, {"1": "C1"}, pol, state, NOW) == []
    assert state["flagged"] == {}
    later = {"1": [_rec("tool", minutes_ago=40)]}
    found = sw.new_candidates(later, {"1": "C1"}, pol, state, NOW + timedelta(minutes=30))
    assert [c["thread_ts"] for c in found] == ["1"]
    # reported once per stall
    assert sw.new_candidates(later, {"1": "C1"}, pol, state, NOW + timedelta(minutes=60)) == []


def test_backend_error_is_reported_per_idle_threshold_even_when_channel_is_off():
    pol = {"channels": {"C1": {"enabled": False}}}
    recs = {"1": [_rec("assistant", "API Error: 500", minutes_ago=60)]}
    (c,) = sw.new_candidates(recs, {"1": "C1"}, pol, {}, NOW)
    assert c["reason"] == "backend_error"


# ----------------------------------------------------- request payload


def test_request_payload_shape_per_situation():
    pol = sw.normalize_policy({"choice": True, "daily_cap": 7})
    cases = {
        "ended_on_tool": ("stall", sw.STALL_TEXT),
        "unanswered_user": ("stall", sw.STALL_TEXT),
        "unfinished_text": ("stall", sw.STALL_TEXT),
        "pipeline_wait": ("pipeline", sw.PIPELINE_TEXT),
        "unanswered_choice": ("choice", sw.CHOICE_TEXT),
    }
    for reason, (situation, text) in cases.items():
        req = sw.build_request({"thread_ts": "1.5", "channel": "C1", "reason": reason, "idle": 40, "policy": pol}, NOW)
        assert req == {
            "thread_ts": "1.5", "channel": "C1", "reason": reason, "situation": situation,
            "text": text, "cap": 7, "at": NOW.isoformat(),
        }
        assert req["text"].startswith("[auto-resume]")
    assert sw.build_request({"thread_ts": "1", "channel": "", "reason": "ended_on_tool", "idle": 40, "policy": pol}, NOW) is None


def test_prompt_texts():
    assert sw.STALL_TEXT.startswith("[auto-resume] Phát hiện luồng này đứng im khi việc chưa xong.")
    assert "gh pr checks" in sw.PIPELINE_TEXT
    for needle in ("merge", "production", "xoá dữ liệu", "chi tiền", "xác thực", "không thể hoàn tác", "dừng"):
        assert needle in sw.CHOICE_TEXT


# --------------------------------------------------------------- run()


class _Ctx:
    def __init__(self):
        self.sent: list[str] = []

    def notify(self, msg, **kw):
        self.sent.append(msg)


def _crew_home(tmp_path, monkeypatch, *, mode=None, policy=None):
    monkeypatch.setenv("KIROCREW_HOME", str(tmp_path))
    (tmp_path / "sessions").mkdir()
    smap = {}

    def add(ts, recs, channel="C1", cwd="/srv/proj"):
        lines = [json.dumps(r) for r in recs]
        (tmp_path / "sessions" / f"slack_{ts}.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
        smap[f"slack:{ts}"] = {"slack_channel_id": channel, "cwd": cwd}
        (tmp_path / "session_map.json").write_text(json.dumps(smap), encoding="utf-8")

    if mode is not None:
        (tmp_path / "stall-watch.mode").write_text(mode)
    if policy is not None:
        (tmp_path / "channel-autocontinue.json").write_text(json.dumps(policy))
    return add


def _wall(minutes_ago):
    return {"role": "tool", "content": "x", "ts": (datetime.now(timezone.utc) - timedelta(minutes=minutes_ago)).isoformat()}


def test_run_resume_mode_writes_requests_and_report(tmp_path, monkeypatch):
    add = _crew_home(tmp_path, monkeypatch, mode="resume", policy={"channels": {"C2": {"enabled": False}, "C1": {"daily_cap": 4}}})
    add("1.1", [_wall(60)], channel="C1")
    add("2.2", [_wall(60)], channel="C2")
    add("3.3", [{"role": "assistant", "content": "API Error: 500", "ts": _wall(60)["ts"]}], channel="C1")
    ctx = _Ctx()
    sw.run(ctx)
    queued = json.loads((tmp_path / "resume-requests.json").read_text())
    assert [(r["thread_ts"], r["cap"], r["situation"]) for r in queued] == [("1.1", 4, "stall")]
    (msg,) = ctx.sent
    assert msg.startswith("*Stall watch* (chế độ `resume`): 2 thread có vẻ đứng im")
    assert "chạy khô" not in msg.lower()
    # a second run reports nothing new
    with pytest.raises(Skip):
        sw.run(_Ctx())


def test_run_dry_mode_and_missing_mode_file_write_no_requests(tmp_path, monkeypatch):
    add = _crew_home(tmp_path, monkeypatch)  # no mode file: dry
    add("1.1", [_wall(60)])
    ctx = _Ctx()
    sw.run(ctx)
    assert not (tmp_path / "resume-requests.json").exists()
    assert "chế độ `dry`" in ctx.sent[0] and ctx.sent[0].endswith("Dùng để chỉnh ngưỡng._")
    assert sw.read_mode(tmp_path / "stall-watch.mode") == "dry"
    (tmp_path / "stall-watch.mode").write_text("bogus\n")
    assert sw.read_mode(tmp_path / "stall-watch.mode") == "dry"
    (tmp_path / "stall-watch.mode").write_text("resume\n")
    assert sw.read_mode(tmp_path / "stall-watch.mode") == "resume"


def test_run_reads_policy_on_every_run(tmp_path, monkeypatch):
    add = _crew_home(tmp_path, monkeypatch, mode="resume", policy={"channels": {"C1": {"enabled": False}}})
    add("1.1", [_wall(60)])
    with pytest.raises(Skip):
        sw.run(_Ctx())
    (tmp_path / "channel-autocontinue.json").write_text(json.dumps({"channels": {"C1": {"enabled": True}}}))
    sw.run(_Ctx())
    assert len(json.loads((tmp_path / "resume-requests.json").read_text())) == 1


def test_run_keeps_existing_queue_and_caps_it(tmp_path, monkeypatch):
    add = _crew_home(tmp_path, monkeypatch, mode="resume")
    (tmp_path / "resume-requests.json").write_text(json.dumps([{"thread_ts": str(i)} for i in range(sw.MAX_QUEUED)]))
    add("9.9", [_wall(60)])
    sw.run(_Ctx())
    queued = json.loads((tmp_path / "resume-requests.json").read_text())
    assert len(queued) == sw.MAX_QUEUED and queued[-1]["thread_ts"] == "9.9"
    assert not [p for p in tmp_path.iterdir() if p.name.startswith(".resume-requests.json.")]


def test_run_without_sessions_dir_skips(tmp_path, monkeypatch):
    monkeypatch.setenv("KIROCREW_HOME", str(tmp_path))
    with pytest.raises(Skip):
        sw.run(_Ctx())


def test_shipped_stall_watch_script_is_portable():
    text = (_BACKEND / "stall_watch.py").read_text()
    assert "/home/" not in text and "/Users/" not in text
    compile(text, "stall_watch.py", "exec")


# ------------------------------------------------------ file + routes


@pytest.fixture
def ac_ops(monkeypatch, tmp_path):
    monkeypatch.setenv("KIROCREW_HOME", str(tmp_path))
    state = {"cfg": {"slack": {"channels": {"C1": {"agent": "a"}}}}, "audit": []}
    monkeypatch.setattr(ops, "config_dict", lambda: state["cfg"])
    monkeypatch.setattr(ops, "_audit", lambda op, res: state["audit"].append((op, res)))
    return state


def test_update_autocontinue_writes_atomic_file(ac_ops, tmp_path):
    out = asyncio.run(ops.update_autocontinue("C1", {"choice": True, "idle_minutes": 1}))
    assert out == {"channel_id": "C1", "autocontinue": {**core.DEFAULT_AUTOCONTINUE, "choice": True, "idle_minutes": 5}}
    path = ops.autocontinue_path()
    assert path == tmp_path / "channel-autocontinue.json"
    assert json.loads(path.read_text()) == {"channels": {"C1": out["autocontinue"]}}
    assert oct(path.stat().st_mode & 0o777) == "0o600"
    assert not [p for p in tmp_path.iterdir() if p.name.startswith(".channel-autocontinue.")]
    asyncio.run(ops.update_autocontinue("C1", {"daily_cap": 9}))
    assert ops.read_autocontinue()["channels"]["C1"]["choice"] is True  # merge, not replace
    assert ac_ops["audit"][0][0] == "autocontinue_update"
    # the cron script reads exactly what the app wrote
    assert sw.policy_for(json.loads(path.read_text()), "C1")["daily_cap"] == 9


def test_update_autocontinue_refuses_bad_input(ac_ops):
    with pytest.raises(ValueError, match="not onboarded"):
        asyncio.run(ops.update_autocontinue("C9", {"enabled": False}))
    with pytest.raises(ValueError, match="integer"):
        asyncio.run(ops.update_autocontinue("C1", {"idle_minutes": True}))
    with pytest.raises(ValueError, match="true or false"):
        asyncio.run(ops.update_autocontinue("C1", {"enabled": 1}))
    assert not ops.autocontinue_path().exists()


def test_corrupt_policy_file_is_never_overwritten(ac_ops):
    ops.autocontinue_path().write_text("{not json")
    with pytest.raises(ValueError):  # json.JSONDecodeError is a ValueError
        asyncio.run(ops.update_autocontinue("C1", {"enabled": False}))
    assert ops.autocontinue_path().read_text() == "{not json"


def test_route_is_registered_and_owner_gated():
    import inspect

    assert "put_autocontinue" in inspect.getsource(routes.register_routes)
    assert '"/autocontinue"' in inspect.getsource(routes.register_routes)
    assert '_owner(request, "autocontinue")' in inspect.getsource(routes.put_autocontinue)


class _Req:
    def __init__(self, body):
        self._body = body

    async def json(self):
        return self._body


def test_put_autocontinue_handler(ac_ops, monkeypatch):
    async def allow(request, op):
        return None

    monkeypatch.setattr(routes, "_owner", allow)
    resp = asyncio.run(routes.put_autocontinue(_Req({"channel_id": "C1", "autocontinue": {"enabled": False}}), None))
    assert resp.status == 200
    assert json.loads(resp.body)["autocontinue"]["enabled"] is False
    for body in (
        {"channel_id": "C1"},
        {"channel_id": "C1", "autocontinue": {"daily_cap": "3"}},
        {"channel_id": "C9", "autocontinue": {"enabled": True}},
        {"autocontinue": {"enabled": True}},
    ):
        assert asyncio.run(routes.put_autocontinue(_Req(body), None)).status == 400


# ------------------------------------------------------- cron adoption


class _Sched:
    def __init__(self, every_secs):
        self.every_secs = every_secs


class _Job:
    def __init__(self, id, name, script="", created_by="", every=1800):
        self.id, self.name, self.script, self.created_by = id, name, script, created_by
        self.message, self.schedule = "", _Sched(every)


class _Service:
    """The CronService the SDK wraps: sees every job, owned or not."""

    def __init__(self, jobs):
        self.jobs = jobs

    def list_jobs(self, include_disabled=False):
        return list(self.jobs)

    async def remove_job_async(self, job_id, *, actor, source, one_shot_path=None):
        before = len(self.jobs)
        self.jobs[:] = [j for j in self.jobs if j.id != job_id]
        return len(self.jobs) < before


class _SDK:
    """The app-scoped CronSDK: lists only app-owned jobs."""

    def __init__(self, jobs):
        self._cron = _Service(jobs)
        self.add_kw = []

    def list_jobs(self):
        return [j for j in self._cron.jobs if j.created_by == "app:slack-channels-onboard"]

    async def add_job_if_absent_async(self, name, message, **kw):
        if self.list_jobs() and any(j.name == name for j in self.list_jobs()):
            return None
        job = _Job(f"n{len(self._cron.jobs)}", name, kw["script"], "app:slack-channels-onboard", kw.get("every_secs") or 0)
        self._cron.jobs.append(job)
        self.add_kw.append(kw)
        return job


class _CronCtx:
    def __init__(self, jobs):
        self.cron = _SDK(jobs)


LEGACY = lambda **kw: _Job("b46a5c34", "Stall watch (chạy khô)", "/h/.kiro/crew/crons/stall_watch.py:run", **kw)  # noqa: E731


def test_fresh_install_creates_exactly_one_job(ac_ops):
    ctx = _CronCtx([])
    assert asyncio.run(ops.ensure_stall_watch(ctx)) == "created"
    (job,) = ctx.cron._cron.jobs
    assert job.name == "Stall watch" and job.script == "backend/stall_watch.py:run"
    kw = ctx.cron.add_kw[0]
    assert kw["every_secs"] == 1800 and kw["silent"] is True and kw["persistent_session"] is False
    assert asyncio.run(ops.ensure_stall_watch(ctx)) == "present"  # idempotent across restarts
    assert len(ctx.cron._cron.jobs) == 1


def test_legacy_job_is_adopted_not_duplicated(ac_ops):
    ctx = _CronCtx([LEGACY(every=900), _Job("x", "Repo watch: a/b", "backend/repo_watch.py:run", "app:slack-channels-onboard")])
    assert asyncio.run(ops.ensure_stall_watch(ctx)) == "adopted"
    names = [j.name for j in ctx.cron._cron.jobs]
    assert names.count("Stall watch") == 1 and "Stall watch (chạy khô)" not in names
    assert ctx.cron.add_kw[0]["every_secs"] == 900  # keeps the legacy schedule
    assert ("stall_watch_adopt", "legacy_removed=1") in ac_ops["audit"]
    assert asyncio.run(ops.ensure_stall_watch(ctx)) == "present"
    assert [j.name for j in ctx.cron._cron.jobs].count("Stall watch") == 1


def test_adoption_leaves_unrelated_jobs_alone(ac_ops):
    mine = _Job("m", "Stall watch (chạy khô)", "/p/other_script.py:run")  # same name, other script
    other_owner = _Job("o", "Stall watch (chạy khô)", "/h/crons/stall_watch.py:run", "U123")  # a person's, not the legacy one
    ctx = _CronCtx([mine, other_owner])
    assert asyncio.run(ops.ensure_stall_watch(ctx)) == "created"
    assert {j.id for j in ctx.cron._cron.jobs} == {"m", "o", "n2"}


def test_nothing_changes_when_the_cron_service_is_unreachable(ac_ops):
    ctx = _CronCtx([LEGACY()])
    del ctx.cron._cron  # an SDK without the underlying service
    ctx.cron.add_job_if_absent_async = None  # must not be called
    assert asyncio.run(ops.ensure_stall_watch(ctx)) == "cron service unreachable, left as is"


def test_ensure_stall_watch_without_cron_permission(ac_ops):
    assert asyncio.run(ops.ensure_stall_watch(type("C", (), {})())) == "no cron permission"


def test_on_startup_registers_the_job_and_survives_failure(ac_ops, monkeypatch):
    calls = []

    async def ensure(ctx):
        calls.append(ctx)
        raise RuntimeError("boom")

    async def go():
        monkeypatch.setattr(ops, "ensure_stall_watch", ensure)
        monkeypatch.setattr(hooks, "_FIRST_DELAY_SECS", 3600)
        ctx = object()
        await hooks.on_startup(ctx)
        assert calls == [ctx] and hooks._task is not None
        await hooks.on_shutdown(ctx)

    asyncio.run(go())
