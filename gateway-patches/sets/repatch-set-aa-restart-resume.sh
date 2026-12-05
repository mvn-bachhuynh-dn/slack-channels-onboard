#!/usr/bin/env bash
# ============================================================================
# Set AA — survive a gateway restart in the middle of work.
#
# Problem: a restart (systemctl restart, the loop watchdog's SIGALRM, OOM) ends
# running work without its teardown. (1) The Slack thread keeps the
# "Stop <app>" spinner forever: assistant.threads.setStatus / chat.startStream
# are cleared only by the turn that set them. (2) The interrupted turn, or the
# background job the harness launched (e.g. "watch CI, 40-minute cap"), is
# simply dropped. Example: a background CI watch launched, a restart
# minutes later, spinner stuck, nothing resumed.
#
# Fix: module kiro_crew/_kc_restart_resume.py (source:
# gateway-patches/sets/patch-src/kc_restart_resume.py) keeps a small ledger
# (<crew home>/kc-restart-resume.json) of open Slack indicators, in-flight Slack
# transport turns and harness background launches; a teardown that runs
# because the gateway is shutting down keeps its entry. On the next boot, 40 s
# after Slack connects, it clears every leftover indicator and resumes each
# interrupted job ONCE: dashboard slots through the dashboard's own Resume
# (continue_slot_turn); Slack threads through the live intake
# (events._route_message) as a labelled "[auto-resume]" message from the user
# who started the turn, so every intake/tool gate applies. Bounded: max age 2 h,
# a resume is never re-resumed, 30-min cooldown per job, max 8 per boot.
#
# Hooks (marker _kc_restart_resume_v1):
#   slack/events.py                       init_socket_mode -> install + boot task
#   slack/transport_dispatch.py           turn begin / turn end (finally)
#   acp/client_turn_control.py            background launch -> ledger
#   dashboard/slot_persistence/turn_marker.py  restored in-flight marker -> resume
#
# Needs a release that has the hook files (0.10.0 and later; 0.9.0 lacks some): there the
# set prints "not applicable" and changes nothing. Not reported upstream.
# Idempotent. Rollback: restore each *.bak-setaa-<stamp>, delete
# kiro_crew/_kc_restart_resume.py, clear __pycache__, restart.
# ============================================================================
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
SITE=${KC_SITE_OVERRIDE:-}; [ -n "$SITE" ] || SITE=$(python3 -c "import pathlib; g=list(pathlib.Path.home().joinpath('.local/share/pipx/venvs/kirocrew/lib').glob('python*/site-packages/kiro_crew')); print(g[0] if g else '')")
[ -n "$SITE" ] || { echo "Set AA: venv not found — skipping"; exit 0; }
STAMP=$(date +%Y%m%d-%H%M%S)
python3 - "$SITE" "$STAMP" "$HERE/patch-src/kc_restart_resume.py" <<'PY'
import pathlib, py_compile, shutil, sys
site, stamp, src = pathlib.Path(sys.argv[1]), sys.argv[2], pathlib.Path(sys.argv[3])
MARK = "_kc_restart_resume_v1"

EDITS = [
    ("slack/events.py",
     "    register_drain(_CHANNEL, lambda session_key: _drain_slack_queue(orch, session_key))\n",
     "    # Set AA (_kc_restart_resume_v1): clear stuck indicators + resume interrupted work.\n"
     "    try:\n"
     "        from kiro_crew import _kc_restart_resume as _kc_rr\n"
     "\n"
     "        _kc_rr.install_client_hooks()\n"
     "        _kc_rr.on_socket_ready(orch, seen)\n"
     "    except Exception:\n"
     "        logger.warning(\"restart-resume: boot hook failed\", exc_info=True)\n",
     "after"),
    ("slack/transport_dispatch.py",
     "        # ── Fire the ack reaction + working status IMMEDIATELY, before the\n",
     "        # Set AA (_kc_restart_resume_v1): record the in-flight turn.\n"
     "        try:\n"
     "            from kiro_crew import _kc_restart_resume as _kc_rr\n"
     "\n"
     "            _kc_rr.turn_begin(session_key, channel, reply_ts, user_id, inbound_text)\n"
     "        except Exception:\n"
     "            pass\n",
     "before"),
    ("slack/transport_dispatch.py",
     "        _APPROVAL_REGISTRY.discard_session(session_key)\n",
     "        # Set AA (_kc_restart_resume_v1): finished unless the gateway is stopping.\n"
     "        try:\n"
     "            from kiro_crew import _kc_restart_resume as _kc_rr\n"
     "\n"
     "            _kc_rr.turn_end(session_key, sessions)\n"
     "        except Exception:\n"
     "            pass\n",
     "after"),
    ("acp/client_turn_control.py",
     "            \"ACP: harness launched background work for this session: %s\",\n"
     "            self._background_launches.describe(),\n"
     "        )\n",
     "        # Set AA (_kc_restart_resume_v1): remember it so a restart can resume it.\n"
     "        try:\n"
     "            from kiro_crew import _kc_restart_resume as _kc_rr\n"
     "\n"
     "            _kc_rr.note_background(\n"
     "                getattr(self, \"_session_key\", None),\n"
     "                getattr(self, \"_channel_id\", None),\n"
     "                self._background_launches.describe(),\n"
     "            )\n"
     "        except Exception:\n"
     "            pass\n",
     "after"),
    ("dashboard/slot_persistence/turn_marker.py",
     "    slot._turn_in_flight_generation = 0\n",
     "    # Set AA (_kc_restart_resume_v1): a turn the restart cut off is resumed on boot.\n"
     "    if not _latest_turn_was_deliberately_stopped(slot.messages):\n"
     "        try:\n"
     "            from kiro_crew import _kc_restart_resume as _kc_rr\n"
     "\n"
     "            _kc_rr.note_interrupted_slot(slot)\n"
     "        except Exception:\n"
     "            pass\n",
     "before"),
]

files = sorted({f for f, *_ in EDITS})
# A release that predates the files these hooks sit in (Kiro Crew 0.9.0 to 0.11.1 lack
# some of them) cannot carry this feature: do nothing and let the later sets run.
_missing = [f for f in files if not (site / f).exists()]
if _missing:
    print("Set AA (restart resume): not applicable to the installed release (no " + ", ".join(_missing) + ") — no-op")
    sys.exit(0)
texts = {f: (site / f).read_text() for f in files}
if all(MARK in texts[f] for f in files) and (site / "_kc_restart_resume.py").exists():
    print("Set AA (restart resume): already applied — no-op"); sys.exit(0)
if any(MARK in texts[f] for f in files):
    print("Set AA: partially applied — restore the .bak-setaa files first"); sys.exit(1)
for f, anchor, _ins, _pos in EDITS:
    if texts[f].count(anchor) != 1:
        print(f"Set AA: anchor not unique in {f} — CHECK ANCHORS"); sys.exit(1)

new = dict(texts)
for f, anchor, ins, pos in EDITS:
    new[f] = new[f].replace(anchor, (anchor + ins) if pos == "after" else (ins + anchor), 1)

mod = site / "_kc_restart_resume.py"
shutil.copy2(src, mod)
backups = []
try:
    for f in files:
        p = site / f
        b = p.with_name(p.name + f".bak-setaa-{stamp}")
        shutil.copy2(p, b); backups.append((p, b))
        p.write_text(new[f])
    for p in [mod] + [site / f for f in files]:
        py_compile.compile(str(p), doraise=True)
except Exception:
    for p, b in backups:
        shutil.copy2(b, p)
    mod.unlink(missing_ok=True)
    print("Set AA: FAILED — restored backups"); raise
for f in files + ["_kc_restart_resume.py"]:
    p = site / f
    for pyc in (p.parent / "__pycache__").glob(p.stem + ".*.pyc"):
        pyc.unlink()
print("Set AA (restart resume): patched " + ", ".join(files) + " + _kc_restart_resume.py")
PY

# ── Phase 2 (2026-11-04, marker _kc_error_resume_v1): a turn that ENDS IN AN ERROR
# while the gateway keeps running is resumed once (turn_failed), and the installed
# module is kept in sync with patch-src.
python3 - "$SITE" "$STAMP" "$HERE/patch-src/kc_restart_resume.py" <<'PY'
import pathlib, py_compile, shutil, sys, filecmp
site, stamp, src = pathlib.Path(sys.argv[1]), sys.argv[2], pathlib.Path(sys.argv[3])
mod = site / "_kc_restart_resume.py"
if not mod.exists():
    # Phase 1 did not install the module: the release is not supported (see above).
    print("Set AA phase 2 (error resume): module not installed — no-op"); sys.exit(0)
if mod.exists() and not filecmp.cmp(src, mod, shallow=False):
    shutil.copy2(mod, mod.with_name(mod.name + f".bak-setaa-{stamp}"))
    shutil.copy2(src, mod)
    py_compile.compile(str(mod), doraise=True)
    for pyc in (mod.parent / "__pycache__").glob(mod.stem + ".*.pyc"):
        pyc.unlink()
    print("Set AA: module synced from patch-src")
p = site / "slack/transport_dispatch.py"
s = p.read_text()
MARK = "_kc_error_resume_v1"
if MARK in s:
    print("Set AA phase 2 (error resume): already applied — no-op"); sys.exit(0)
A = (
    "            try:\n"
    "                await slack.post_message(channel, _transport_error_text(exc), post_thread_ts)\n"
    "            except Exception:\n"
    "                pass\n"
)
if s.count(A) != 1:
    # 0.13.0: a comment line sits between the except and its pass.
    A13 = (
        "            try:\n"
        "                await slack.post_message(channel, _transport_error_text(exc), post_thread_ts)\n"
        "            except Exception:\n"
        "                # A failed error reply must not raise out of this handler.\n"
        "                pass\n"
    )
    if s.count(A13) == 1:
        A = A13
if s.count(A) != 1:
    print("Set AA phase 2: error-reply anchor not unique — CHECK ANCHORS"); sys.exit(1)
INS = (
    "            # Set AA (_kc_error_resume_v1): resume a turn that died on an error, once.\n"
    "            try:\n"
    "                from kiro_crew import _kc_restart_resume as _kc_rr\n"
    "\n"
    "                _kc_rr.turn_failed(session_key, channel, reply_ts, user_id, inbound_text, exc)\n"
    "            except Exception:\n"
    "                pass\n"
)
b = p.with_name(p.name + f".bak-setaa2-{stamp}")
shutil.copy2(p, b)
p.write_text(s.replace(A, A + INS, 1))
try:
    py_compile.compile(str(p), doraise=True)
except py_compile.PyCompileError:
    shutil.copy2(b, p); print("Set AA phase 2: compile FAILED — restored"); raise
for pyc in (p.parent / "__pycache__").glob(p.stem + ".*.pyc"):
    pyc.unlink()
print("Set AA phase 2 (error resume): patched slack/transport_dispatch.py")
PY
